# -*- coding: utf-8 -*-
"""ナレーション + BGM(ナレーション中は自動で音量を下げる)+ 効果音をミックスし、動画に合成する。
入力: output/video_silent.mp4, output/narration.wav, timeline.json
出力: output/mix.wav, output/menkyo_10sen.mp4(-14 LUFS に正規化, ステレオ AAC)
"""
import os, json, wave, subprocess
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
BGM_SILENT, BGM_SPEECH = 0.50, 0.15     # 無音時 / 発話時の BGM ゲイン(線形)
SFX_GAIN = 0.22

tl = json.load(open(os.path.join(HERE, 'timeline.json')))
total = tl['total']; scenes = tl['scenes']; N = int(total * SR)

with wave.open(os.path.join(OUT, 'narration.wav')) as w:
    voice = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
voice = np.pad(voice, (0, max(0, N - len(voice))))[:N]

music = bgm_mod.generate(total, scenes[1]['start'], total - 1.7)[:N]
with wave.open(os.path.join(OUT, 'bgm.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((music * 32767).astype(np.int16).tobytes())

# ---- ダッキング: ナレーションの包絡(50ms RMS, リリース約0.4秒)に応じて BGM を下げる ----
hop = SR // 20
rms = np.sqrt(np.mean(voice[:N // hop * hop].reshape(-1, hop) ** 2, axis=1))
e = np.zeros_like(rms)
for i, v in enumerate(rms):
    e[i] = max(v, (e[i - 1] if i else 0.0) * 0.88)
e = np.pad(np.repeat(e, hop), (0, N - len(e) * hop))
speech = np.clip(e / 0.05, 0, 1)
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 8
gain = np.convolve(gain, np.ones(k) / k, mode='same')

# ---- 効果音(すべて合成) ----
sfx = np.zeros((N + SR, 2))
def put(t, x, g=1.0, pan=0.0):
    s = int(t * SR)
    if s < 0 or s >= N: return
    x = x[:N + SR - s]
    sfx[s:s + len(x), 0] += x * g * (1 - max(0, pan)); sfx[s:s + len(x), 1] += x * g * (1 + min(0, pan))
def pop():                       # 項目切り替えの「ポン」
    n = int(0.12 * SR); t = np.arange(n) / SR
    f = 420 + 700 * np.exp(-t / 0.02)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.035)
def ding():                      # 免許名が出るときの「ピン」
    n = int(0.6 * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 1568 * t) + 0.6 * np.sin(2 * np.pi * 2349 * t) + 0.25 * np.sin(2 * np.pi * 3136 * t)
    a = int(0.003 * SR); env = np.exp(-t / 0.14); env[:a] *= np.linspace(0, 1, a)
    return x * env * 0.5
def whoosh(dur=0.34):            # 場面転換
    n = int(dur * SR); t = np.arange(n) / SR
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(3).standard_normal(n)
    x = sosfilt(butter(2, [900 / (SR / 2), 5200 / (SR / 2)], 'band', output='sos'), x)
    return x * np.sin(np.pi * t / dur) ** 2 * 0.35
def thump():                     # 「10選」のスタンプ
    n = int(0.3 * SR); t = np.arange(n) / SR
    f = 55 + 130 * np.exp(-t / 0.03)
    return np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * 2) * 0.9

I = scenes[0]
put(I['voice_start'] + (I['voice_end'] - I['voice_start']) * 0.72, thump(), 1.1)
put(I['start'] + I['dur'] - 0.3, whoosh(), 1.0)
for i, s in enumerate(scenes[1:-1]):
    put(s['start'] + 0.02, pop(), 0.9, pan=-0.2 if i % 2 else 0.2)
    put(s['voice_start'] + (s['voice_end'] - s['voice_start']) * 0.46, ding(), 0.7)
put(scenes[-1]['start'], whoosh(0.4), 0.9)
sfx = sfx[:N] * SFX_GAIN

mix = music * gain[:, None] + sfx + voice[:, None]
mix /= max(1.0, np.max(np.abs(mix)) / 0.97)
MIX = os.path.join(OUT, 'mix.wav')
with wave.open(MIX, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print('wrote', MIX)

DST = os.path.join(OUT, 'menkyo_10sen.mp4')
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(OUT, 'video_silent.mp4'), '-i', MIX,
                '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-shortest', '-movflags', '+faststart', DST], check=True)
print('wrote', DST)
