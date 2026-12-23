# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:ずんだもん)を合成し、その長さからタイムラインを決め、
BGM・効果音とミックスする。

出力:
  output/narration.wav   ナレーションのみ
  output/mix.wav         ナレーション + BGM(発話中は自動で音量を下げる) + 効果音
  output/subtitles_ja.srt
  timeline.js            render.html が読むタイムライン(window.TIMELINE)
"""
import os, json, wave
import numpy as np
import data, bgm
from vv import Zundamon

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
SR = 48000
SPEED = 1.3           # 話速
LEAD = 0.30           # シーン開始から話し始めるまで
GAP = 0.16            # 行と行の間
TAIL = 0.32           # シーン末尾の余韻
ROLL = 1.25           # 1位発表前のドラムロール

zunda = Zundamon()

def resample(x, sr):
    if sr == SR: return x
    n = int(len(x) * SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)

def say(text):
    x, sr = zunda(text, speed=SPEED, intonation=1.15)
    x = resample(x, sr)
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx): x = x[max(0, idx[0] - 600): idx[-1] + 1800]
    f = min(480, len(x) // 4)
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x

credits = json.load(open(os.path.join(HERE, 'photos', 'credits.json'), encoding='utf-8')) \
    if os.path.exists(os.path.join(HERE, 'photos', 'credits.json')) else {}

clips = []      # (開始秒, 波形)
scenes = []
sfx = []        # (秒, 種類)
t = 0.0

def run_lines(lines, start, pause_after=None):
    """行を順に並べ、[{start,end,sub}] と終了時刻を返す。pause_after={行番号: 秒}"""
    cur = start + LEAD; out = []
    for i, (read, sub) in enumerate(lines):
        x = say(read)
        clips.append((cur, x))
        end = cur + len(x) / SR
        out.append(dict(start=round(cur, 3), end=round(end, 3), sub=sub))
        cur = end + GAP + ((pause_after or {}).get(i, 0))
    return out, cur - GAP + TAIL

# --- イントロ ---
lines, end = run_lines(data.INTRO, t)
scenes.append(dict(type='intro', start=t, end=round(end, 3), lines=lines))
t = end

# --- 12位 → 1位 ---
for m in data.METALS:
    top = m['rank'] == 1
    lines, end = run_lines(m['lines'], t, {0: ROLL} if top else None)
    if top:
        reveal = lines[1]['start']                 # 「イリジウム!」で名前と写真を出す
        price_at = lines[2]['start'] + 0.55
        uses_from = lines[3]['start']
        sfx += [(lines[0]['end'] + 0.05, 'drumroll'), (reveal - 0.02, 'fanfare'), (price_at, 'coin')]
    else:
        reveal = t + 0.12
        # 価格は「約…円」と言い始めるあたりで出す(1行目の後半)
        price_at = lines[0]['start'] + (lines[0]['end'] - lines[0]['start']) * 0.55
        uses_from = lines[1]['start']
        sfx += [(t + 0.02, 'whoosh'), (t + 0.14, 'ding3' if m['rank'] <= 3 else 'ding'), (price_at, 'coin')]
    # 写真: 1枚目(金属そのもの)は用途の説明が始まるまで、残りは用途の説明中に等分
    ph = m['photos']; photos = []
    uses_end = end
    photos.append(dict(file=ph[0][0], label=ph[0][1], start=round(reveal, 3), end=round(uses_from, 3)))
    rest = ph[1:]
    for i, (f, label) in enumerate(rest):
        a = uses_from + (uses_end - uses_from) * i / len(rest)
        b = uses_from + (uses_end - uses_from) * (i + 1) / len(rest)
        photos.append(dict(file=f, label=label, start=round(a, 3), end=round(b, 3)))
    for p in photos:
        p['credit'] = credits.get(p['file'], {}).get('credit', '')
    scenes.append(dict(type='rank', start=round(t, 3), end=round(end, 3), rank=m['rank'], key=m['key'], name=m['name'],
                       sym=m['sym'], yen=m['yen'], price=m['price'], reveal=round(reveal, 3), priceAt=round(price_at, 3),
                       lines=lines, photos=photos))
    t = end

# --- アウトロ ---
lines, end = run_lines(data.OUTRO, t)
end += 1.6
scenes.append(dict(type='outro', start=round(t, 3), end=round(end, 3), lines=lines))
sfx.append((t + 0.02, 'whoosh'))
TOTAL = round(end, 2)

# ---------- ナレーショントラック ----------
track = np.zeros(int(TOTAL * SR) + SR, dtype=np.float32)
for start, x in clips:
    s = int(start * SR); track[s:s + len(x)] += x
track = track[:int(TOTAL * SR)]
# 声の大きさを揃える: 発話区間の RMS を基準に持ち上げ、突発的なピークだけを tanh でなだらかに抑える
active = track[np.abs(track) > 0.01]
track = track * (0.16 / (np.sqrt(np.mean(active ** 2)) + 1e-9))
track = (np.tanh(track / 0.8) * 0.8).astype(np.float32)

def write_wav(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    print('wrote', path)

write_wav(os.path.join(OUT, 'narration.wav'), track)

# ---------- BGM(ダッキング) + 効果音 ----------
music = bgm.generate(TOTAL)[:len(track)]
music = np.pad(music, (0, len(track) - len(music)))
hop = SR // 20
rms = np.sqrt(np.mean(track[:len(track) // hop * hop].reshape(-1, hop) ** 2, axis=1))
env = np.zeros_like(rms)
for i, v in enumerate(rms):
    env[i] = max(v, (env[i - 1] if i else 0.0) * 0.9)      # リリース約0.5秒
env = np.pad(np.repeat(env, hop), (0, len(track) - len(rms) * hop))
speech = np.clip(env / 0.08, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.34, 0.11
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
# 1位発表前のドラムロール中は BGM を止めてタメをつくる
top = next(s for s in scenes if s['type'] == 'rank' and s['rank'] == 1)
a, b = int((top['lines'][0]['start'] - 0.1) * SR), int(top['reveal'] * SR)
gain[a:b] *= 0.0
k = SR // 10
gain = np.convolve(gain, np.ones(k) / k, mode='same')

rng = np.random.default_rng(3)
fx = np.zeros_like(track)
SFX = {
    'ding': (lambda: bgm.sfx_ding(False), 0.13),
    'ding3': (lambda: bgm.sfx_ding(True), 0.16),
    'whoosh': (lambda: bgm.sfx_whoosh(rng), 0.18),
    'coin': (lambda: bgm.sfx_coin(), 0.08),
    'drumroll': (lambda: bgm.sfx_drumroll(rng, ROLL), 0.30),
    'fanfare': (lambda: bgm.sfx_fanfare(rng), 0.34),
}
for ts, kind in sfx:
    make, g = SFX[kind]
    bgm.add(fx, ts, make(), g)

mixed = track + music * gain + fx
mixed = (np.tanh(mixed / 0.9) * 0.9).astype(np.float32)      # 全体のピークもなだらかに抑える
write_wav(os.path.join(OUT, 'mix.wav'), mixed)

# ---------- 字幕(SRT) ----------
def ts(x):
    h = int(x // 3600); mi = int(x % 3600 // 60); s = x % 60
    return f'{h:02d}:{mi:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    i = 0
    for sc in scenes:
        for ln in sc['lines']:
            i += 1
            f.write(f"{i}\n{ts(ln['start'])} --> {ts(ln['end'] + 0.12)}\n{ln['sub']}\n\n")

# ---------- タイムライン ----------
ranking = [dict(rank=m['rank'], name=m['name'], sym=m['sym'], price=m['price'], key=m['key'], thumb=m['photos'][0][0])
           for m in data.METALS]
tl = dict(total=TOTAL, fps=30, scenes=scenes, ranking=ranking, credits=credits)
with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as f:
    f.write('window.TIMELINE = ' + json.dumps(tl, ensure_ascii=False, indent=1) + ';\n')
print('total', TOTAL, 's')
for sc in scenes:
    print(f"{sc['start']:6.2f}-{sc['end']:6.2f}  {sc['type']:5s} {sc.get('name', '')}")
