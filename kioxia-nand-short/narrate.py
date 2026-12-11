# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を合成し、BGM をダッキングしながらミックスする。
出力: output/narration.wav, output/mix.wav, output/cues.js(render.html の字幕用), output/subtitles_ja.srt
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  *.vvm を置いたディレクトリ(四国めたんは 0.vvm)
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ(省略時は pyopenjtalk 同梱のもの)
  VOICEVOX_STYLE スタイルID(既定 2 = 四国めたん ノーマル。0 = あまあま、6 = ツンツン)
"""
import os, io, wave, glob, json
import numpy as np
from lines import LINES
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
TOTAL = 62.0
LEAD = 0.4
SCENES = [(0, 5), (5, 11), (16, 9.4), (25.4, 10.8), (36.2, 9.1), (45.3, 8.1), (53.4, 8.6)]  # render.html の SC と一致
SPEED = 1.15

def dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d: return d
    import pyopenjtalk
    pyopenjtalk.g2p('あ')  # 初回は辞書をダウンロードさせる
    return os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')

from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
    '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
synth = Synthesizer(ort, OpenJtalk(dict_dir()))
for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
    with VoiceModelFile.open(f) as m:
        synth.load_voice_model(m)
STYLE = int(os.environ.get('VOICEVOX_STYLE', '2'))
print('speaker:', next(c.name + '/' + s.name for c in synth.metas() for s in c.styles if s.id == STYLE))

def tts(text, speed):
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = speed; q.pitch_scale = 0.02; q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05; q.post_phoneme_length = 0.1
    with wave.open(io.BytesIO(synth.synthesis(q, STYLE))) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x).astype(np.float32)
    idx = np.where(np.abs(x) > 0.004)[0]
    return x[max(0, idx[0] - 1200): idx[-1] + 2400] if len(idx) else x

track = np.zeros(int(TOTAL * SR), np.float32)
cues = []
for (start, dur), line in zip(SCENES, LINES):
    limit = dur - LEAD - 0.4
    speed = SPEED
    for _ in range(6):
        x = tts(line['READ'], speed); sec = len(x) / SR
        if sec <= limit: break
        speed = min(speed * sec / limit * 1.02, 1.35)
    print(f'{start:5.1f}s  {sec:4.1f}s / {limit:4.1f}s  speed={speed:.2f}  {line["SUB"][:20]}…')
    f = min(600, len(x) // 4); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    s = int((start + LEAD) * SR); e = min(s + len(x), len(track)); track[s:e] += x[:e - s]
    cues.append(dict(start=round(start + LEAD, 3), end=round(start + LEAD + len(x) / SR, 3), text=line['SUB']))

track = track / (np.max(np.abs(track)) or 1) * 0.85
def write(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', path)
write(os.path.join(OUT, 'narration.wav'), track)

with open(os.path.join(OUT, 'cues.js'), 'w', encoding='utf-8') as fp:
    fp.write('window.CUES = ' + json.dumps(cues, ensure_ascii=False, indent=1) + ';\n')
def ts(t):
    return f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(round((t % 1) * 1000)) % 1000:03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as fp:
    for i, c in enumerate(cues, 1):
        fp.write(f"{i}\n{ts(c['start'])} --> {ts(min(c['end'] + 0.3, TOTAL))}\n{c['text']}\n\n")
print('wrote cues.js / subtitles_ja.srt')

# ---- BGM ダッキング ----
music = bgm_mod.generate(TOTAL)[:len(track)]
music = np.pad(music, (0, len(track) - len(music)))
write(os.path.join(OUT, 'bgm.wav'), music)
hop = SR // 20
rms = np.sqrt(np.mean(track[:len(track) // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms): envl[i] = max(v, (envl[i - 1] if i else 0) * 0.9)
envl = np.pad(np.repeat(envl, hop), (0, len(track) - len(rms) * hop))
speech = np.clip(envl / 0.1, 0, 1)
gain = 0.38 - (0.38 - 0.15) * speech
gain = np.convolve(gain, np.ones(SR // 10) / (SR // 10), mode='same')
mix = track + music * gain
mix = mix / max(1.0, np.max(np.abs(mix)) / 0.95)
write(os.path.join(OUT, 'mix.wav'), mix)
