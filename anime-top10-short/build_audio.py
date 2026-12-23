"""Build timeline.json and the final audio mix (narration + original BGM + SFX)."""
import json, wave, numpy as np

SR = 48000; FPS = 30
rng = np.random.default_rng(7)
scenes = json.load(open("scenes.json"))
timing = json.load(open("build/voice/timing.json"))

def read_wav(p):
    w = wave.open(p); assert w.getframerate() == SR and w.getnchannels() == 1
    return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768

# ---------- timeline ----------
t = 0.0; tl = []
for s in scenes:
    lead = {"intro": 0.35, "outro": 0.45}.get(s["kind"], 0.55)
    tail = {"intro": 0.45, "outro": 2.6}.get(s["kind"], 0.5)
    vd = timing[s["id"]]["dur"]
    dur = round((lead + vd + tail) * FPS) / FPS
    b = timing[s["id"]]["bounds"]
    tl.append({"id": s["id"], "start": round(t, 4), "dur": dur, "voiceStart": lead, "voiceDur": vd,
               "chunks": [[round(lead + b[i], 3), round(lead + b[i + 1], 3)] for i in range(len(b) - 1)]})
    t += dur
TOTAL = round(t, 4); N = int(TOTAL * SR) + SR // 2
print("total", TOTAL)

# ---------- narration ----------
voice = np.zeros(N)
for s, e in zip(scenes, tl):
    v = read_wav(f"build/voice/{s['id']}.wav")
    i = int((e["start"] + e["voiceStart"]) * SR); voice[i:i + len(v)] += v
voice *= 0.9 / np.abs(voice).max()

def envelope(x, win):
    k = int(win * SR); c = np.cumsum(np.concatenate([[0], x * x]))
    return np.sqrt(np.maximum(c[k:] - c[:-k], 0) / k)
nf = int(round(TOTAL * FPS))
env = envelope(voice, 0.05)
venv = [round(float(min(1.0, env[min(len(env) - 1, int(f / FPS * SR))] * 4.5)), 3) for f in range(nf)]

# ---------- synth helpers ----------
def fft_filter(x, lo=None, hi=None, order=2):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); g = np.ones_like(f)
    if hi: g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if lo: g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
    return np.fft.irfft(X * g, len(x))
def add(buf, start, sig, gain=1.0):
    i = int(start * SR)
    if i >= len(buf) or i < 0: return
    n = min(len(sig), len(buf) - i); buf[i:i + n] += sig[:n] * gain
def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
def pluck(f, dur=0.9):
    tt = np.arange(int(dur * SR)) / SR; y = np.zeros_like(tt)
    for k in range(1, 7):
        y += np.sin(2 * np.pi * k * f * tt) / k * np.exp(-tt * (3.0 + 2.2 * k))
    return y * np.minimum(tt / 0.004, 1)
def pad(f, dur, det):
    tt = np.arange(int(dur * SR)) / SR
    y = np.sin(2 * np.pi * f * (1 + det) * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * (1 - det) * tt) + 0.12 * np.sin(2 * np.pi * 3 * f * tt)
    a = np.minimum(tt / 0.5, 1) * np.minimum((dur - tt) / 0.7, 1)
    return y * np.clip(a, 0, 1)
def bass(f, dur):
    tt = np.arange(int(dur * SR)) / SR
    y = np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt) + 0.1 * np.sin(2 * np.pi * 3 * f * tt)
    return y * np.minimum(tt / 0.008, 1) * np.exp(-tt * 3.5) * np.minimum((dur - tt) / 0.03, 1)
def kick():
    tt = np.arange(int(0.35 * SR)) / SR; f = 46 + 95 * np.exp(-tt * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
noise_bank = rng.standard_normal(SR * 2)
clap_n = fft_filter(noise_bank, lo=900, hi=4500); hat_n = fft_filter(noise_bank, lo=7000)
def clap():
    tt = np.arange(int(0.22 * SR)) / SR
    return clap_n[:len(tt)] * (np.exp(-tt * 24) + 0.5 * np.exp(-np.abs(tt - 0.012) * 300))
def hat(open_=False):
    tt = np.arange(int((0.18 if open_ else 0.06) * SR)) / SR
    o = int(rng.integers(0, SR)); return hat_n[o:o + len(tt)] * np.exp(-tt * (22 if open_ else 70))
def bell(f, dur=1.6):
    tt = np.arange(int(dur * SR)) / SR
    return (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3.2) + 0.45 * np.sin(2 * np.pi * 2.76 * f * tt) * np.exp(-tt * 6)
            + 0.2 * np.sin(2 * np.pi * 5.4 * f * tt) * np.exp(-tt * 10)) * np.minimum(tt / 0.002, 1)

# ---------- original BGM ----------
BPM = 100; BEAT = 60 / BPM; BAR = 4 * BEAT; S16 = BEAT / 4
# chord tones (MIDI) per bar, 8-bar loop
PROG = [[53, 57, 60, 64], [55, 59, 62, 67], [52, 55, 59, 62], [57, 60, 64, 67],
        [53, 57, 60, 64], [55, 59, 62, 67], [57, 60, 64, 69], [52, 55, 60, 64]]
ROOT = [41, 43, 40, 45, 41, 43, 45, 40]
ARP = [0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 3, 1, 2, 3, 1, 2]
r1 = next(e for e in tl if e["id"] == "r1"); r10 = next(e for e in tl if e["id"] == "r10")
outro = next(e for e in tl if e["id"] == "outro")
padL = np.zeros(N); padR = np.zeros(N); arpL = np.zeros(N); arpR = np.zeros(N)
bs = np.zeros(N); dr = np.zeros(N); hh = np.zeros(N)
nbars = int(np.ceil(TOTAL / BAR)) + 1
for b in range(nbars):
    t0 = b * BAR; ch = PROG[b % 8]
    intro = t0 + BAR <= r10["start"] + 0.01 or t0 < r10["start"] - BAR / 2
    climax = t0 >= r1["start"] - 0.01 and t0 < outro["start"]
    brk = (r1["start"] - BAR * 1.05) <= t0 < r1["start"] - 0.01      # bar before #1: drop the drums
    ending = t0 >= outro["start"]
    for n in ch:
        add(padL, t0, pad(midi(n), BAR + 0.6, 0.0020), 0.20); add(padR, t0, pad(midi(n), BAR + 0.6, -0.0023), 0.20)
    for i, k in enumerate(ARP):
        if ending and i % 2: continue
        n = ch[k] + (24 if climax else 12)
        g = (0.20 if i % 4 == 0 else 0.13) * (1.25 if climax else 1.0) * (0.7 if intro else 1.0)
        p = pluck(midi(n))
        add(arpL if i % 2 == 0 else arpR, t0 + i * S16, p, g)
        add(arpR if i % 2 == 0 else arpL, t0 + i * S16 + 3 * S16, p, g * 0.32)   # ping-pong echo
        if climax and i % 4 == 2: add(arpL, t0 + i * S16, pluck(midi(ch[k] + 12)), 0.09)
    if intro or ending:
        add(bs, t0, bass(midi(ROOT[b % 8]), BAR * 0.9) * 0.8, 0.5); continue
    for i in [0, 3, 6, 8, 11, 14]:
        add(bs, t0 + i * S16, bass(midi(ROOT[b % 8] + (12 if i in (6, 14) else 0)), S16 * 2.6), 0.55)
    if brk: continue
    for i in ([0, 6, 8, 10] if climax else [0, 8, 10]): add(dr, t0 + i * S16, kick(), 0.95)
    for i in [4, 12]: add(dr, t0 + i * S16, clap(), 0.42)
    for i in range(0, 16, 1 if climax else 2):
        add(hh, t0 + i * S16, hat(open_=(i == 14)), 0.16 if i % 4 == 2 else 0.09)
padL = fft_filter(padL, lo=120, hi=1800); padR = fft_filter(padR, lo=120, hi=1800)
arpL = fft_filter(arpL, lo=200, hi=6500); arpR = fft_filter(arpR, lo=200, hi=6500)
bs = fft_filter(bs, hi=420)
bgmL = padL + arpL + bs + dr + hh * 0.9; bgmR = padR + arpR + bs + dr + hh * 1.1

# ---------- SFX (scene changes, catch reveals, riser into #1) ----------
sfxL = np.zeros(N); sfxR = np.zeros(N)
def whoosh(dur=0.42):
    tt = np.arange(int(dur * SR)) / SR; o = int(rng.integers(0, SR))
    return fft_filter(noise_bank[o:o + len(tt)], lo=500, hi=5000) * (tt / dur) ** 2.2
def thump():
    tt = np.arange(int(0.5 * SR)) / SR
    return np.sin(2 * np.pi * (40 + 70 * np.exp(-tt * 20)) * tt) * np.exp(-tt * 7)
for e, s in zip(tl, scenes):
    st = e["start"]
    if s["kind"] == "rank":
        w = whoosh(); add(sfxL, st - 0.40, w, 0.30); add(sfxR, st - 0.40, w[::-1] * 0 + w, 0.26)
        th = thump(); add(sfxL, st + 0.02, th, 0.7); add(sfxR, st + 0.02, th, 0.7)
        e["catchAt"] = e["chunks"][1][0] + 0.05
        bl = bell(midi(88 if s["rank"] > 1 else 93)); add(sfxL, st + e["catchAt"], bl, 0.17); add(sfxR, st + e["catchAt"] + 0.012, bl, 0.17)
    elif s["kind"] == "outro":
        bl = bell(midi(81), 2.2); add(sfxL, st, bl, 0.2); add(sfxR, st + 0.01, bl, 0.2)
tt = np.arange(int(2.2 * SR)) / SR                                    # riser
ris = fft_filter(noise_bank[:len(tt)] if len(tt) <= len(noise_bank) else np.resize(noise_bank, len(tt)), lo=1500, hi=9000) * (tt / 2.2) ** 3
add(sfxL, r1["start"] - 2.2, ris, 0.22); add(sfxR, r1["start"] - 2.2, ris, 0.22)
big = thump(); add(sfxL, r1["start"] + 0.02, big, 0.6); add(sfxR, r1["start"] + 0.02, big, 0.6)

# ---------- mix ----------
tt = np.arange(N) / SR
fade = np.clip(tt / 0.4, 0, 1) * np.clip((TOTAL - tt) / 1.8, 0, 1)
duck_env = envelope(np.concatenate([voice, np.zeros(int(0.25 * SR))]), 0.25)[:N]
duck = 1 - 0.5 * np.clip(duck_env * 6, 0, 1)
peak = max(np.abs(bgmL).max(), np.abs(bgmR).max())
G = 0.36 / peak * 2.2
L = voice * 0.95 + bgmL * G * duck * fade + sfxL * fade
R = voice * 0.95 + bgmR * G * duck * fade + sfxR * fade
st = np.stack([L, R], 1)[:int(TOTAL * SR)]
st = np.tanh(st * 1.15) / np.tanh(1.15)
st *= 0.89 / np.abs(st).max()
w = wave.open("build/audio.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((st * 32767).astype(np.int16).tobytes()); w.close()
json.dump({"fps": FPS, "total": TOTAL, "frames": nf, "scenes": tl, "venv": venv}, open("build/timeline.json", "w"))
for e in tl: print(e["id"], e["start"], e["dur"], e.get("catchAt"))
