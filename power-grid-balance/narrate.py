# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:ずんだもん)を合成し、音声の長さから動画のタイムラインを決める。
出力: output/narration.wav, output/subtitles_ja.srt, timings.js(render.html が読む)
使い方:
  python3 narrate.py           # 合成して書き出す
  python3 narrate.py --check   # 読み(カナ)だけ表示して確認する
必要なもの: 起動済みの VOICEVOX エンジン(既定 http://127.0.0.1:50021。環境変数 VOICEVOX_URL で変更)
"""
import sys, os, io, json, wave, urllib.request, urllib.parse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
URL = os.environ.get('VOICEVOX_URL', 'http://127.0.0.1:50021')
STYLE = int(os.environ.get('VOICEVOX_STYLE', '3'))    # 3 = ずんだもん ノーマル
SPEED = float(os.environ.get('VOICEVOX_SPEED', '1.22'))
SR = 48000
FPS = 30

LEAD = 0.40      # シーン開始から最初のセリフまで
GAP = 0.20       # セリフ間
TAIL = 0.40      # 最後のセリフからシーン終了まで
END_TAIL = 2.4   # 最終シーンの余韻(クレジット表示)

# (シーンID, [(読み上げ用テキスト, 字幕テキスト), ...])  シーンの中身は render.html の SCENE_DRAW と対応
SCENES = [
    ('title', [
        ('電気は、作る量と使う量を、いつもぴったり同じにしないといけないのだ。', '電気は、作る量と使う量を、いつもぴったり同じにしないといけないのだ。'),
        ('その仕組みを、解説するのだ！', 'その仕組みを、解説するのだ！'),
    ]),
    ('generate', [
        ('まずは、発電の仕組みなのだ。', 'まずは、発電の仕組みなのだ。'),
        ('火力や原子力は蒸気、水力は水の力で、タービンを回すのだ。', '火力や原子力は蒸気、水力は水の力で、タービンを回すのだ。'),
        ('その回転で発電機を回して、電気を作っているのだ。', 'その回転で発電機を回して、電気を作っているのだ。'),
    ]),
    ('frequency', [
        ('発電機が回る速さが、電気の周波数になるのだ。', '発電機が回る速さが、電気の周波数になるのだ。'),
        ('ひがしにほんは50ヘルツ、にしにほんは60ヘルツ。', '東日本は50ヘルツ、西日本は60ヘルツ。'),
        ('発電機は、みんな同じリズムで回っているのだ。', '発電機は、みんな同じリズムで回っているのだ。'),
    ]),
    ('balance', [
        ('電気は、ほとんどためておけないのだ。', '電気は、ほとんどためておけないのだ。'),
        ('作りすぎると、発電機が速く回って、周波数が上がる。', '作りすぎると、発電機が速く回って、周波数が上がる。'),
        ('足りないと、遅くなって、周波数が下がるのだ。', '足りないと、遅くなって、周波数が下がるのだ。'),
    ]),
    ('blackout', [
        ('ずれが大きいと、発電所が次々に止まって、大停電になるのだ。', 'ずれが大きいと、発電所が次々に止まって、大停電になるのだ。'),
        ('2018年の、北海道ブラックアウトが、その例なのだ。', '2018年の北海道ブラックアウトが、その例なのだ。'),
    ]),
    ('forecast', [
        ('では、どうやって合わせているのか。', 'では、どうやって合わせているのか。'),
        ('まず、気温や曜日から需要を予測して、発電の計画を立てておくのだ。', 'まず、気温や曜日から需要を予測して、発電の計画を立てておくのだ。'),
    ]),
    ('control', [
        ('予測からずれた分は、周波数を見れば分かるのだ。', '予測からずれた分は、周波数を見れば分かるのだ。'),
        ('発電機は、自動で出力を変えて、数秒で反応する。', '発電機は、自動で出力を変えて、数秒で反応する。'),
        ('さらに、中央給電指令所が、各地の発電所に指令を出すのだ。', 'さらに、中央給電指令所が、各地の発電所に指令を出すのだ。'),
    ]),
    ('surplus', [
        ('それでも電気が余るときは、揚水発電や蓄電池にためたり、', 'それでも電気が余るときは、揚水発電や蓄電池にためたり、'),
        ('連系線で、となりの地域に送ったりするのだ。', '連系線で、となりの地域に送ったりするのだ。'),
        ('最後は、太陽光や風力を止めることもあるのだ。', '最後は、太陽光や風力を止めることもあるのだ。'),
    ]),
    ('summary', [
        ('電気は、作る量と使う量が、いつも同じ。', '電気は、作る量と使う量が、いつも同じ。'),
        ('周波数を見張りながら、24時間、バランスを取り続けているのだ！', '周波数を見張りながら、24時間、バランスを取り続けているのだ！'),
    ]),
]

def _post(path, params, body=None):
    req = urllib.request.Request(URL + path + '?' + urllib.parse.urlencode(params),
                                 data=(json.dumps(body).encode() if body is not None else b''),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # ローカルのエンジンにはプロキシを使わない
    with opener.open(req, timeout=120) as r:
        return r.read()

def query(text):
    return json.loads(_post('/audio_query', {'text': text, 'speaker': STYLE}))

def synth(text):
    q = query(text)
    q.update(speedScale=SPEED, intonationScale=1.15, prePhonemeLength=0.03, postPhonemeLength=0.03,
             outputSamplingRate=SR, outputStereo=False)
    with wave.open(io.BytesIO(_post('/synthesis', {'speaker': STYLE}, q))) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[max(0, idx[0] - 600): idx[-1] + 1800]
    f = 300
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x

if '--check' in sys.argv:
    for sid, lines in SCENES:
        for say, _ in lines:
            print(sid, '|', say, '\n      →', query(say)['kana'])
    sys.exit(0)

t = 0.0
clips, scenes = [], []
for si, (sid, lines) in enumerate(SCENES):
    s0 = t
    t += LEAD
    out_lines = []
    for li, (say, sub) in enumerate(lines):
        x = synth(say)
        d = len(x) / SR
        clips.append((t, x))
        out_lines.append({'start': round(t, 3), 'end': round(t + d, 3), 'sub': sub})
        print(f'{t:6.2f}s  {d:4.2f}s  {sid:10s} {sub}')
        t += d + (GAP if li < len(lines) - 1 else 0)
    t += END_TAIL if si == len(SCENES) - 1 else TAIL
    t = round(t * FPS) / FPS          # シーン境界をフレームに揃える
    scenes.append({'id': sid, 'start': round(s0, 4), 'end': round(t, 4), 'lines': out_lines})
total = t

track = np.zeros(int(round(total * SR)), dtype=np.float32)
for start, x in clips:
    s = int(start * SR); e = min(s + len(x), len(track))
    track[s:e] += x[:e - s]
track = track / (np.max(np.abs(track)) or 1) * 0.89

os.makedirs(os.path.join(HERE, 'output'), exist_ok=True)
with wave.open(os.path.join(HERE, 'output', 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((track * 32767).astype(np.int16).tobytes())

# 声の大きさ(フレームごとの RMS)。画面の「しゃべっている」インジケーター用
hop = SR // FPS
nfr = len(track) // hop
env = np.sqrt(np.mean(track[:nfr * hop].reshape(nfr, hop) ** 2, axis=1))
env = np.clip(env / (np.percentile(env, 98) or 1), 0, 1)

with open(os.path.join(HERE, 'timings.js'), 'w', encoding='utf-8') as f:
    f.write('// narrate.py が生成。ナレーション音声の長さから決めたタイムライン\n')
    f.write('window.TIMINGS = ' + json.dumps({'fps': FPS, 'total': round(total, 4), 'scenes': scenes,
                                             'env': [round(float(v), 2) for v in env]}, ensure_ascii=False) + ';\n')

def ts(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'
with open(os.path.join(HERE, 'output', 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    n = 0
    for sc in scenes:
        for ln in sc['lines']:
            n += 1
            f.write(f"{n}\n{ts(ln['start'])} --> {ts(ln['end'] + 0.15)}\n{ln['sub']}\n\n")
print(f'total {total:.2f}s  ({len(clips)} lines)  wrote output/narration.wav, timings.js, output/subtitles_ja.srt')
