# -*- coding: utf-8 -*-
"""ナレーション + BGM(ダッキング) + ステップ切り替えのチャイムをミックスし、無音動画に合成する。
最後に -14 LUFS(YouTube 基準)へ 2 パスで正規化する。
使い方: python3 mix.py [入力mp4] [出力mp4]   (環境変数 VIDEO_OUT: narration.wav / timeline.json のあるディレクトリ)
"""
import sys, os, json, wave, subprocess
import numpy as np
import bgm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('VIDEO_OUT') or os.path.join(HERE, 'output')   # 別の動画では VIDEO_OUT で出力先を変える
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, '3dnand_process_silent.mp4')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, '3dnand_process_short.mp4')
SR = 48000
BGM_SILENT, BGM_SPEECH = 0.30, 0.11   # 無音時 / 発話時の BGM ゲイン(線形)

tl = json.load(open(os.path.join(OUT, 'timeline.json'), encoding='utf-8'))
total = tl['duration']
with wave.open(os.path.join(OUT, 'narration.wav')) as w:
    assert w.getframerate() == SR and w.getnchannels() == 1
    voice = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
n = int(total * SR)
voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]

music = bgm.generate(total)[:, :n]

# ナレーションの包絡(50ms RMS、リリース約 0.5 秒)で BGM を下げる
hop = SR // 20
rms = np.sqrt(np.mean(voice[:n // hop * hop].reshape(-1, hop) ** 2, axis=1))
env = np.zeros_like(rms)
for i, v in enumerate(rms):
    env[i] = max(v, (env[i - 1] if i else 0.0) * 0.9)
env = np.pad(np.repeat(env, hop), (0, n - len(rms) * hop))
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * np.clip(env / 0.10, 0, 1)
k = SR // 10
gain = np.convolve(gain, np.ones(k) / k, mode='same')

mix = np.stack([voice, voice]) + music * gain

# シーンの切り替わりに小さなチャイム(2 音)
def chime(f1, f2):
    t = np.arange(int(0.9 * SR)) / SR
    a = np.sin(2 * np.pi * f1 * t) * np.exp(-t * 7)
    b = np.sin(2 * np.pi * f2 * t) * np.exp(-np.maximum(0, t - 0.09) * 7) * (t >= 0.09)
    return ((a + b) * np.minimum(1, t / 0.003)).astype(np.float32)
for sc in tl['scenes'][1:]:
    c = chime(1318.5, 1760.0) if sc['id'] != 'summary' else chime(1318.5, 2093.0)
    s = int((sc['t0'] + 0.05) * SR)
    e = min(s + len(c), n)
    mix[:, s:e] += c[:e - s] * 0.07

mix = mix / max(1.0, np.max(np.abs(mix)) / 0.95)
MIX = os.path.join(OUT, 'mix.wav')
with wave.open(MIX, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix.T * 32767).astype(np.int16).tobytes())
with wave.open(os.path.join(OUT, 'bgm.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((music.T * 0.9 * 32767).astype(np.int16).tobytes())

# ラウドネス正規化(1 パス目で計測 → 2 パス目で線形ゲイン)
LN = 'loudnorm=I=-14:TP=-1.5:LRA=11'
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', MIX, '-af', LN + ':print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True)
m = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
af = (f"{LN}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-map', '0:v', '-map', '1:a',
                '-c:v', 'copy', '-af', af, '-ar', '48000', '-ac', '2', '-c:a', 'aac', '-b:a', '192k',
                '-shortest', '-movflags', '+faststart', DST], check=True)
print('measured', m['input_i'], 'LUFS →', DST)
