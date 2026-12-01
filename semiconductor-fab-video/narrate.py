# -*- coding: utf-8 -*-
"""script.json の原稿を VOICEVOX(青山龍星)で 1 文ずつ合成し、
  - output/narration.wav … ナレーション全体
  - timeline.js / output/timeline.json … 各シーン・各文の開始/終了時刻(アニメーションはこれに同期する)
  - output/subtitles_ja.srt … 字幕
を書き出す。動画の尺はナレーションの長さから自動で決まる。

使い方: python3 narrate.py
環境変数:
  VV_HOME        setup_voicevox.sh の取得先(既定 /home/user/vv)
  VOICEVOX_STYLE スタイルID(既定 13 = 青山龍星 ノーマル)
  VOICEVOX_SPEED 話速(既定 1.08)
"""
import os, io, json, glob, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
VV = os.environ.get('VV_HOME', '/home/user/vv')
STYLE = int(os.environ.get('VOICEVOX_STYLE', '13'))
SPEED = float(os.environ.get('VOICEVOX_SPEED', '1.08'))

SR = 48000
LEAD = 0.9     # シーン開始 → 最初の文
GAP = 0.45     # 文と文の間
TAIL = 0.9     # 最後の文 → シーン終了
FPS = 30

from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ort = Onnxruntime.load_once(filename=glob.glob(os.path.join(VV, 'ort', '*', 'lib', 'libvoicevox_onnxruntime.so*'))[0])
synth = Synthesizer(ort, OpenJtalk(os.path.join(VV, 'dict', 'open_jtalk_dic_utf_8-1.11')))
for f in sorted(glob.glob(os.path.join(VV, 'vvms', '*.vvm'))):
    with VoiceModelFile.open(f) as m:
        synth.load_voice_model(m)
name = next((c.name + '/' + st.name) for c in synth.metas() for st in c.styles if st.id == STYLE)
print('engine: VOICEVOX', name, 'speed', SPEED)


def resample(x, sr):
    if sr == SR:
        return x
    n = int(len(x) * SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def speak(text):
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = SPEED
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.1
    wav = synth.synthesis(q, STYLE)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    x = resample(x, sr)
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[max(0, idx[0] - 1200): idx[-1] + 2400]
    f = min(600, len(x) // 4)
    x[:f] *= np.linspace(0, 1, f)
    x[-f:] *= np.linspace(1, 0, f)
    return x, q.kana


script = json.load(open(os.path.join(HERE, 'script.json'), encoding='utf-8'))
t = 0.0
scenes, clips, cues = [], [], []
for sc in script['scenes']:
    start = t
    t += sc.get('lead', LEAD)
    lines = []
    for i, ln in enumerate(sc['lines']):
        # かぎ括弧は読みの区切りを不自然にするので、読み上げ時は外す
        x, kana = speak(ln.get('read', ln['sub']).replace('「', '').replace('」', ''))
        d = len(x) / SR
        clips.append((t, x))
        lines.append({'s': round(t - start, 3), 'e': round(t - start + d, 3), 'sub': ln['sub']})
        cues.append((t, t + d, ln['sub']))
        print(f'{t:6.1f}s {d:4.1f}s {sc["id"]}[{i}] {kana}')
        t += d + (ln.get('gap', GAP) if i < len(sc['lines']) - 1 else 0)
    t += sc.get('tail', TAIL)
    t = round(t * FPS) / FPS  # シーン境界をフレームに合わせる
    scenes.append({'id': sc['id'], 'start': round(start, 4), 'dur': round(t - start, 4), 'lines': lines})

total = t
track = np.zeros(int(total * SR) + SR, dtype=np.float32)
for s, x in clips:
    i = int(s * SR)
    track[i:i + len(x)] += x
track = track[:int(total * SR)]
track = track / (np.max(np.abs(track)) or 1) * 0.85
with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((track * 32767).astype(np.int16).tobytes())

tl = {'fps': FPS, 'duration': round(total, 4), 'voice': 'VOICEVOX:' + name.split('/')[0], 'scenes': scenes}
json.dump(tl, open(os.path.join(OUT, 'timeline.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as f:
    f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMELINE = ' + json.dumps(tl, ensure_ascii=False) + ';\n')


def ts(v):
    ms = int(round(v * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, (a, b, s) in enumerate(cues, 1):
        f.write(f'{i}\n{ts(a)} --> {ts(b + 0.25)}\n{s}\n\n')
print(f'total {total:.1f}s  ({len(cues)} lines, {len(scenes)} scenes)')
