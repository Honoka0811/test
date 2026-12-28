# -*- coding: utf-8 -*-
"""ナレーションに BGM をダッキングしながら重ね、無音の動画と合わせて完成版 mp4 を書き出す。
使い方: python3 mix.py [無音mp4] [出力mp4]
前提: narrate.py(output/narration.wav, timings.js)と capture.js(無音mp4)を先に実行しておく
"""
import sys, os, json, wave, subprocess
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, 'power_grid_balance_silent.mp4')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, 'power_grid_balance.mp4')
SR = 48000

def read_wav(path):
    with wave.open(path) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0

def write_wav(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

s = open(os.path.join(HERE, 'timings.js'), encoding='utf-8').read()
total = json.loads(s[s.index('{'):s.rindex('}') + 1])['total']

voice = read_wav(os.path.join(OUT, 'narration.wav'))
n = int(round(total * SR))
voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]
music = bgm_mod.generate(total)
music = np.pad(music, (0, max(0, n - len(music))))[:n]
write_wav(os.path.join(OUT, 'bgm.wav'), music)

# ナレーションの包絡(50ms RMS、リリース約0.5秒)で BGM を下げる
hop = SR // 20
rms = np.sqrt(np.mean(voice[:n // hop * hop].reshape(-1, hop) ** 2, axis=1))
env = np.zeros_like(rms)
for i, v in enumerate(rms):
    env[i] = max(v, (env[i - 1] if i else 0.0) * 0.9)
env = np.pad(np.repeat(env, hop), (0, n - len(rms) * hop))
speech = np.clip(env / 0.035, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.24, 0.075    # 無音時 / 発話時の BGM ゲイン(線形)
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 8
gain = np.convolve(gain, np.ones(k) / k, mode='same')
mixed = voice + music * gain
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
MIX = os.path.join(OUT, 'mix.wav')
write_wav(MIX, mixed)

# 音量を -14 LUFS(YouTube などの基準)に正規化: 1パス目で計測、2パス目で線形ゲイン
LN = 'loudnorm=I=-14:TP=-1.5:LRA=11'
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', MIX, '-af', LN + ':print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True)
m = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
af = (f"{LN}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', af, '-ac', '2', '-ar', str(SR), '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', DST], check=True)
print('wrote', DST)
