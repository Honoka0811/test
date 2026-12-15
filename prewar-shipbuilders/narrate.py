# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を合成し、音声・字幕・タイミング表を書き出す。

  python3 narrate.py           # output/narration.wav, output/subtitles_ja.srt, timing.js を生成
  python3 narrate.py --kana    # 読み(アクセント付きカナ)だけ表示して確認

環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  0.vvm を置いたディレクトリ
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ
  VOICEVOX_STYLE スタイルID(既定 2 = 四国めたん ノーマル)

原稿の書き方:
  read … 読み上げ用テキスト。「、」の直後に "/" を置くと、そこが区切り(キュー)になる。
  subs … 画面字幕。文字列 1 つが区切り 1 つ分。(文字列, n) とすると区切り n 個分をまとめて表示。
"""
import sys, os, io, json, wave, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
SPEED = 1.17          # 話速
INTONATION = 1.12     # 抑揚
GAP_LINE = 0.14       # 同じシーン内の文間
GAP_SCENE = 0.40      # シーン間
LEAD = 0.35           # 冒頭の無音
TAIL = 3.2            # 最後の文のあと(クレジット表示)

# (シーン, 読み上げテキスト, 字幕)
LINES = [
    ('hook', '戦艦武蔵を造ったのは、/海軍じゃなくて民間企業なのよ。',
        ['戦艦「武蔵」を造ったのは', '海軍じゃなくて\n民間企業なのよ']),
    ('hook', 'あの軍艦は、どこ生まれ?', ['あの軍艦は、どこ生まれ?']),
    ('hook', '戦前日本の造船会社を、/一気に見ていくわよ。', ['戦前日本の造船会社を', '一気に見ていくわよ']),

    ('mitsubishi', 'まずは三菱、長崎造船所。', ['まずは三菱・長崎造船所']),
    ('mitsubishi', '戦艦霧島、/日向、/そして武蔵の生まれ故郷よ。',
        [('戦艦「霧島」「日向」', 2), 'そして「武蔵」の\n生まれ故郷よ']),
    ('mitsubishi', '武蔵は、棕櫚縄のすだれで、/船台ごと隠して造られたの。',
        ['「武蔵」は棕櫚縄のすだれで', '船台ごと隠して\n造られたの']),
    ('mitsubishi', '重巡も、古鷹から利根まで、/七隻がここ生まれ。',
        ['重巡も「古鷹」から\n「利根」まで', '7隻がここ生まれ']),

    ('kawasaki', 'ライバルは、神戸の川崎造船所。', ['ライバルは\n神戸の川崎造船所']),
    ('kawasaki', '川崎の榛名と、三菱の霧島は、/民間初の主力艦。',
        ['川崎の「榛名」と\n三菱の「霧島」は', '民間初の主力艦']),
    ('kawasaki', '竣工は、まったくの同日よ。', ['竣工はまったくの同日よ']),
    ('kawasaki', '空母瑞鶴と大鳳、/重巡摩耶もここ。', ['空母「瑞鶴」と「大鳳」', '重巡「摩耶」もここ']),

    ('destroyer', '駆逐艦といえば、/西の藤永田、/東の浦賀。',
        ['駆逐艦といえば', ('西の藤永田、東の浦賀', 2)]),
    ('destroyer', '姉妹艦でも、/雷は浦賀、/電は大阪の藤永田生まれ。',
        ['姉妹艦でも', '「雷」は浦賀', '「電」は大阪の\n藤永田生まれ']),
    ('destroyer', '佐世保の時雨だって、/生まれは浦賀なのよ。',
        ['「佐世保の時雨」だって', '生まれは浦賀なのよ']),

    ('ishikawajima', '東京の石川島は、/幕末に水戸藩が開いた老舗。',
        ['東京の石川島は', '幕末に水戸藩が\n開いた老舗']),
    ('ishikawajima', 'ここで生まれた駆逐艦天霧は、/のちにケネディ中尉の魚雷艇を、/真っ二つにしたわ。',
        ['ここで生まれた\n駆逐艦「天霧」は', 'のちにケネディ中尉の\n魚雷艇を', '真っ二つにしたわ']),

    ('harima', '播磨造船所は、陸軍の御用達。', ['播磨造船所は\n陸軍の御用達']),
    ('harima', '揚陸艦の元祖、神州丸と、/空母そっくりのあきつ丸を造ったの。',
        ['揚陸艦の元祖「神州丸」と', '空母そっくりの\n「あきつ丸」を造ったの']),

    ('yokohama', '横浜船渠は、/いまも山下公園に浮かぶ、氷川丸の故郷。',
        ['横浜船渠は', 'いまも山下公園に浮かぶ\n「氷川丸」の故郷']),
    ('yokohama', '空母龍驤の船体も、ここ生まれよ。', ['空母「龍驤」の船体も\nここ生まれよ']),

    ('others', '大阪鉄工所、三井の玉、浅野の鶴見は、/戦時中、海防艦を量産したわ。',
        ['大阪鉄工所、三井の玉\n浅野の鶴見は', '戦時中、海防艦を\n量産したわ']),

    ('arsenal', 'そして本家本元、海軍工廠。', ['そして本家本元\n海軍工廠']),
    ('arsenal', '呉で大和、/横須賀で翔鶴と信濃が生まれたわ。',
        ['呉で「大和」', '横須賀で「翔鶴」と\n「信濃」が生まれたわ']),

    ('outro', 'ここで磨かれた技術が、/戦後、日本を世界一の造船国に押し上げたの。',
        ['ここで磨かれた技術が', '戦後、日本を世界一の\n造船国に押し上げたの']),
    ('outro', 'あなたの推し艦は、どこ生まれ?', ['あなたの推し艦は\nどこ生まれ?']),
]

# 読みとアクセントを固定する語(表記, カナ, アクセント核の位置。0 = 平板)
WORDS = [
    ('武蔵', 'ムサシ', 1), ('霧島', 'キリシマ', 0), ('日向', 'ヒュウガ', 1), ('榛名', 'ハルナ', 1),
    ('瑞鶴', 'ズイカク', 0), ('大鳳', 'タイホウ', 0), ('摩耶', 'マヤ', 1), ('古鷹', 'フルタカ', 0),
    ('利根', 'トネ', 1), ('藤永田', 'フジナガタ', 0), ('浦賀', 'ウラガ', 0), ('雷', 'イカズチ', 0),
    ('電', 'イナズマ', 0), ('時雨', 'シグレ', 0), ('天霧', 'アマギリ', 0), ('神州丸', 'シンシュウマル', 4),
    ('あきつ丸', 'アキツマル', 3), ('氷川丸', 'ヒカワマル', 3), ('龍驤', 'リュウジョウ', 0),
    ('翔鶴', 'ショウカク', 0), ('信濃', 'シナノ', 1), ('大和', 'ヤマト', 1), ('呉', 'クレ', 0),
    ('海軍工廠', 'カイグンコウショウ', 5), ('横浜船渠', 'ヨコハマセンキョ', 5), ('棕櫚縄', 'シュロナワ', 0),
    ('船台', 'センダイ', 0), ('重巡', 'ジュウジュン', 0), ('海防艦', 'カイボウカン', 0),
    ('推し艦', 'オシカン', 0), ('石川島', 'イシカワジマ', 0), ('播磨', 'ハリマ', 0), ('長崎', 'ナガサキ', 2), ('造船所', 'ゾウセンジョ', 0),
    ('御用達', 'ゴヨウタシ', 0), ('玉', 'タマ', 2), ('七隻', 'ナナセキ', 2), ('魚雷艇', 'ギョライテイ', 0),
    ('主力艦', 'シュリョクカン', 0), ('民間初', 'ミンカンハツ', 5), ('造船国', 'ゾウセンコク', 3),
    ('姉妹艦', 'シマイカン', 0), ('揚陸艦', 'ヨウリクカン', 0), ('本家本元', 'ホンケホンモト', 1),
]


def load_engine():
    from voicevox_core import UserDictWord
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile, UserDict
    ort_path = os.environ.get('VOICEVOX_ORT') or glob.glob('/home/user/vv/ort/*/lib/libvoicevox_onnxruntime.so')[0]
    ojt = OpenJtalk(os.environ.get('VOICEVOX_DICT', '/home/user/vv/open_jtalk_dic_utf_8-1.11'))
    ud = UserDict()
    for surface, kana, accent in WORDS:
        ud.add_word(UserDictWord(surface=surface, pronunciation=kana, accent_type=accent, priority=8))
    ojt.use_user_dict(ud)
    synth = Synthesizer(Onnxruntime.load_once(filename=ort_path), ojt)
    for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
        with VoiceModelFile.open(f) as m:
            synth.load_voice_model(m)
    style = int(os.environ.get('VOICEVOX_STYLE', '2'))
    name = next(c.name + '/' + st.name for c in synth.metas() for st in c.styles if st.id == style)
    print('engine: VOICEVOX', name)
    return synth, style


def mora_len(m):
    return (m.consonant_length or 0.0) + m.vowel_length


def _get_len(pm):
    # voicevox_core のバージョンによって pause_mora が dict で返ることがある
    return pm['vowel_length'] if isinstance(pm, dict) else pm.vowel_length


def _set_len(pm, v):
    if isinstance(pm, dict):
        pm['vowel_length'] = v
    else:
        pm.vowel_length = v


def synth_line(synth, style, read):
    """1 文を合成し、(波形, 区切り位置[秒]のリスト, カナ) を返す。"""
    parts = read.split('/')
    text = ''.join(parts)
    # 区切りが何番目の「、」の直後にあるか
    marks, n = [], 0
    for p in parts[:-1]:
        n += p.count('、')
        marks.append(n)
    q = synth.create_audio_query(text, style)
    q.speed_scale = SPEED
    q.intonation_scale = INTONATION
    q.pre_phoneme_length = 0.08
    q.post_phoneme_length = 0.08
    # 「、」のポーズを少し詰める
    for ap in q.accent_phrases:
        if ap.pause_mora is not None:
            _set_len(ap.pause_mora, min(_get_len(ap.pause_mora), 0.22))
    # 区切り時刻 = n 番目のポーズの中央
    t, pauses = q.pre_phoneme_length, []
    for ap in q.accent_phrases:
        t += sum(mora_len(m) for m in ap.moras)
        if ap.pause_mora is not None:
            pauses.append(t + _get_len(ap.pause_mora) / 2)
            t += _get_len(ap.pause_mora)
    total = t + q.post_phoneme_length
    if marks and max(marks) > len(pauses):
        raise SystemExit(f'区切りの数が合いません: {read}  (ポーズ {len(pauses)} 個)')
    wav = synth.synthesis(q, style)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    dur = len(x) / sr
    cuts = [pauses[m - 1] / total * dur for m in marks]
    if sr != SR:
        n2 = int(len(x) * SR / sr)
        x = np.interp(np.linspace(0, len(x) - 1, n2), np.arange(len(x)), x).astype(np.float32)
    return x, cuts, q.kana


def main():
    synth, style = load_engine()
    if '--kana' in sys.argv:
        for _, read, _ in LINES:
            print(read.replace('/', ''), '\n   ', synth.create_audio_query(read.replace('/', ''), style).kana)
        return
    os.makedirs(OUT, exist_ok=True)
    t = LEAD
    chunks, pieces, lines = [], [], []
    prev_scene = None
    for li, (scene, read, subs) in enumerate(LINES):
        x, cuts, kana = synth_line(synth, style, read)
        if prev_scene is not None:
            t += GAP_SCENE if scene != prev_scene else GAP_LINE
        prev_scene = scene
        dur = len(x) / SR
        edges = [0.0] + cuts + [dur]
        segs = [(t + a, t + b) for a, b in zip(edges[:-1], edges[1:])]
        # 字幕を区切りに割り当てる
        i = 0
        for s in subs:
            text, n = (s, 1) if isinstance(s, str) else s
            chunks.append({'line': li, 'scene': scene, 'start': round(segs[i][0], 3),
                           'end': round(segs[i + n - 1][1], 3), 'text': text})
            i += n
        if i != len(segs):
            raise SystemExit(f'字幕と区切りの数が合いません: {read}')
        lines.append({'scene': scene, 'start': round(t, 3), 'end': round(t + dur, 3),
                      'cues': [round(a, 3) for a, _ in segs]})
        pieces.append((t, x))
        print(f'{t:6.2f}s  {dur:5.2f}s  {kana}')
        t += dur
    total = round(t + TAIL, 2)

    track = np.zeros(int(total * SR), dtype=np.float32)
    for start, x in pieces:
        s = int(start * SR)
        track[s:s + len(x)] += x
    track = track / (np.max(np.abs(track)) or 1) * 0.89
    with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((track * 32767).astype(np.int16).tobytes())

    # シーンの開始時刻(最初の文の少し前)
    scenes, order = {}, []
    for ln in lines:
        if ln['scene'] not in scenes:
            scenes[ln['scene']] = {'start': 0.0 if not order else round(ln['start'] - GAP_SCENE * 0.6, 3)}
            order.append(ln['scene'])
    for a, b in zip(order[:-1], order[1:]):
        scenes[a]['end'] = scenes[b]['start']
    scenes[order[-1]]['end'] = total
    timing = {'total': total, 'scenes': scenes, 'order': order, 'lines': lines, 'subs': chunks}
    with open(os.path.join(HERE, 'timing.js'), 'w', encoding='utf-8') as f:
        f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMING = ' + json.dumps(timing, ensure_ascii=False, indent=1) + ';\n')

    def ts(v):
        ms = int(round(v * 1000))
        return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
        for i, c in enumerate(chunks, 1):
            end = chunks[i]['start'] if i < len(chunks) and chunks[i]['start'] - c['end'] < 0.5 else c['end'] + 0.25
            f.write(f"{i}\n{ts(c['start'])} --> {ts(end)}\n{c['text'].replace(chr(10), '')}\n\n")
    print(f'total {total}s  ->  output/narration.wav, output/subtitles_ja.srt, timing.js')


if __name__ == '__main__':
    main()
