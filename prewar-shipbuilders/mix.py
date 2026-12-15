# -*- coding: utf-8 -*-
"""ナレーションと BGM をミックスし、無音の動画に合成して完成版を書き出す。

  python3 mix.py [入力mp4] [出力mp4]

- BGM は bgm.py で合成(外部音源なし)。ナレーション中は自動で音量を下げる(ダッキング)
- 章の変わり目に低い打音を 1 つ入れる
- 最後に -14 LUFS(YouTube 基準)へ正規化し、ステレオ AAC で書き出す(映像は配布用に再圧縮)
"""
import sys, os, re, json, wave, subprocess
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, 'prewar_shipbuilders_silent.mp4')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, 'prewar_shipbuilders.mp4')
SR = 48000

with open(os.path.join(HERE, 'timing.js'), encoding='utf-8') as f:
    T = json.loads(re.search(r'window\.TIMING = (\{.*\});', f.read(), re.S).group(1))
TOTAL = T['total']


def read_wav(p):
    with wave.open(p) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def write_wav(p, x):
    with wave.open(p, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


n = int(TOTAL * SR)
voice = read_wav(os.path.join(OUT, 'narration.wav'))
voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]

music = bgm_mod.generate(TOTAL, seed=11)
music = np.pad(music, (0, max(0, n - len(music))))[:n]
write_wav(os.path.join(OUT, 'bgm.wav'), music)

# 章の変わり目の打音
hits = np.zeros(n, dtype=np.float32)
rng = np.random.default_rng(3)
for name in T['order'][1:]:
    s = int(T['scenes'][name]['start'] * SR)
    h = bgm_mod.taiko(f0=92, dur=0.9, rng=rng)
    e = min(n, s + len(h))
    hits[s:e] += h[:e - s]
hits = bgm_mod.reverb(hits, 0.25)

# ナレーションの包絡(50ms RMS、リリース約 0.5 秒)で BGM を下げる
hop = SR // 20
rms = np.sqrt(np.mean(voice[:n // hop * hop].reshape(-1, hop) ** 2, axis=1))
env = np.zeros_like(rms)
for i, v in enumerate(rms):
    env[i] = max(v, (env[i - 1] if i else 0.0) * 0.9)
env = np.pad(np.repeat(env, hop), (0, n - len(rms) * hop))
speech = np.clip(env / 0.12, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.42, 0.15
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 10
gain = np.convolve(gain, np.ones(k) / k, mode='same')

mixed = voice + music * gain + hits * 0.30
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
MIX = os.path.join(OUT, 'mix.wav')
write_wav(MIX, mixed)

# 2 パスの loudnorm で -14 LUFS に(線形ゲインのみ)
m = subprocess.run(['ffmpeg', '-hide_banner', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True).stderr
j = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
      f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-map', '0:v', '-map', '1:a',
                '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-pix_fmt', 'yuv420p',
                '-af', af, '-ac', '2', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', DST], check=True)
os.remove(MIX)
print('wrote', DST)
