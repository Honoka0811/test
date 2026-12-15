# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を 1 文ずつ合成し、その長さからタイムラインを組み立てる。
出力:
  timeline.js              render.html が読むシーン構成・字幕タイミング(window.TIMELINE)
  output/narration.wav     ナレーション音声(48kHz モノラル)
  output/subtitles_ja.srt  字幕
使い方: python3 narrate.py
環境変数:
  VOICEVOX_HOME   setup_voicevox.sh の展開先(既定 ~/vv)。以下 3 つは個別に上書きする場合のみ
  VOICEVOX_ORT    libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS   *.vvm を置いたディレクトリ
  VOICEVOX_DICT   Open JTalk 辞書ディレクトリ
  VOICEVOX_STYLE  スタイルID(既定 2 = 四国めたん ノーマル。0 = あまあま / 6 = ツンツン)
  VOICEVOX_SPEED  話速(既定 1.25)
"""
import os, io, re, json, wave, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
VV = os.environ.get('VOICEVOX_HOME', os.path.expanduser('~/vv'))
SR = 48000
SPEED = float(os.environ.get('VOICEVOX_SPEED', '1.25'))

LEAD = 0.30       # シーン開始 → 最初の文まで
GAP = 0.14        # 同じシーン内の文と文の間
TAIL = 0.22       # 最後の文 → シーン終了まで
SOLO_HOLD = 0.45  # 1 文だけの順位シーンは写真を見せるために少し長く
END_HOLD = 0.9    # 最終シーンの余韻

# ------------------------------------------------------------
# 台本。lines は (字幕, 読み上げ用テキスト or None)。
# ------------------------------------------------------------
def rank(n, name, kind, pref, desc, lines, group=None):
    return dict(type='rank', rank=n, name=name, kind=kind, pref=pref, desc=desc, group=group, lines=lines)

SCENES = [
    dict(type='title', lines=[
        ('女子大限定!大学ランキング TOP10', '女子大限定!大学ランキング、トップテン!'),
        ('入試の難易度と評判をもとにした目安です', '入試の難易度と評判をもとにした目安です。'),
    ]),
    rank(10, '聖心女子大学', '私立', '東京', '伝統のある名門校', [
        ('第10位 聖心女子大学', '第10位、聖心女子大学。'),
        ('伝統のある名門校です', '伝統のある名門校です。'),
    ]),
    rank(9, '昭和女子大学', '私立', '東京', '就職実績で近年評価が高い', [
        ('第9位 昭和女子大学', '第9位、昭和女子大学。'),
        ('就職実績で、近年評価が高まっています', '就職実績で、近年評価が高まっています。'),
    ]),
    rank(8, '神戸女学院大学', '私立', '兵庫', '関西私立女子大の上位', [
        ('第8位 神戸女学院大学', '第8位、神戸女学院大学。'),
    ], group='関西'),
    rank(7, '同志社女子大学', '私立', '京都', '関西私立女子大の上位', [
        ('第7位 同志社女子大学', '第7位、同志社女子大学。'),
    ], group='関西'),
    rank(6, '京都女子大学', '私立', '京都', '関西私立女子大の上位', [
        ('第6位 京都女子大学', '第6位、京都女子大学。'),
        ('この3校は、関西の私立女子大の上位です', 'この3校は、関西の私立女子大の上位です。'),
    ], group='関西'),
    rank(5, '日本女子大学', '私立', '東京', '学部が幅広い', [
        ('第5位 日本女子大学', '第5位、日本女子大学。'),
        ('学部が幅広い大学です', '学部が幅広い大学です。'),
    ], group='御三家'),
    rank(4, '東京女子大学', '私立', '東京', '女子大御三家のひとつ', [
        ('第4位 東京女子大学', '第4位、東京女子大学。'),
    ], group='御三家'),
    rank(3, '津田塾大学', '私立', '東京', '私立最上位・英語教育に強い', [
        ('第3位 津田塾大学', '第3位、津田塾大学。'),
        ('私立の最上位で、英語教育に強い大学です', '私立の最上位で、英語教育に強い大学です。'),
        ('3位〜5位は「女子大御三家」と呼ばれています', '3位から5位は、女子大御三家と呼ばれています。'),
    ], group='御三家'),
    rank(2, '奈良女子大学', '国立', '奈良', '西日本のトップ', [
        ('第2位 奈良女子大学', '第2位、奈良女子大学。'),
        ('西日本トップの国立大学です', '西日本トップの国立大学です。'),
    ]),
    rank(1, 'お茶の水女子大学', '国立', '東京', '女子大の最難関', [
        ('そして第1位は、お茶の水女子大学!', 'そして第1位は、お茶の水女子大学!'),
        ('国立で、女子大の最難関です', '国立で、女子大の最難関です。'),
    ]),
    # 番外編: 医療系は総合的な女子大と同じ物差しで並べにくいので、順位には入れず別枠で紹介する(rank=0 は写真などのキー)
    dict(type='extra', rank=0, name='東京女子医科大学', kind='私立', pref='東京', desc='日本で唯一の女子医科大学', group='医療', lines=[
        ('番外編 医学部なら、東京女子医科大学', '番外編。医学部なら、東京女子医科大学。'),
        ('日本で唯一の女子医科大学です', 'にほんで唯一の、女子医科大学です。'),
    ]),
    dict(type='outro', notes=['順位はあくまで目安', '学部・入試方式で難易度は変わる', '共学化・統合が進行中 → 最新情報を確認'], lines=[
        ('順位はあくまで目安です', '順位はあくまで目安です。'),
        ('学部や入試方式で、難易度は変わります', '学部や入試方式で、難易度は変わります。'),
        ('共学化や統合も進んでいるので、最新情報を確認してくださいね', '共学化や統合も進んでいるので、最新情報を確認してくださいね。'),
    ]),
]

# 「第◯位」は自動解析だと「第」と「◯位」が別のアクセント句になり不自然なので、1 句にまとめてアクセント核を補正する
RANK_KANA = {
    "ジュウイ'": "ジュ'ウイ", "キュウイ'": "キュ'ウイ", "ハチイ'": "ハチ'イ", "ナナイ'": "ナナ'イ", "ロクイ'": "ロク'イ",
    "ゴイ'": "ゴ'イ", "ヨンイ'": "ヨ'ンイ", "サンイ'": "サ'ンイ", "ニイ'": "ニ'イ", "イチイ'": "イチ'イ",
}
def fix_kana(kana):
    for auto, fixed in RANK_KANA.items():
        kana = kana.replace("ダ'イ/" + auto, 'ダイ' + fixed)
    kana = kana.replace("サンイ'カラ/ゴイ'ワ", "サ'ンイカラ/ゴ'イワ")
    kana = kana.replace("ト'ッ_プ/テ'ン", "トップテ'ン")
    return kana

# ------------------------------------------------------------
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
    os.path.join(VV, 'ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so')))
synth = Synthesizer(ort, OpenJtalk(os.environ.get('VOICEVOX_DICT', os.path.join(VV, 'open_jtalk_dic_utf_8-1.11'))))
for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', os.path.join(VV, 'vvms')), '*.vvm'))):
    with VoiceModelFile.open(f) as m:
        synth.load_voice_model(m)
STYLE = int(os.environ.get('VOICEVOX_STYLE', '2'))
VOICE = next((c.name + '/' + st.name) for c in synth.metas() for st in c.styles if st.id == STYLE)
print('engine: VOICEVOX', VOICE, f'speed={SPEED}')

def tts(text):
    kana = fix_kana(synth.create_audio_query(text, STYLE).kana)
    q = synth.create_audio_query_from_kana(kana, STYLE)
    q.speed_scale = SPEED
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.05
    with wave.open(io.BytesIO(synth.synthesis(q, STYLE))) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if sr != SR:
        n = int(len(x) * SR / sr)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[max(0, idx[0] - 900): idx[-1] + 1800]
    f = min(480, len(x) // 4)
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x, kana

# 写真(prepare_photos.py が作る photos/credits.json)。無ければ写真なしで作る
_cred = os.path.join(HERE, 'photos', 'credits.json')
PHOTO_CREDITS = json.load(open(_cred, encoding='utf-8')) if os.path.exists(_cred) else {}

# ---------- 合成しながらタイムラインを組む ----------
clips, cues, scenes = [], [], []
t = 0.0
for si, sc in enumerate(SCENES):
    start = t
    t += LEAD if si else 0.5
    local = []
    for li, (sub, narr) in enumerate(sc['lines']):
        x, kana = tts(narr or sub)
        d = len(x) / SR
        clips.append((t, x))
        cues.append(dict(start=round(t, 3), end=round(t + d, 3), text=sub, scene=si))
        local.append(dict(start=round(t - start, 3), end=round(t - start + d, 3), text=sub))
        print(f'{t:6.2f}s  {d:4.2f}s  {sub}   [{kana}]')
        t += d + (GAP if li < len(sc['lines']) - 1 else 0)
    t += TAIL if si < len(SCENES) - 1 else END_HOLD
    if sc['type'] == 'rank' and len(sc['lines']) == 1: t += SOLO_HOLD
    s = {k: v for k, v in sc.items() if k != 'lines'}
    if sc['type'] in ('rank', 'extra') and str(sc['rank']) in PHOTO_CREDITS:
        c = PHOTO_CREDITS[str(sc['rank'])]
        s['photo'] = dict(file=c['file'], credit=c['credit'], credit_top=bool(c.get('credit_top')))
    s.update(start=round(start, 3), dur=round(t - start, 3), lines=local)
    scenes.append(s)
TOTAL = round(np.ceil(t * 30) / 30, 3)
scenes[-1]['dur'] = round(TOTAL - scenes[-1]['start'], 3)
print(f'total {TOTAL:.2f}s')

os.makedirs(OUT, exist_ok=True)
track = np.zeros(int(TOTAL * SR), dtype=np.float32)
for st, x in clips:
    s = int(st * SR); e = min(s + len(x), len(track))
    track[s:e] += x[:e - s]
track = track / (np.max(np.abs(track)) or 1) * 0.85
with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((track * 32767).astype(np.int16).tobytes())

def ts(x):
    ms = int(round(x * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, c in enumerate(cues):
        nxt = cues[i + 1]['start'] if i + 1 < len(cues) else TOTAL
        f.write(f"{i + 1}\n{ts(c['start'])} --> {ts(min(c['end'] + 0.25, nxt - 0.02))}\n{c['text']}\n\n")

with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as f:
    f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMELINE = ')
    json.dump(dict(fps=30, duration=TOTAL, voice='VOICEVOX:' + VOICE.split('/')[0], scenes=scenes, cues=cues),
              f, ensure_ascii=False, indent=1)
    f.write(';\n')
print('wrote timeline.js, output/narration.wav, output/subtitles_ja.srt')
