"""VOICEVOX（四国めたん）でナレーションを合成し、タイムラインを作る。

入力:  src/scenes.json
出力:  build/narration.wav, build/timeline.json
前提:  VOICEVOX ENGINE が http://127.0.0.1:50021 で起動していること
"""
import io
import json
import pathlib
import urllib.parse
import urllib.request
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENGINE = "http://127.0.0.1:50021"
SR = 48000

LEAD_IN = 0.35      # 冒頭の無音
LINE_GAP = 0.10     # 文と文の間
SCENE_GAP = 0.27    # シーンの切り替わり
TAIL = 1.05          # 最後の余韻

# プロキシを通さずローカルのエンジンに直接つなぐ
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, params, body=None):
    url = f"{ENGINE}{path}?{urllib.parse.urlencode(params)}"
    data = json.dumps(body).encode() if body is not None else b""
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=120) as r:
        return r.read()


def synth(text, speaker):
    q = json.loads(post("/audio_query", {"text": text, "speaker": speaker}))
    q["speedScale"] = 1.25
    q["intonationScale"] = 1.2
    q["prePhonemeLength"] = 0.03
    q["postPhonemeLength"] = 0.03
    q["outputSamplingRate"] = SR
    q["outputStereo"] = False
    wav = post("/synthesis", {"speaker": speaker}, q)
    with wave.open(io.BytesIO(wav)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return pcm.astype(np.float32) / 32768.0, q["kana"]


def main():
    data = json.loads((ROOT / "src/scenes.json").read_text())
    speaker = data["meta"]["speaker"]
    chunks, t = [np.zeros(int(LEAD_IN * SR), np.float32)], LEAD_IN
    timeline = []
    for si, scene in enumerate(data["scenes"]):
        s_start = 0.0 if si == 0 else t - SCENE_GAP / 2
        lines = []
        for li, line in enumerate(scene["lines"]):
            pcm, kana = synth(line.get("s", line["t"]), speaker)
            dur = len(pcm) / SR
            print(f"[{scene['id']}:{li}] {dur:5.2f}s  {kana}")
            lines.append({"start": round(t, 3), "end": round(t + dur, 3)})
            chunks.append(pcm)
            t += dur
            last_line = li == len(scene["lines"]) - 1
            gap = SCENE_GAP if last_line else line.get("gap", LINE_GAP)
            if last_line and si == len(data["scenes"]) - 1:
                gap = TAIL
            chunks.append(np.zeros(int(gap * SR), np.float32))
            t += gap
        s_end = t if si == len(data["scenes"]) - 1 else t - SCENE_GAP / 2
        timeline.append({"id": scene["id"], "start": round(s_start, 3),
                         "end": round(s_end, 3), "lines": lines})

    audio = np.concatenate(chunks)
    peak = float(np.abs(audio).max())
    audio = audio / peak * 0.89  # ピークを約-1dBにそろえる
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    with wave.open(str(out / "narration.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    total = len(audio) / SR
    (out / "timeline.json").write_text(json.dumps(
        {"duration": round(total, 3), "scenes": timeline}, ensure_ascii=False, indent=1))
    print(f"total {total:.2f}s")


if __name__ == "__main__":
    main()
