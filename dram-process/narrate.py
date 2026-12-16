# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を合成し、音声の実測長からシーンの尺と字幕タイミングを決める。
出力: output/narration.wav / output/subtitles_ja.srt / timeline.js(render.html が読む) / narration_script.txt
使い方: python3 narrate.py      (事前に VOICEVOX エンジンを起動しておく。README 参照)
環境変数:
  VOICEVOX_URL    エンジンのURL(既定 http://127.0.0.1:50021)
  VOICEVOX_STYLE  スタイルID(既定 2 = 四国めたん ノーマル)
"""
import os, io, json, wave, urllib.request, urllib.parse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
VV = os.environ.get('VOICEVOX_URL', 'http://127.0.0.1:50021')
STYLE = int(os.environ.get('VOICEVOX_STYLE', '2'))

SR = 48000
FPS = 30
SPEED = 1.16        # 話速
INTONATION = 1.15   # 抑揚
LEAD = 0.45         # シーン開始 → 話し始め
SENT_GAP = 0.28     # 文と文の間
TAIL = 0.50         # 話し終わり → 次のシーン
END_HOLD = 1.8      # 最終シーンの余韻(クレジット表示)
CAPTION_MAX = 24    # 字幕1枚の最大文字数(2行ぶん)

# シーンごとの原稿(画面表示用の表記)。「、」で区切った節が字幕とアニメーションの単位になる
SCENES = [
    ('title', [
        '指先ほどのチップに、100億個以上のメモリセル。',
        'DRAMはどうやって作られるのか、四国めたんが解説しますわ。',
    ]),
    ('cell', [
        'メモリセルは、スイッチ役のトランジスタと、電気をためるキャパシタが1つずつ。',
        'ワード線でスイッチを開くと、ビット線から電荷が出入りします。',
        '電荷があれば1、なければ0です。',
    ]),
    ('array', [
        '斜めから見ると、キャパシタが蜂の巣のように並んでいます。',
        'その下では、溝に埋まったワード線と、その上のビット線が、直角に交わっています。',
        'キャパシタは、柱とシリコンの島を通って、ビット線につながります。',
        'その途中を横切るワード線が、スイッチです。',
        'ワード線の端には、行を選ぶ回路。',
        'ビット線の端には、読み書きをするセンスアンプがつながります。',
        'ワード線を1本オンにすると、その行のスイッチが一斉に開きます。',
        '電荷があればビット線の電圧が少し上がり、なければ少し下がります。',
        'センスアンプはこの変化を読み取り、乱れた電荷を、すぐに書き戻します。',
        '電荷は少しずつ漏れるので、数十ミリ秒ごとに読み直す、リフレッシュも欠かせません。',
        '書き込むときは逆に、センスアンプからビット線へ、電圧を送り込みますわ。',
        'このスイッチに沿って、斜めに切ってみましょう。',
    ]),
    ('structure', [
        '断面で見ると、縦に積み重なった構造です。',
        'シリコンの中にトランジスタ、その上にビット線、いちばん上に、背の高いキャパシタが立っています。',
        'この順に、下から作っていきますわ。',
    ]),
    ('wafer', [
        '出発点は、直径30センチのシリコンウェハー。',
        '超高純度の単結晶を薄く切り出し、鏡のように磨き上げます。',
    ]),
    ('cycle', [
        'ここからは繰り返し。',
        '膜をつけ、光で回路を焼き付け、不要な部分を削ります。',
        '最先端では、極端紫外線、EUVを使いますわ。',
    ]),
    ('transistor', [
        'まずはトランジスタ。',
        'シリコンに細い溝を掘り、ゲート電極を埋め込みます。',
        'これが、埋め込みワード線です。',
        'この溝は、奥へ長く伸びています。',
        'さきほどの細長いワード線の、切り口を見ているのです。',
        '溝の両側が、電気の出入り口。',
        '片方はビット線へ、もう片方はキャパシタへつながります。',
    ]),
    ('connect', [
        '続いて、トランジスタと上の層をつなぎます。',
        '中央にはビット線を通し、両端には、電気を通す柱を立てます。',
        '柱の上にはパッドを重ね、少しずらしてキャパシタを載せるのですわ。',
        'ワード線をオンにすると、電荷はビット線から、溝の底を回り、柱をのぼって、キャパシタに届きます。',
    ]),
    ('capacitor', [
        '続いて最大の難関、キャパシタ。',
        '直径わずか数十ナノメートル、深さはその数十倍という細長い穴を掘り、原子1層ずつ膜を重ねて、電極を作ります。',
        '2枚の電極で薄い膜をはさむ、これが電気をためるしくみです。',
    ]),
    ('finish', [
        '最後に金属の配線でつなぎ、1つずつ電気的に検査。',
        'チップに切り分けて、パッケージに封止すれば完成です。',
    ]),
    ('summary', [
        '工程は数百以上、期間は3か月以上。',
        '原子レベルの加工の積み重ねが、DRAMを生み出しているのですわ。',
    ]),
]

# 読み上げ用の置換(表示表記 → 読み)。句読点の構造は変えないこと
READING = [
    ('DRAM', 'ディーラム'),
    ('EUV', 'イーユーブイ'),
    ('いちばん上に', 'いちばんうえに'),
    ('行を選ぶ', 'ぎょうを選ぶ'),
    ('その行の', 'そのぎょうの'),
    ('その下では', 'そのしたでは'),
]

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def api(path, params, body=None):
    url = f'{VV}{path}?{urllib.parse.urlencode(params)}'
    req = urllib.request.Request(url, data=body if body is not None else b'', method='POST',
                                 headers={'Content-Type': 'application/json'})
    with _opener.open(req, timeout=120) as r:
        return r.read()

def reading(s):
    for a, b in READING:
        s = s.replace(a, b)
    return s

def synth_sentence(text):
    """1文を合成し (波形, 節ごとの終了位置の割合, 読み) を返す"""
    q = json.loads(api('/audio_query', {'text': reading(text), 'speaker': STYLE}))
    q.update(speedScale=SPEED, intonationScale=INTONATION, prePhonemeLength=0.06, postPhonemeLength=0.06,
             outputSamplingRate=SR, outputStereo=False, volumeScale=1.0)
    wav = api('/synthesis', {'speaker': STYLE}, json.dumps(q).encode('utf-8'))
    with wave.open(io.BytesIO(wav)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    # モーラ長から「、」(pause_mora)の位置を求める → 節の境界
    pre, post = q['prePhonemeLength'], q['postPhonemeLength']
    t, bounds = pre, []
    for ap in q['accent_phrases']:
        for m in ap['moras']:
            t += (m.get('consonant_length') or 0) + m['vowel_length']
        pm = ap.get('pause_mora')
        if pm:
            bounds.append(t + pm['vowel_length'] / 2)
            t += pm['vowel_length']
    total = t + post
    return x, [b / total for b in bounds], q['kana']

def split_clauses(sentence):
    parts = [p for p in sentence.split('、')]
    return [p + ('、' if i < len(parts) - 1 else '') for i, p in enumerate(parts)]

def merge_captions(clauses):
    """節を CAPTION_MAX 文字以内でまとめて字幕にする"""
    caps, cur = [], None
    for c in clauses:
        if cur and len(cur['text']) + len(c['text']) <= CAPTION_MAX:
            cur['text'] += c['text']; cur['b'] = c['b']
        else:
            cur = dict(c); caps.append(cur)
    for c in caps:
        c['text'] = c['text'].rstrip('、')
    return caps

track = np.zeros(0, dtype=np.float32)
timeline, t0 = [], 0.0
for sid, sentences in SCENES:
    cur = t0 + LEAD
    clauses, captions = [], []
    for si, sent in enumerate(sentences):
        x, fr, kana = synth_sentence(sent)
        dur = len(x) / SR
        parts = split_clauses(sent)
        if len(fr) != len(parts) - 1:   # ポーズの数が合わない場合は文字数で按分
            tot = sum(len(p) for p in parts); acc = 0; fr = []
            for p in parts[:-1]:
                acc += len(p); fr.append(acc / tot)
        edges = [0.0] + fr + [1.0]
        sc = [{'a': round(cur + edges[i] * dur, 3), 'b': round(cur + edges[i + 1] * dur, 3), 'text': p}
              for i, p in enumerate(parts)]
        clauses += sc
        captions += merge_captions(sc)
        s = int(cur * SR)
        if len(track) < s + len(x):
            track = np.pad(track, (0, s + len(x) - len(track)))
        f = 480
        x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        track[s:s + len(x)] += x
        print(f'{cur:6.2f}s +{dur:5.2f}s  {sent}\n{"":16}{kana}')
        cur += dur + (SENT_GAP if si < len(sentences) - 1 else 0)
    end = cur + TAIL + (END_HOLD if sid == SCENES[-1][0] else 0)
    end = round(end * FPS) / FPS   # フレーム境界に揃える
    timeline.append({'id': sid, 'start': round(t0, 4), 'dur': round(end - t0, 4),
                     'clauses': clauses, 'captions': captions})
    t0 = end
TOTAL = t0
track = np.pad(track, (0, max(0, int(round(TOTAL * SR)) - len(track))))[:int(round(TOTAL * SR))]
track = track / (np.max(np.abs(track)) or 1) * 0.85

with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((track * 32767).astype(np.int16).tobytes())

# フレームごとの音量(画面の話者インジケーター用)
hop = SR // FPS
n = len(track) // hop
env = np.sqrt(np.mean(track[:n * hop].reshape(n, hop) ** 2, axis=1))
env = np.clip(env / (np.percentile(env, 98) or 1), 0, 1)

data = {'fps': FPS, 'total': round(TOTAL, 4), 'speaker': '四国めたん', 'scenes': timeline,
        'env': [round(float(v), 2) for v in env]}
with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as f:
    f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMELINE = ' + json.dumps(data, ensure_ascii=False) + ';\n')

def ts(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
caps = [c for s in timeline for c in s['captions']]
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, c in enumerate(caps, 1):
        nxt = caps[i]['a'] if i < len(caps) else TOTAL
        f.write(f"{i}\n{ts(c['a'])} --> {ts(min(c['b'] + 0.25, nxt - 0.02))}\n{c['text']}\n\n")

with open(os.path.join(HERE, 'narration_script.txt'), 'w', encoding='utf-8') as f:
    f.write('DRAMの製造プロセス ナレーション原稿(VOICEVOX:四国めたん)\n\n')
    for s, (sid, sentences) in zip(timeline, SCENES):
        f.write(f"[{int(s['start'] // 60)}:{s['start'] % 60:04.1f}] {sid}\n" + '\n'.join(sentences) + '\n\n')

print(f'total {TOTAL:.2f}s  scenes: ' + ', '.join(f"{s['id']}={s['dur']:.1f}" for s in timeline))
