# -*- coding: utf-8 -*-
"""台本(script.py)を VOICEVOX で合成し、build/voice/*.wav と build/timeline.json を作る。
環境変数: VOICEVOX_ORT(libvoicevox_onnxruntime.so) / VOICEVOX_VVMS(*.vvm のディレクトリ)
"""
import os, io, glob, json, wave
import numpy as np
from script import E

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "voice")
os.makedirs(OUT, exist_ok=True)

# 話者 → (スタイルID, 話速, 音高, 抑揚, 音量)
VOICES = {
    "N": dict(style=84, speed=0.86, pitch=-0.03, into=0.95),   # 青山龍星 しっとり
    "W": dict(style=86, speed=0.80, pitch=-0.02, into=0.90),   # 青山龍星 囁き
    "C": dict(style=45, speed=0.70, pitch=0.04, into=0.75),    # 櫻歌ミコ ロリ
    "M": dict(style=11, speed=0.82, pitch=-0.04, into=0.35),   # 玄野武宏 ノーマル(棒読み)
    "X": dict(style=86, speed=0.90, pitch=0.0, into=0.8),      # 青山龍星 囁き(無声化して使う)
}


def engine():
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
    import pyopenjtalk
    ort = Onnxruntime.load_once(filename=os.environ.get(
        "VOICEVOX_ORT", "/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so"))
    dic = os.path.join(os.path.dirname(pyopenjtalk.__file__), "open_jtalk_dic_utf_8-1.11")
    synth = Synthesizer(ort, OpenJtalk(dic))
    need = {v["style"] for v in VOICES.values()}
    for f in sorted(glob.glob(os.path.join(os.environ.get("VOICEVOX_VVMS", "/home/user/vv/vvms"), "*.vvm"))):
        with VoiceModelFile.open(f) as m:
            if any(s.id in need for c in m.metas for s in c.styles):
                synth.load_voice_model(m)
    return synth


def main():
    synth = engine()
    t = 0.0
    tl = dict(scenes=[], marks={}, lines=[])
    n = 0
    for ev in E:
        k = ev[0]
        if k == "scene":
            tl["scenes"].append(dict(t=round(t, 3), name=ev[1]))
        elif k == "wait":
            t += ev[1]
        elif k == "mark":
            tl["marks"][ev[1]] = round(t, 3)
        elif k == "say":
            _, who, text, read, after = ev
            v = VOICES[who]
            if read and read.startswith("@"):
                q = synth.create_audio_query_from_kana(read[1:], v["style"])
            else:
                q = synth.create_audio_query(read or text, v["style"])
            q.speed_scale = v["speed"]; q.pitch_scale = v["pitch"]; q.intonation_scale = v["into"]
            q.pre_phoneme_length = 0.05; q.post_phoneme_length = 0.05
            wav = synth.synthesis(q, v["style"])
            with wave.open(io.BytesIO(wav)) as w:
                sr = w.getframerate(); nf = w.getnframes()
            path = os.path.join(OUT, f"{n:03d}_{who}.wav")
            open(path, "wb").write(wav)
            dur = nf / sr
            tl["lines"].append(dict(i=n, who=who, text=text, t=round(t, 3), dur=round(dur, 3),
                                    wav=os.path.relpath(path, HERE), kana=q.kana))
            print(f"{t:7.2f} {dur:5.2f} {who} {text}\n              {q.kana}")
            t += dur + after
            n += 1
    tl["total"] = round(t, 3)
    json.dump(tl, open(os.path.join(HERE, "build", "timeline.json"), "w"), ensure_ascii=False, indent=1)
    print("total", t)


if __name__ == "__main__":
    main()
