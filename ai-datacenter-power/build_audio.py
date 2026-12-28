# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:ずんだもん)を文ごとに合成してタイムラインを作り、BGM をダッキングしてミックスする。
出力: output/narration.wav, output/bgm.wav, output/mix.wav, output/subtitles_ja.srt, timeline.js
映像(render.html)は timeline.js を読んで、音声の長さに合わせてシーンを切り替える。
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  0.vvm を置いたディレクトリ
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ
  VOICEVOX_STYLE スタイルID(既定 3 = ずんだもん ノーマル)
"""
import os, io, sys, json, wave, glob
import numpy as np
from script import SCENES, KANA_FIX
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output'); os.makedirs(OUT, exist_ok=True)
SR = 48000
SPEED = 1.25       # 話速
LEAD = 0.30        # シーン開始 → 最初の文
GAP = 0.16         # 文と文の間
TAIL = 0.45        # 最後の文 → シーン終わり
OUTRO = 2.8        # 最終シーンの後ろに足すクレジット表示時間
STYLE = int(os.environ.get('VOICEVOX_STYLE', '3'))

from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
    '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
synthesizer = Synthesizer(ort, OpenJtalk(os.environ.get('VOICEVOX_DICT', '/home/user/vv/open_jtalk_dic_utf_8-1.11')))
for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
    with VoiceModelFile.open(f) as m:
        synthesizer.load_voice_model(m)
print('voice:', next(c.name + '/' + st.name for c in synthesizer.metas() for st in c.styles if st.id == STYLE))

_used = set()
def query(text):
    """読みを KANA_FIX で直した AudioQuery を返す"""
    q = synthesizer.create_audio_query(text, STYLE)
    kana = q.kana
    for old, new in KANA_FIX:
        if old in kana:
            kana = kana.replace(old, new); _used.add(old)
    if kana != q.kana:
        q = synthesizer.create_audio_query_from_kana(kana, STYLE)
    return q, kana

if '--kana' in sys.argv:   # 読みの確認だけして終わる
    for _, sents in SCENES:
        for speak, _sub in sents:
            print(query(speak)[1])
    unused = [o for o, _ in KANA_FIX if o not in _used]
    if unused: print('未使用の KANA_FIX:', unused)
    sys.exit(0)

def synth(text):
    q, _ = query(text)
    q.speed_scale = SPEED
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.08
    with wave.open(io.BytesIO(synthesizer.synthesis(q, STYLE))) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(len(x) * SR / sr)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    idx = np.where(np.abs(x) > 0.004)[0]
    x = x[max(0, idx[0] - 600): idx[-1] + 1800]
    f = 300
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x

clips, scenes, t = [], [], 0.0
for si, (sid, sents) in enumerate(SCENES):
    start = t; t += LEAD; cues = []
    for speak, sub in sents:
        x = synth(speak)
        clips.append((t, x))
        cues.append({'start': round(t, 3), 'end': round(t + len(x) / SR, 3), 'sub': sub})
        t += len(x) / SR + GAP
    t += TAIL - GAP + (OUTRO if si == len(SCENES) - 1 else 0)
    scenes.append({'id': sid, 'start': round(start, 3), 'dur': round(t - start, 3), 'cues': cues})
    print(f'{sid:10s} {start:6.2f}s  {t - start:5.2f}s')
TOTAL = round(np.ceil(t * 30) / 30, 3)
scenes[-1]['dur'] = round(TOTAL - scenes[-1]['start'], 3)
print('total', TOTAL)

with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as f:
    f.write('// build_audio.py が生成(手で編集しない)\nwindow.TIMELINE = ' +
            json.dumps({'total': TOTAL, 'scenes': scenes}, ensure_ascii=False, indent=1) + ';\n')

def write_wav(name, x):
    with wave.open(os.path.join(OUT, name), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

track = np.zeros(int(TOTAL * SR), dtype=np.float32)
for start, x in clips:
    s = int(start * SR); e = min(s + len(x), len(track))
    track[s:e] += x[:e - s]
track = track / (np.max(np.abs(track)) or 1) * 0.85
write_wav('narration.wav', track)

def ts(v):
    ms = int(round(v * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    i = 0
    for sc in scenes:
        for c in sc['cues']:
            i += 1
            f.write(f"{i}\n{ts(c['start'])} --> {ts(c['end'] + 0.15)}\n{c['sub']}\n\n")

# ---------- BGM をダッキングしながらミックス ----------
music = bgm_mod.generate(TOTAL)[:len(track)]
write_wav('bgm.wav', music)
hop = SR // 20
rms = np.sqrt(np.mean(track[:len(track) // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms):
    envl[i] = max(v, (envl[i - 1] if i else 0.0) * 0.9)
envl = np.repeat(envl, hop); envl = np.pad(envl, (0, len(track) - len(envl)))
speech = np.clip(envl / 0.10, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.36, 0.13
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 8
gain = np.convolve(gain, np.ones(k) / k, mode='same')
mixed = track + music * gain
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
write_wav('mix.wav', mixed)
print('wrote narration.wav bgm.wav mix.wav subtitles_ja.srt timeline.js')
