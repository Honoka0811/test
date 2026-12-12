# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を合成し、音声の長さから動画のタイムラインを決める。

出力:
  output/narration.wav   ナレーションのみ(48kHz mono)
  timeline.js            render.html が読むシーン/字幕タイミング (window.TIMELINE)
  output/subtitles_ja.srt

使い方: python3 narrate.py [--check]   (--check は読みの確認だけ行い、音声を書き出さない)
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  *.vvm を置いたディレクトリ(四国めたんは 0.vvm)
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ(省略時は pyopenjtalk 同梱のもの)
  VOICEVOX_STYLE スタイルID(既定 2 = 四国めたん ノーマル)
"""
import sys, os, io, wave, glob, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
SPEED = 1.16        # 話速
INTONATION = 1.15   # 抑揚
COMMA_PAUSE = 0.20  # 「、」の間(秒)
SENT_GAP = 0.32     # 文と文の間(秒)
LEAD = 0.50         # シーン開始からナレーション開始まで
TAIL = 0.55         # ナレーション終了からシーン終了まで
END_HOLD = 1.6      # 最終シーンの余韻

# シーン = 文のリスト、文 = 字幕チャンク (表示, 読み) のリスト。
# 読みは VOICEVOX に渡すテキスト(英字・数字は誤読を避けるためカナ/かなで書く)。
# チャンクは「、」で連結して 1 文として合成する。
# 読みが '@' で始まる文は VOICEVOX のカナ記法(AquesTalk 風。' がアクセント核、/ が句切り、_ が無声化)で、
# 自動の読み・アクセントが不自然な箇所だけ手で指定している(1 文の全チャンクを '@' で揃えること)。
SCENES = [
    ('title', [
        [('スマホやSSDに入っているメモリ', 'スマホやエスエスディーに入っているメモリ'),
         ('3D NAND', 'スリーディーナンド')],
        [('その正体は', 'その正体は'),
         ('数百層を積み上げた', '数百層を積み上げた'),
         ('ナノサイズの高層ビルなのよ', 'ナノサイズの高層ビルなのよ')],
        [('どうやって作るのか', 'どうやって作るのか'),
         ('わたくし四国めたんが解説するわ', 'わたくし、四国メタンが解説するわ')],
    ]),
    ('why', [
        [('昔のNANDは', '昔のナンドは'),
         ('セルを平面に並べて小さくしてきたの', 'セルを平面に並べて小さくしてきたの')],
        [('でも微細化はもう限界', 'でも微細化は、もう限界')],
        [('だから横ではなく', 'だから横ではなく'),
         ('縦に積むことにしたのよ', '縦に積むことにしたのよ')],
    ]),
    ('s1', [
        [('ステップ1', "@_ステ'ップ/イチ'"), ('積層', "@セ_キソオ'")],
        [('シリコンウェハの上に', 'シリコンウェハの上に'),
         ('酸化膜と窒化膜を', '酸化膜と窒化膜を'),
         ('交互に重ねていくわ', '交互に重ねていくわ')],
        [('最新世代では', '最新世代では'),
         ('300層を超えるのよ', 'さんびゃくそうを超えるのよ')],
    ]),
    ('s2', [
        [('ステップ2', "@_ステ'ップ/ニ'"), ('階段づくり', "@カイダンズ'クリ")],
        [('端を一段ずつ削って', '端を一段ずつ削って'),
         ('階段の形にするの', '階段の形にするの')],
        [('あとで各層に', 'あとで各層に'),
         ('電極をつなぐためよ', '電極をつなぐためよ')],
    ]),
    ('s3', [
        [('ステップ3', "@_ステ'ップ/サン'"), ('メモリホール', "@メモリホ'オル")],
        [('すべての層を貫く', 'すべての層を貫く'),
         ('深い穴をあけるわ', '深い穴をあけるわ')],
        [('直径は髪の毛の千分の一', '直径は髪の毛のせんぶんのいち'),
         ('約100ナノメートル', '約ひゃくナノメートル')],
        [('ここが一番の難所なの', 'ここが一番の難所なの')],
    ]),
    ('s4', [
        [('ステップ4', "@_ステ'ップ/ヨ'ン"), ('メモリ膜とチャネル', "@メモリマ_クト'/チャ'ネル")],
        [('穴の内側に', '穴の内側に'),
         ('電荷をためる膜と', '電荷をためる膜と'),
         ('シリコンのチャネルをつくるわ', 'シリコンのチャネルをつくるわ')],
        [('原子を一層ずつ重ねる', '原子を一層ずつ重ねる'),
         ('ALDという技術を使うのよ', 'エーエルディーという技術を使うのよ')],
    ]),
    ('s5', [
        [('ステップ5', "@_ステ'ップ/ゴ'"), ('窒化膜の除去', "@チッカ'マクノ/ジョ'キョ")],
        [('細い溝を掘って', "@ホソ'イ/ミゾオ'/ホ'ッテ"),
         ('そこから薬液を流し込み', "@ソコカラ'/ヤク'エキオ/ナガ_シコ'ミ"),
         ('窒化膜だけを溶かすわ', "@チッカ'マクダケオ/トカ'スワ")],
        [('層と層の間が', '層と層のあいだが'),
         ('空洞になるの', '空洞になるの')],
    ]),
    ('s6', [
        [('ステップ6', "@_ステ'ップ/ロク'"), ('ワード線の形成', "@ワアドセンノ'/ケエセエ'")],
        [('空洞にタングステンを埋め込むの', '空洞にタングステンを埋め込むの')],
        [('これが', "@コレガ'"),
         ('セルを制御するワード線になるわ', "@セ'ルオ/セ'エギョ/スル'/ワアドセンニ'/ナ'ルワ")],
    ]),
    ('s7', [
        [('ステップ7', "@_ステ'ップ/ナ'ナ"), ('配線と貼り合わせ', "@ハイセント'/ハリアワセ'")],
        [('階段に電極を立てて', '階段に電極を立てて'),
         ('配線をつなぐわ', '配線をつなぐわ')],
        [('最新世代では', '最新世代では'),
         ('制御回路を別のウェハで作るの', '制御回路を別のウェハで作るの')],
        [('セルを作るときの高い熱で', 'セルを作るときの高い熱で'),
         ('回路を傷めないためよ', '回路を傷めないためよ')],
        [('最後に二枚を貼り合わせて', "@サ'イゴニ/ニ'マイオ/ハリアワセ'テ"),
         ('完成よ', "@カンセエヨ'")],
    ]),
    ('summary', [
        [('積んで', '積んで'), ('掘って', '掘って'), ('埋めて', '埋めて'), ('置き換える', '置き換える')],
        [('これが3D NANDの作り方', 'これがスリーディーナンドの作り方')],
        [('覚えておくといいわ', '覚えておくといいわ')],
    ]),
]


def _dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d:
        return d
    import pyopenjtalk
    d = os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')
    if not os.path.isdir(d):
        pyopenjtalk.g2p('あ')  # 初回は辞書を自動ダウンロードする
    return d


class Voicevox:
    def __init__(self):
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=os.environ.get(
            'VOICEVOX_ORT', '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
        self.synth = Synthesizer(ort, OpenJtalk(_dict_dir()))
        for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
            with VoiceModelFile.open(f) as m:
                self.synth.load_voice_model(m)
        self.style = int(os.environ.get('VOICEVOX_STYLE', '2'))
        self.name = next(c.name + '(' + st.name + ')' for c in self.synth.metas() for st in c.styles if st.id == self.style)
        print('engine: VOICEVOX', self.name)

    def query(self, text, kana=False):
        q = (self.synth.create_audio_query_from_kana if kana else self.synth.create_audio_query)(text, self.style)
        q.speed_scale = SPEED
        q.intonation_scale = INTONATION
        q.pre_phoneme_length = 0.0
        q.post_phoneme_length = 0.0
        for ap in q.accent_phrases:
            pm = ap.pause_mora
            if isinstance(pm, dict):   # voicevox_core 0.17 では dict で返る
                pm['vowel_length'] = COMMA_PAUSE * SPEED  # 合成時に speed で割られる
            elif pm is not None:
                pm.vowel_length = COMMA_PAUSE * SPEED
        return q

    def wav(self, q):
        data = self.synth.synthesis(q, self.style)
        with wave.open(io.BytesIO(data)) as w:
            assert w.getnchannels() == 1
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        return resample(x, sr)


def resample(x, sr):
    """VOICEVOX の出力(24kHz)を SR に変換する(帯域制限つき FFT リサンプル)。"""
    if sr == SR:
        return x
    n = len(x)
    m = int(round(n * SR / sr))
    X = np.fft.rfft(x)
    Y = np.zeros(m // 2 + 1, dtype=complex)
    k = min(len(X), len(Y))
    Y[:k] = X[:k]
    return (np.fft.irfft(Y, m) * (m / n)).astype(np.float32)


def mora_len(m):
    return (m.consonant_length or 0.0) + m.vowel_length


def chunk_times(q, n_chunks, total):
    """文の中で各チャンクが話される区間 [(t0, t1)] を返す(「、」の位置 = pause_mora から求める)。"""
    bounds, t = [], 0.0
    for ap in q.accent_phrases:
        t += sum(mora_len(m) for m in ap.moras) / SPEED
        if ap.pause_mora is not None:
            pm = ap.pause_mora
            p = (pm['vowel_length'] if isinstance(pm, dict) else pm.vowel_length) / SPEED
            bounds.append((t, t + p))
            t += p
    return bounds, t


def main():
    check = '--check' in sys.argv
    vv = Voicevox()
    os.makedirs(OUT, exist_ok=True)
    pieces = []     # (開始秒, 波形)
    scenes = []
    t = 0.0
    for sid, sentences in SCENES:
        s0 = t
        t += LEAD
        cues = []
        for sent in sentences:
            # チャンクの読みに「、」が含まれる場合、その pause はチャンク境界として数えない
            kana = sent[0][1].startswith('@')
            assert all(r.startswith('@') == kana for _, r in sent), sent
            sent = [(d, r.lstrip('@')) for d, r in sent]
            reading = '、'.join(r for _, r in sent) + ('' if kana else '。')
            q = vv.query(reading, kana)
            if check:
                print(f'[{sid}] {q.kana}')
                continue
            x = vv.wav(q)
            dur = len(x) / SR
            bounds, tq = chunk_times(q, len(sent), dur)
            # 各チャンクの読みに含まれる「、」の数だけ境界を読み飛ばす
            edges, bi = [], 0
            for k, (_, r) in enumerate(sent[:-1]):
                bi += r.count('、')
                edges.append(bounds[bi] if bi < len(bounds) else None)
                bi += 1
            if any(e is None for e in edges) or abs(tq - dur) > 0.25:
                # フォールバック: 文字数で按分
                print('  ! timing fallback:', reading, f'(query {tq:.2f}s / wav {dur:.2f}s)')
                tot = sum(len(r) for _, r in sent); acc = 0.0; edges = []
                for _, r in sent[:-1]:
                    acc += len(r) / tot * dur
                    edges.append((acc, acc))
            a = 0.0
            for k, (disp, _) in enumerate(sent):
                b = edges[k][0] if k < len(edges) else dur
                cues.append({'t0': round(t + a, 3), 't1': round(t + b, 3), 'text': disp})
                a = edges[k][1] if k < len(edges) else dur
            f = 240
            x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
            pieces.append((t, x))
            t += dur + SENT_GAP
        if check:
            continue
        t += TAIL - SENT_GAP
        if sid == SCENES[-1][0]:
            t += END_HOLD
        t = round(t * 30) / 30  # シーン境界をフレームに合わせる
        # 字幕は次のチャンクが始まるまで表示し続ける(文末は少しだけ残す)
        for k, c in enumerate(cues):
            c['show1'] = cues[k + 1]['t0'] if k + 1 < len(cues) else round(min(c['t1'] + 0.45, t), 3)
            if c['show1'] - c['t1'] > 0.5:
                c['show1'] = round(c['t1'] + 0.45, 3)
        scenes.append({'id': sid, 't0': round(s0, 3), 't1': round(t, 3), 'cues': cues})
        print(f'{sid:8s} {s0:6.2f} → {t:6.2f}  ({t - s0:5.2f}s, {len(cues)} cues)')
    if check:
        return

    total = t
    track = np.zeros(int(total * SR) + SR // 10, dtype=np.float32)
    for start, x in pieces:
        s = int(start * SR)
        track[s:s + len(x)] += x
    track = track[:int(total * SR)]
    track = track / (np.max(np.abs(track)) or 1) * 0.85
    with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((track * 32767).astype(np.int16).tobytes())

    tl = {'fps': 30, 'duration': round(total, 3), 'voice': vv.name, 'scenes': scenes}
    with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as f:
        f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMELINE = ' + json.dumps(tl, ensure_ascii=False, indent=1) + ';\n')
    with open(os.path.join(OUT, 'timeline.json'), 'w', encoding='utf-8') as f:
        json.dump(tl, f, ensure_ascii=False, indent=1)

    def ts(v):
        ms = int(round(v * 1000))
        return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    # SRT は文単位にまとめる(チャンク単位だと細かすぎるため)
    n = 0
    with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
        for (sid, sentences), sc in zip(SCENES, scenes):
            k = 0
            for sent in sentences:
                cs = sc['cues'][k:k + len(sent)]; k += len(sent)
                n += 1
                f.write(f"{n}\n{ts(cs[0]['t0'])} --> {ts(cs[-1]['show1'])}\n{'、'.join(c['text'] for c in cs)}。\n\n")
    print(f'total {total:.2f}s  → narration.wav / timeline.js / subtitles_ja.srt')


if __name__ == '__main__':
    main()
