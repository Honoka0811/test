# -*- coding: utf-8 -*-
"""台本(script.py)を VOICEVOX で合成し、build/<回>/voice/*.wav と build/<回>/timeline.json を作る。
使い方: python3 tts.py [full|98|99|100 ...]   (省略時は full)
環境変数: VOICEVOX_ORT(libvoicevox_onnxruntime.so) / VOICEVOX_VVMS(*.vvm のディレクトリ)
"""
import os, sys, io, glob, json, wave
from script import build, paths

HERE = os.path.dirname(os.path.abspath(__file__))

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


def synth_one(synth, who, read):
    v = VOICES[who]
    if read.startswith("@"):
        q = synth.create_audio_query_from_kana(read[1:], v["style"])
    else:
        q = synth.create_audio_query(read, v["style"])
    q.speed_scale = v["speed"]; q.pitch_scale = v["pitch"]; q.intonation_scale = v["into"]
    q.pre_phoneme_length = 0.05; q.post_phoneme_length = 0.05
    wav = synth.synthesis(q, v["style"])
    with wave.open(io.BytesIO(wav)) as w:
        dur = w.getnframes() / w.getframerate()
    return wav, dur, q.kana


def run(synth, ep):
    E, meta = build(ep)
    bdir, _ = paths(ep, HERE)
    out = os.path.join(bdir, "voice"); os.makedirs(out, exist_ok=True)
    t = 0.0
    tl = dict(meta=meta, scenes=[], marks={}, lines=[], assets={})
    n = 0
    for ev in E:
        k = ev[0]
        if k == "scene":
            tl["scenes"].append(dict(t=round(t, 3), name=ev[1]))
        elif k == "wait":
            t += ev[1]
        elif k == "mark":
            tl["marks"][ev[1]] = round(t, 3)
        elif k == "asset":
            _, name, who, read = ev
            wav, dur, kana = synth_one(synth, who, read)
            path = os.path.join(out, f"asset_{name}.wav"); open(path, "wb").write(wav)
            tl["assets"][name] = os.path.relpath(path, HERE)
        elif k == "say":
            _, who, text, read, after, tag = ev
            wav, dur, kana = synth_one(synth, who, read or text)
            path = os.path.join(out, f"{n:03d}_{who}.wav"); open(path, "wb").write(wav)
            tl["lines"].append(dict(i=n, who=who, tag=tag, text=text, t=round(t, 3), dur=round(dur, 3),
                                    wav=os.path.relpath(path, HERE), kana=kana))
            print(f"{t:7.2f} {dur:5.2f} {who} {text}\n              {kana}")
            t += dur + after
            n += 1
    tl["total"] = round(t, 3)
    json.dump(tl, open(os.path.join(bdir, "timeline.json"), "w"), ensure_ascii=False, indent=1)
    print(f"[{ep}] total {t:.1f}s")


if __name__ == "__main__":
    synth = engine()
    for ep in (sys.argv[1:] or ["full"]):
        run(synth, ep)
