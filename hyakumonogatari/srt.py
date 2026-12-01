# -*- coding: utf-8 -*-
"""タイムラインから字幕ファイル(SRT)を書き出す。使い方: python3 srt.py [full|98|99|100 ...]"""
import os, sys, json
from script import paths

HERE = os.path.dirname(os.path.abspath(__file__))

def ts(t):
    return ("%02d:%02d:%06.3f" % (int(t // 3600), int(t % 3600 // 60), t % 60)).replace(".", ",")

for ep in (sys.argv[1:] or ["full"]):
    bdir, out = paths(ep, HERE)
    L = json.load(open(os.path.join(bdir, "timeline.json")))["lines"]
    cues = []
    for i, l in enumerate(L):
        if l["who"] == "X": continue          # 字幕を出さない声
        b = l["t"] + l["dur"] + 0.45
        if i + 1 < len(L): b = min(b, L[i + 1]["t"] - 0.14)
        cues.append("%d\n%s --> %s\n%s\n" % (len(cues) + 1, ts(l["t"]), ts(b), l["text"]))
    dst = os.path.join(os.path.dirname(out), "subtitles_ja.srt") if ep == "full" else out.replace(".mp4", ".srt")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w").write("\n".join(cues))
    print("wrote", dst, len(cues), "cues")
