# -*- coding: utf-8 -*-
"""ナレーションと BGM(bgm.py)をミックスする。ナレーション中は BGM を自動で下げる(ダッキング)。
出力: build/bgm.wav, build/mix.wav"""
import os, json, wave
import numpy as np
import bgm

HERE = os.path.dirname(os.path.abspath(__file__)); SR = 48000
tl = json.load(open(os.path.join(HERE, 'build', 'timeline.json'), encoding='utf-8'))
with wave.open(os.path.join(HERE, 'build', 'narration.wav')) as w:
    voice = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
N = len(voice)
hits = [s['start'] for s in tl['scenes'] if s['type'] != 'intro']
finale = next(s['start'] for s in tl['scenes'] if s.get('rank') == 1)
music = bgm.generate(tl['duration'], hits=hits, finale=finale)[:, :N]

hop = SR // 20                                   # 50ms ごとの RMS → リリース約 0.4 秒で平滑化
rms = np.sqrt(np.mean(voice[:N // hop * hop].reshape(-1, hop) ** 2, axis=1))
e = np.zeros_like(rms)
for i, v in enumerate(rms): e[i] = max(v, (e[i - 1] if i else 0.0) * 0.88)
e = np.pad(np.repeat(e, hop), (0, N - len(e) * hop))
speech = np.clip(e / 0.08, 0, 1)
SILENT, SPEECH = 0.25, 0.045                      # 無音時 / 発話時の BGM ゲイン
gain = SILENT - (SILENT - SPEECH) * speech
k = SR // 10; gain = np.convolve(gain, np.ones(k) / k, mode='same')
mixed = voice[None, :] * 0.95 + music * gain[None, :]
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.97)
def save(name, x):
    with wave.open(os.path.join(HERE, 'build', name), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x.T * 32767).astype(np.int16).tobytes())
save('bgm.wav', music); save('mix.wav', mixed)
print('wrote build/bgm.wav, build/mix.wav')
