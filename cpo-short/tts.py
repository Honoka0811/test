"""VOICEVOX エンジン(localhost:50021)でずんだもんのナレーションを生成する。"""
import json, os, sys, urllib.parse, urllib.request, wave

sys.path.insert(0, os.path.dirname(__file__))
from script import LINES

OUT = sys.argv[1] if len(sys.argv) > 1 else "build"
SPEAKER = 3  # ずんだもん ノーマル
os.makedirs(OUT, exist_ok=True)
meta = []
for i, (scene, sub, yomi) in enumerate(LINES):
    q = urllib.parse.urlencode({"text": yomi, "speaker": SPEAKER})
    aq = json.load(urllib.request.urlopen(urllib.request.Request(
        f"http://localhost:50021/audio_query?{q}", method="POST")))
    aq["speedScale"] = 1.15
    aq["intonationScale"] = 1.2
    aq["prePhonemeLength"] = 0.05
    aq["postPhonemeLength"] = 0.1
    req = urllib.request.Request(
        f"http://localhost:50021/synthesis?speaker={SPEAKER}",
        data=json.dumps(aq).encode(), headers={"Content-Type": "application/json"}, method="POST")
    path = os.path.join(OUT, f"line{i:02d}.wav")
    with open(path, "wb") as f:
        f.write(urllib.request.urlopen(req).read())
    with wave.open(path) as w:
        dur = w.getnframes() / w.getframerate()
    meta.append({"scene": scene, "sub": sub, "wav": path, "dur": dur})
    print(f"{i:02d} {dur:5.2f}s {scene}")
json.dump(meta, open(os.path.join(OUT, "lines.json"), "w"), ensure_ascii=False, indent=1)
print("total", sum(m["dur"] for m in meta))
