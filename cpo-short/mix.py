"""ナレーションをタイムラインに配置し、BGM を声に合わせて下げて（ダッキング）ミックスする。
usage: python3 mix.py BUILD_DIR
"""
import json, os, subprocess, sys, wave
import numpy as np

B = sys.argv[1]
SR = 48000
tl = json.load(open(os.path.join(B, "timeline.json")))
meta = json.load(open(os.path.join(B, "lines.json")))
total = tl["total"]
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "bgm.py"),
                os.path.join(B, "bgm.wav"), str(total)], check=True)


def read(path):
    with wave.open(path) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
    x = x.reshape(-1, ch).mean(1) if ch > 1 else x
    if sr != SR:  # 線形補間でリサンプル
        t = np.arange(int(len(x) * SR / sr)) / SR
        x = np.interp(t, np.arange(len(x)) / sr, x)
    return x


n = int(total * SR)
voice = np.zeros(n)
for m, st in zip(meta, tl["starts"]):
    v = read(m["wav"])
    i = int(st * SR)
    voice[i:i + len(v)] += v[: n - i]
with wave.open(os.path.join(B, "bgm.wav")) as w:
    bgm = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, 2) / 32768
bgm = np.pad(bgm, ((0, max(0, n - len(bgm))), (0, 0)))[:n]

# ダッキング：声がある区間で BGM を下げる
act = np.abs(voice) > 0.01
win = int(SR * 0.25)
act = np.convolve(act.astype(float), np.ones(win) / win, mode="same") > 0
env = np.where(act, 0.22, 0.45)
k = int(SR * 0.15)
env = np.convolve(env, np.ones(k) / k, mode="same")
mix = bgm * env[:, None] + voice[:, None] * 1.0
mix /= max(1.0, np.abs(mix).max() / 0.95)
with wave.open(os.path.join(B, "mix.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("mixed", total)
