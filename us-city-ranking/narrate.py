# -*- coding: utf-8 -*-
"""data.json の原稿を VOICEVOX(ずんだもん ノーマル)で合成し、ナレーションの長さからタイムラインを決める。
出力: build/narration.wav, build/timeline.json, build/timeline.js, output/subtitles_ja.srt
環境変数: VOICEVOX_ORT / VOICEVOX_VVMS / VOICEVOX_DICT / VOICEVOX_STYLE(既定 3 = ずんだもん ノーマル)"""
import os, io, json, wave, glob, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
BEAT = 0.5          # 120 BPM。シーン長と写真の切り替えを拍に合わせる
SPEED = float(os.environ.get('NARRATION_SPEED', '1.3'))
LEAD, TAIL, GAP = 0.25, 0.25, 0.12   # シーン頭の間 / シーン末の間 / 文と文の間
STYLE = int(os.environ.get('VOICEVOX_STYLE', '3'))

def dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d: return d
    import pyopenjtalk
    return os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')

from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
    '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
synth = Synthesizer(ort, OpenJtalk(dict_dir()))
for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
    with VoiceModelFile.open(f) as m: synth.load_voice_model(m)
print('voice:', next(c.name + '/' + st.name for c in synth.metas() for st in c.styles if st.id == STYLE))

def say(text):
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = SPEED; q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05; q.post_phoneme_length = 0.05
    with wave.open(io.BytesIO(synth.synthesis(q, STYLE))) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(len(x) * SR / sr)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    idx = np.where(np.abs(x) > 0.004)[0]
    x = x[max(0, idx[0] - 600): idx[-1] + 1800]
    f = 300; x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x, q.kana

data = json.load(open(os.path.join(HERE, 'data.json'), encoding='utf-8'))
photos = json.load(open(os.path.join(HERE, 'photos', 'photos.json'), encoding='utf-8'))
layout = json.load(open(os.path.join(HERE, 'photo_layout.json'), encoding='utf-8'))
t = 0.0; scenes = []; clips = []
for sc in data['scenes']:
    cur = t + LEAD; cues = []
    for ln in sc['lines']:
        x, kana = say(ln['say'])
        print(f'{cur:6.2f}s {len(x)/SR:4.2f}s  {kana}')
        clips.append((cur, x)); cues.append({'t0': round(cur, 3), 't1': round(cur + len(x) / SR, 3), 'text': ln['show']})
        cur += len(x) / SR + GAP
    dur = math.ceil((cur - GAP + TAIL - t) / BEAT - 1e-6) * BEAT
    if sc['type'] == 'outro': dur += 2 * BEAT   # 最後は少し余韻を残す
    s = {k: v for k, v in sc.items() if k != 'lines'}
    s.update(start=round(t, 3), dur=dur, cues=cues)
    if sc['type'] == 'city':
        names = sorted(n for n in photos if n.startswith(sc['key'] + '_'))
        order = layout.get('_order', {}).get(sc['key'])          # ナレーションの内容に合わせた表示順
        if order: names = [f"{sc['key']}_{i}.jpg" for i in order]
        ph = [dict(src=f'photos/{n}', w=photos[n]['w'], h=photos[n]['h'], **layout.get(n, {})) for n in names]
        # 写真の切り替え時刻を拍に合わせる
        cuts = [round(dur * i / len(ph) / BEAT) * BEAT for i in range(len(ph))]
        for p, c in zip(ph, cuts): p['at'] = c
        s['photos'] = ph
    scenes.append(s); t += dur
total = t
track = np.zeros(int(total * SR) + SR, dtype=np.float32)
for at, x in clips:
    i = int(at * SR); track[i:i + len(x)] += x
track = track[:int(total * SR)]
track = track / np.max(np.abs(track)) * 0.9
os.makedirs(os.path.join(HERE, 'build'), exist_ok=True); os.makedirs(os.path.join(HERE, 'output'), exist_ok=True)
with wave.open(os.path.join(HERE, 'build', 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((track * 32767).astype(np.int16).tobytes())
tl = {'duration': total, 'beat': BEAT, 'title': data['title'], 'source': data['source'], 'scenes': scenes}
json.dump(tl, open(os.path.join(HERE, 'build', 'timeline.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
open(os.path.join(HERE, 'build', 'timeline.js'), 'w', encoding='utf-8').write('window.TIMELINE = ' + json.dumps(tl, ensure_ascii=False) + ';\n')

def ts(v):
    ms = int(round(v * 1000)); return f'{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}'
with open(os.path.join(HERE, 'output', 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    n = 0
    for s in scenes:
        for c in s['cues']:
            n += 1; f.write(f"{n}\n{ts(c['t0'])} --> {ts(c['t1'] + 0.1)}\n{c['text']}\n\n")
print(f'total {total:.1f}s, {len(scenes)} scenes')
for s in scenes: print(f"  {s['start']:6.2f} +{s['dur']:.1f}  {s.get('jp', s['type'])}")
