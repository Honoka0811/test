"""Synthesize narration with VOICEVOX (四国めたん ノーマル) and write a timeline.

Usage: python3 synth.py <voicevox_dir>
  <voicevox_dir> holds 0.vvm, open_jtalk_dic_utf_8-1.11/ and voicevox_onnxruntime-linux-x64-1.17.3/
"""
import io
import json
import sys
import wave
from pathlib import Path

import numpy as np
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile

VV = Path(sys.argv[1])
HERE = Path(__file__).parent
OUT = HERE / "build"
OUT.mkdir(exist_ok=True)

STYLE_ID = 2  # 四国めたん ノーマル
RATE = 24000
LEAD_IN = 0.6       # silence before first line
GAP = 0.25          # pause between lines in the same scene
SCENE_GAP = 0.55    # pause when the scene changes
TAIL = 1.8          # time after the last line

ort = Onnxruntime.load_once(
    filename=str(VV / "voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so"))
synth = Synthesizer(ort, OpenJtalk(str(VV / "open_jtalk_dic_utf_8-1.11")))
with VoiceModelFile.open(str(VV / "0.vvm")) as model:
    synth.load_voice_model(model)

lines = json.loads((HERE / "script.json").read_text())
pieces, timeline = [], []
t = LEAD_IN
pieces.append(np.zeros(int(LEAD_IN * RATE), dtype=np.int16))
prev_scene = None
for i, line in enumerate(lines):
    if prev_scene is not None:
        gap = SCENE_GAP if line["scene"] != prev_scene else GAP
        pieces.append(np.zeros(int(gap * RATE), dtype=np.int16))
        t += gap
    q = synth.create_audio_query(line["say"], STYLE_ID)
    q.speed_scale = 1.12
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.05
    wav = synth.synthesis(q, STYLE_ID)
    with wave.open(io.BytesIO(wav)) as w:
        assert w.getframerate() == RATE and w.getnchannels() == 1
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    dur = len(data) / RATE
    timeline.append({**line, "start": round(t, 3), "end": round(t + dur, 3)})
    pieces.append(data)
    t += dur
    prev_scene = line["scene"]
    print(f"{i:2d} {dur:5.2f}s {line['caption']}")

pieces.append(np.zeros(int(TAIL * RATE), dtype=np.int16))
t += TAIL
audio = np.concatenate(pieces)
with wave.open(str(OUT / "narration.wav"), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(audio.tobytes())

(OUT / "timeline.json").write_text(json.dumps(
    {"duration": round(t, 3), "lines": timeline}, ensure_ascii=False, indent=1))
print(f"total {t:.2f}s")
