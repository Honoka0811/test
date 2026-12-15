# -*- coding: utf-8 -*-
"""ナレーション + BGM(発話中は自動で音量を下げる) + 効果音をミックスし、無音版の動画に合成する。
使い方: python3 mix.py [入力mp4] [出力mp4]
先に narrate.py(timeline.js / narration.wav)と capture.js(無音版 mp4)を実行しておくこと。
"""
import sys, os, json, wave, subprocess
import numpy as np
import bgm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OUT, 'joshidai_ranking.mp4')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, 'joshidai_ranking_narrated.mp4')
SR = bgm.SR

s = open(os.path.join(HERE, 'timeline.js'), encoding='utf-8').read()
TL = json.loads(s[s.index('{'):s.rindex('}') + 1])
TOTAL = TL['duration']

def read(path):
    with wave.open(path) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
def write(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

n = int(TOTAL * SR)
voice = read(os.path.join(OUT, 'narration.wav'))
voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]

# ---------- 効果音: 順位が出る瞬間にベル(順位が上がるほど高い音)、1 位はファンファーレ ----------
rng = np.random.default_rng(1)
sfx = np.zeros(n, np.float32)
SCALE = {10: 72, 9: 74, 8: 76, 7: 79, 6: 81, 5: 84, 4: 86, 3: 88, 2: 91}     # C メジャーペンタトニックを上行
for sc in TL['scenes']:
    if sc['type'] == 'title':
        l0 = sc['lines'][0]['start']
        for dt, note in ((-0.3, 76), (0.8, 79), (1.75, 84)):                   # タイトルの 3 つの要素が出るタイミング
            bgm.add(sfx, sc['start'] + l0 + dt, bgm.ding(note, 0.7), 0.6)
        continue
    bgm.add(sfx, sc['start'] - 0.12, bgm.whoosh(rng), 0.35)
    if sc['type'] == 'extra':                                                  # 番外編: 2 音のチャイム
        t_num = sc['start'] + sc['lines'][0]['start'] - 0.12
        bgm.add(sfx, t_num, bgm.ding(79), 0.7); bgm.add(sfx, t_num + 0.14, bgm.ding(86), 0.7)
    if sc['type'] == 'rank':
        t_num = sc['start'] + sc['lines'][0]['start'] - 0.12                   # render.html の tNum と同じ
        if sc['rank'] == 1: bgm.add(sfx, t_num, bgm.fanfare(), 1.0)
        else: bgm.add(sfx, t_num, bgm.ding(SCALE[sc['rank']]), 0.85)
sfx = bgm.reverb(sfx, 0.18)

# ---------- BGM をダッキング ----------
music = bgm.generate(TOTAL)
hop = SR // 20
rms = np.sqrt(np.mean(voice[:n // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms):
    envl[i] = max(v, (envl[i - 1] if i else 0.0) * 0.9)                         # リリース ≈ 0.5 秒
envl = np.pad(np.repeat(envl, hop), (0, n - len(envl) * hop))
speech = np.clip(envl / 0.1, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.32, 0.15                                            # 無音時 / 発話時の BGM ゲイン(線形)
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 10
gain = np.convolve(gain, np.ones(k) / k, mode='same')

mixed = voice + music * gain + sfx * 0.2
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
write(os.path.join(OUT, 'bgm.wav'), music)
write(os.path.join(OUT, 'mix.wav'), mixed)
def db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
print(f'levels (RMS dBFS): voice {db(voice):.1f}  bgm {db(music * gain):.1f}  sfx {db(sfx * 0.2):.1f}  mix {db(mixed):.1f}  peak {np.max(np.abs(mixed)):.2f}')

subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', os.path.join(OUT, 'mix.wav'),
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', DST], check=True)
print('wrote', DST)
