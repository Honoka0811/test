# -*- coding: utf-8 -*-
"""ナレーションに BGM(bgm.py)をダッキングしながら重ね、無音の動画に合成して最終版を書き出す。
音量は -14 LUFS(YouTube 基準)に揃え、ステレオ AAC で多重化する。
使い方: python3 mix.py [無音mp4] [出力mp4]
"""
import sys, os, re, wave, subprocess
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, 'dram_structure_silent.mp4')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, 'dram_structure_short.mp4')
SR = 48000
TARGET = -14.0                        # 目標ラウドネス(LUFS)
BGM_SILENT, BGM_SPEECH = 0.14, 0.065   # 無音時 / 発話時の BGM ゲイン(線形)

with wave.open(os.path.join(OUT, 'narration.wav')) as w:
    assert w.getframerate() == SR
    voice = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
music = bgm_mod.generate(len(voice) / SR)
music = np.pad(music, (0, max(0, len(voice) - len(music))))[:len(voice)]   # 秒数の丸めで1サンプル短くなることがある

def save(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

# ナレーションの包絡(50ms RMS、リリース約0.5秒)に応じて BGM を下げる
hop = SR // 20
rms = np.sqrt(np.mean(voice[:len(voice) // hop * hop].reshape(-1, hop) ** 2, axis=1))
env = np.zeros_like(rms)
for i, v in enumerate(rms):
    env[i] = max(v, (env[i - 1] if i else 0.0) * 0.9)
env = np.repeat(env, hop); env = np.pad(env, (0, len(voice) - len(env)))
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * np.clip(env / 0.10, 0, 1)
k = SR // 8
gain = np.convolve(gain, np.ones(k) / k, mode='same')   # ゲイン変化を滑らかに
mixed = voice + music * gain
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
save(os.path.join(OUT, 'bgm.wav'), music)
MIX = os.path.join(OUT, 'mix.wav')
save(MIX, mixed)

# -14 LUFS に揃える: ゲイン + リミッター(-1.5 dBFS)をかけ、実測しながら補正する
def loudness(path, af=None):
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', (af + ',' if af else '') + 'ebur128', '-f', 'null', '-']
    r = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)[-1])
chain = lambda g: f'volume={g:.2f}dB,alimiter=limit=0.84:level=disabled:attack=3:release=60'
g = TARGET - loudness(MIX)
for _ in range(3):
    g += TARGET - loudness(MIX, chain(g))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                '-af', chain(g), '-ac', '2', '-ar', str(SR), '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', DST], check=True)
os.remove(MIX)
print('wrote', DST)
