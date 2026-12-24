# -*- coding: utf-8 -*-
"""四国めたん(VOICEVOX)でナレーションを合成し、音声の長さからシーンの時間割(timeline.json)を決める。
出力: output/narration.wav / timeline.json / output/subtitles_ja.srt
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  0.vvm を置いたディレクトリ
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ(省略時は pyopenjtalk 同梱のもの)
  VOICEVOX_STYLE スタイルID(既定 2 = 四国めたん ノーマル。0=あまあま 6=ツンツン 4=セクシー)
"""
import os, io, json, wave, glob
import numpy as np
from script_data import INTRO, ITEMS, OUTRO

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output'); os.makedirs(OUT, exist_ok=True)
SR = 48000
MAX_TOTAL = 59.0          # ショート動画として 60 秒未満に収める
STYLE = int(os.environ.get('VOICEVOX_STYLE', '2'))
PAUSE = 0.62             # 句読点の間の倍率
# (ナレーション前の間, 後の間)
PAD_INTRO, PAD_ITEM, PAD_OUTRO = (0.35, 0.45), (0.30, 0.38), (0.35, 1.9)

def _dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d: return d
    import pyopenjtalk
    pyopenjtalk.g2p('あ')  # 辞書が無ければここでダウンロードされる
    return os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')

from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
    '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
synth = Synthesizer(ort, OpenJtalk(_dict_dir()))
for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
    with VoiceModelFile.open(f) as m:
        synth.load_voice_model(m)
name = next((c.name + '/' + st.name) for c in synth.metas() for st in c.styles if st.id == STYLE)
print('voice: VOICEVOX', name)

def tts(text, speed):
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = speed
    q.intonation_scale = 1.2
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.05
    # 句読点の間を少し詰めてテンポを上げる
    for ap in q.accent_phrases:
        pm = ap['pause_mora'] if isinstance(ap, dict) else ap.pause_mora
        if pm is None: continue
        if isinstance(pm, dict): pm['vowel_length'] *= PAUSE
        else: pm.vowel_length *= PAUSE
    wav = synth.synthesis(q, STYLE)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(len(x) * SR / sr)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx): x = x[max(0, idx[0] - 600): idx[-1] + 1800]
    f = 480; x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x

lines = [('intro', INTRO, PAD_INTRO)] + [('item', it, PAD_ITEM) for it in ITEMS] + [('outro', OUTRO, PAD_OUTRO)]
speed = 1.18
for _ in range(8):
    clips = [tts(d['read'], speed) for _, d, _ in lines]
    total = sum(len(c) / SR + a + b for c, (_, _, (a, b)) in zip(clips, lines))
    print(f'speed={speed:.3f} total={total:.2f}s')
    if total <= MAX_TOTAL: break
    speed = min(speed * total / MAX_TOTAL * 1.01, 1.45)

track = np.zeros(int(total * SR) + SR, dtype=np.float32)
scenes = []; t = 0.0
for clip, (kind, d, (a, b)) in zip(clips, lines):
    dur = a + len(clip) / SR + b
    s = int((t + a) * SR); track[s:s + len(clip)] += clip
    scenes.append(dict(kind=kind, start=round(t, 3), dur=round(dur, 3), voice_start=round(t + a, 3),
                       voice_end=round(t + a + len(clip) / SR, 3), sub=d['sub']))
    t += dur
total = round(t, 3)
track = track[:int(total * SR)]
track = track / (np.max(np.abs(track)) or 1) * 0.89
with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((track * 32767).astype(np.int16).tobytes())
json.dump(dict(total=total, speed=round(speed, 3), voice=name, scenes=scenes),
          open(os.path.join(HERE, 'timeline.json'), 'w'), ensure_ascii=False, indent=1)

def ts(x):
    return f'{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round((x % 1) * 1000)) % 1000:03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, s in enumerate(scenes, 1):
        f.write(f"{i}\n{ts(s['voice_start'])} --> {ts(min(s['voice_end'] + 0.25, total))}\n{s['sub']}\n\n")
for s in scenes: print(f"{s['start']:6.2f} {s['dur']:5.2f}  {s['sub'][:24]}")
print('total', total)
