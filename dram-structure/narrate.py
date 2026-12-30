# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を合成し、音声の実測長からシーンの尺と字幕タイミングを決める。
出力: output/narration.wav / output/subtitles_ja.srt / timeline.js(scene.html が読む) / narration_script.txt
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
    ('intro', [
        'これが、DRAMの中身です。',
        '完成したメモリセルを、ぐるっと回しながら、動く仕組みを見ていきますわ。',
    ]),
    ('tour', [
        'いちばん上に並ぶのが、電荷をためるキャパシタ。',
        '実物は、この何倍も細長い柱です。',
        'その足元には、パッドと、電気を通す柱。',
        '柱の間を走るのが、ビット線です。',
        'ビット線は絶縁膜で包まれていて、柱やパッドには触れません。',
        'その下、シリコンの溝に埋まっているのが、ワード線。',
        'そして斜めに並ぶのが、シリコンの島です。',
    ]),
    ('unit', [
        '島をひとつ、取り出してみましょう。',
        'ビット線を持ち上げると、真下に短い足が出ています。',
        '足のない場所は、絶縁膜の上を通るだけ。',
        '元に戻すと、この足だけが、島の中央に触れます。',
        '両端の柱は、キャパシタへ。',
        'その間を、ワード線が2本横切ります。',
        'つまり、島ひとつにセルが2個です。',
    ]),
    ('switch', [
        'ワード線は、薄い絶縁膜をはさんで、シリコンに埋まっています。',
        'ここに高い電圧をかけると、溝の表面に沿って、電子の通り道ができます。',
        '電圧を下げると道は消えて、キャパシタは切り離されます。',
        'オフのあいだは、わずかにマイナスの電圧をかけて、道を確実にふさぎます。',
        '溝に沿って遠回りさせるのも、狭い場所で、電荷の漏れを抑えるためです。',
    ]),
    ('write', [
        'では、書き込んでみましょう。',
        'まず、ワード線をオン。',
        'ワード線には、ビット線よりさらに高い電圧をかけて、電圧を目減りなく届けます。',
        'ここでビット線を高い電圧にすると、キャパシタが充電されて、これが1です。',
        'ビット線を0ボルトにすれば、0が書き込まれます。',
        'ためる電荷は、電子にして、わずか数万個ぶん。',
    ]),
    ('hold', [
        'ワード線をオフにすると、電荷は閉じ込められます。',
        'それでも、オフのスイッチや、シリコンとの境目から、少しずつ漏れていきます。',
        'だから数十ミリ秒ごとに、読んで書き直す、リフレッシュが必要です。',
    ]),
    ('read', [
        '読むときは、まずビット線を、ちょうど半分の電圧にそろえます。',
        'ワード線をオンにすると、キャパシタの電荷が、ビット線と分け合われます。',
        'ビット線は長く、容量がキャパシタの何倍もあるので、電圧の変化は、0.1ボルトにも届きません。',
        'この小さな差を、ビット線の端のセンスアンプが、基準のビット線と比べます。',
        '高いほうはより高く、低いほうはより低く、一気に押し広げます。',
        '1なら高い電圧へ、0なら0ボルトへ。',
        'スイッチはオンのままなので、増幅された電圧はキャパシタに戻り、データが書き戻されます。',
        'ここまで、わずか数十ナノ秒。',
        '同じワード線につながるセルは、すべて同時に読まれ、同時に書き戻されます。',
    ]),
    ('outro', [
        'ためて、閉じ込めて、比べて、書き戻す。',
        'この小さな仕組みが、1チップに100億個以上。',
        'これが、DRAMですわ。',
    ]),
]

# 読み上げ用の置換(表示表記 → 読み)。句読点の構造は変えないこと
READING = [
    ('DRAM', 'ディーラム'),
    ('いちばん上に', 'いちばんうえに'),
    ('その下、', 'そのした、'),
    ('その間を', 'そのあいだを'),
    ('オフのあいだ', 'オフのあいだ'),
    ('これが1です', 'これがいちです'),
    ('0ボルト', 'ゼロボルト'),
    ('0が書き込まれます', 'ゼロが書き込まれます'),
    ('0.1ボルト', 'れいてんいちボルト'),
    ('1なら', 'いちなら'),
    ('0なら', 'ゼロなら'),
    ('1チップ', 'ワンチップ'),
    ('2本', 'にほん'),
    ('2個', 'にこ'),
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
    f.write('DRAMの構造と動作 ナレーション原稿(VOICEVOX:四国めたん)\n\n')
    for s, (sid, sentences) in zip(timeline, SCENES):
        f.write(f"[{int(s['start'] // 60)}:{s['start'] % 60:04.1f}] {sid}\n" + '\n'.join(sentences) + '\n\n')

print(f'total {TOTAL:.2f}s  scenes: ' + ', '.join(f"{s['id']}={s['dur']:.1f}" for s in timeline))
