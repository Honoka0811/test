# -*- coding: utf-8 -*-
"""ナレーション + 自作の環境音・効果音(すべて numpy 合成)をミックスして build/<回>/mix.wav を作る。
使い方: python3 audio.py [full|98|99|100]
"""
import os, sys, json, wave
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from script import paths, candle_order
EP = sys.argv[1] if len(sys.argv) > 1 else "full"
BUILD, _ = paths(EP, HERE)
SR = 48000
TL = json.load(open(os.path.join(BUILD, "timeline.json")))
MK = TL["marks"]
TOTAL = TL["total"]
rng = np.random.default_rng(13)

N = int((TOTAL + 1.0) * SR)
mix = np.zeros((N, 2), np.float32)


# ───────── 基本部品 ─────────
def tt(d):
    return np.arange(int(d * SR)) / SR

def env(d, a=0.01, r=0.05):
    n = int(d * SR); e = np.ones(n, np.float32)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] *= np.linspace(0, 1, na) ** 2; e[-nr:] *= np.linspace(1, 0, nr) ** 2
    return e

def filt(x, lo=None, hi=None, order=2):
    if lo and hi: sos = signal.butter(order, [lo, hi], "bandpass", fs=SR, output="sos")
    elif lo: sos = signal.butter(order, lo, "highpass", fs=SR, output="sos")
    else: sos = signal.butter(order, hi, "lowpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x, axis=0).astype(np.float32)

def stereo(x, pan=0.0):
    """pan: -1(左)〜+1(右)"""
    if x.ndim == 2: return x
    a = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1).astype(np.float32) * 1.4142

def put(x, t, gain=1.0, pan=0.0):
    x = stereo(x, pan); i = int(t * SR)
    if i < 0: x = x[-i:]; i = 0
    n = min(len(x), N - i)
    if n > 0: mix[i:i + n] += x[:n] * gain

def reverb(x, decay=1.6, wet=0.3, lp=4500, pre=0.02, seed=1):
    """指数減衰ノイズのインパルス応答による簡易リバーブ(ステレオ)"""
    r = np.random.default_rng(seed)
    n = int(decay * 2.2 * SR)
    ir = r.standard_normal((n, 2)).astype(np.float32) * np.exp(-6.9 * np.arange(n) / (decay * SR))[:, None]
    ir = filt(ir, hi=lp); ir /= np.sqrt((ir ** 2).sum(0)).mean()
    x = stereo(x)
    w = np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1).astype(np.float32)
    out = np.zeros((len(w) + int(pre * SR), 2), np.float32)
    out[:len(x)] += x * (1 - wet * 0.5)
    out[int(pre * SR):] += w * wet
    return out

def lay(*xs):
    """長さの違う音を先頭揃えで重ねる"""
    xs = [stereo(x) for x in xs]
    out = np.zeros((max(len(x) for x in xs), 2), np.float32)
    for x in xs: out[:len(x)] += x
    return out

def norm(x, rms=0.1):
    v = x[np.abs(x) > 1e-4]
    return x * (rms / (np.sqrt((v ** 2).mean()) + 1e-9))

def load(i):
    return load_wav(TL["lines"][i]["wav"])

def load_wav(rel):
    with wave.open(os.path.join(HERE, rel)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        sr = w.getframerate()
    return signal.resample_poly(a, SR, sr).astype(np.float32)

def whisperize(x):
    """WORLD で無声化して本物の囁き声にする"""
    import pyworld as pw
    x64 = x.astype(np.float64)
    f0, sp, ap = pw.wav2world(x64, SR)
    y = pw.synthesize(np.zeros_like(f0), sp, np.ones_like(ap), SR)
    y = filt(y.astype(np.float32), lo=300)
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]

def pitch(x, semis):
    """再生速度ごと音高を変える(テープ変速)"""
    r = 2 ** (semis / 12)
    n = int(len(x) / r)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


# ───────── 効果音 ─────────
def bell(f0=523.0, d=9.0, seed=0):
    """お鈴: 不協和な倍音 + うなり"""
    t = tt(d); r = np.random.default_rng(seed); y = np.zeros((len(t), 2), np.float32)
    for k, (m, a, dec) in enumerate([(1, 1, 3.2), (2.76, .55, 2.2), (5.40, .28, 1.3), (8.93, .14, .7), (13.3, .06, .35)]):
        for ch in (0, 1):
            f = f0 * m * (1 + (ch * 2 - 1) * 0.0011 * (k + 1))
            y[:, ch] += a * np.sin(2 * np.pi * f * t + r.uniform(0, 6)) * np.exp(-t / dec)
    y *= (1 - np.exp(-t / 0.002))[:, None]
    return y * 0.3

def clap(d=0.5):
    """拍子木"""
    t = tt(d)
    y = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / dec) for f, a, dec in
            [(1180, 1, .035), (2310, .7, .022), (3650, .4, .012), (620, .5, .05)])
    y += rng.standard_normal(len(t)) * np.exp(-t / 0.003) * 0.6
    return y.astype(np.float32) * 0.5

def breath(d=0.75, seed=3):
    """ふっ、と吹き消す息(耳元・ドライ)"""
    r = np.random.default_rng(seed); t = tt(d)
    n = r.standard_normal(len(t)).astype(np.float32)
    e = np.minimum(t / 0.035, 1) * np.exp(-np.maximum(t - 0.16, 0) / 0.14)
    y = filt(n, 500, 3800) * e + filt(n, hi=260) * e * 1.6 + filt(n, lo=5000) * e * 0.25
    return y.astype(np.float32) * 0.5

def subhit(f=44.0, d=3.0):
    t = tt(d)
    return (np.sin(2 * np.pi * (f * t + 14 * (1 - np.exp(-t / 0.05)) * 0.05)) * np.exp(-t / (d / 4)) * np.minimum(t / 0.004, 1)).astype(np.float32)

def creak(d=0.7, seed=0):
    """床板のきしみ: スティックスリップのパルス列を共鳴させる"""
    r = np.random.default_rng(seed); n = int(d * SR)
    f = np.linspace(r.uniform(28, 40), r.uniform(60, 95), n) * (1 + 0.15 * np.sin(np.linspace(0, r.uniform(8, 20), n)))
    ph = np.cumsum(f) / SR
    pulses = (np.diff(np.floor(ph), prepend=0) > 0).astype(np.float32)
    y = sum(signal.sosfilt(signal.butter(2, [c * 0.94, c * 1.06], "bandpass", fs=SR, output="sos"), pulses) * a
            for c, a in [(r.uniform(700, 900), 1), (r.uniform(1500, 1900), .7), (r.uniform(2600, 3200), .35)])
    return (y * env(d, 0.05, 0.2)).astype(np.float32) * 2.0

def step(seed=0):
    """素足が板を踏む、やわらかい音"""
    r = np.random.default_rng(seed); t = tt(0.25)
    y = np.sin(2 * np.pi * r.uniform(70, 95) * t) * np.exp(-t / 0.04) + filt(r.standard_normal(len(t)).astype(np.float32), 300, 1500) * np.exp(-t / 0.012) * 0.35
    return y.astype(np.float32) * 0.5

def insects(d):
    """鈴虫: 4kHz 付近の震える音が「リーン、リーン」と鳴く"""
    t = tt(d); y = np.zeros((len(t), 2), np.float32)
    for k, (f, rate, per, ph, pan) in enumerate([(4150, 31, 1.9, 0.0, -0.6), (4420, 27, 2.6, 0.7, 0.5), (3900, 35, 3.3, 1.9, 0.1)]):
        g = (np.sin(2 * np.pi * (t / per) + ph) > -0.2).astype(np.float32)
        g = filt(g, hi=6)
        s = np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * rate * t)) ** 2 * g
        y += stereo(s.astype(np.float32), pan) * (0.5 if k else 1)
    return y * 0.02

def drone(d, seed=0):
    """低く唸り続ける持続音 + 空気のざわめき"""
    r = np.random.default_rng(seed); t = tt(d); y = np.zeros((len(t), 2), np.float32)
    for f, a in [(36.7, 1.0), (55.0, .8), (55.6, .6), (73.9, .35), (110.4, .12), (77.8, .18)]:
        for ch in (0, 1):
            lfo = 0.6 + 0.4 * np.sin(2 * np.pi * r.uniform(0.03, 0.09) * t + r.uniform(0, 6))
            y[:, ch] += a * lfo * np.sin(2 * np.pi * f * (1 + 0.001 * ch) * t + r.uniform(0, 6))
    air = filt(r.standard_normal((len(t), 2)).astype(np.float32), 90, 420)
    air *= (0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t))[:, None]
    return y * 0.33 + air * 0.35

def eerie(d, seed=0):
    """短二度でぶつかる高い持続音。緊張の場面にだけ薄く敷く"""
    r = np.random.default_rng(seed); t = tt(d); y = np.zeros((len(t), 2), np.float32)
    for f in (1108.7, 1174.7, 1661.2, 2217.5, 2349.3):
        for ch in (0, 1):
            lfo = (0.5 + 0.5 * np.sin(2 * np.pi * r.uniform(0.05, 0.16) * t + r.uniform(0, 6))) ** 2
            y[:, ch] += lfo * np.sin(2 * np.pi * f * (1 + r.uniform(-.002, .002)) * t + r.uniform(0, 6)) * (800 / f)
    return reverb(y * 0.05, 3.0, 0.7, 6000, seed=seed + 5)

def camhiss(d, seed=0):
    r = np.random.default_rng(seed); t = tt(d)
    h = filt(r.standard_normal((len(t), 2)).astype(np.float32), 1800, 9000) * 0.035
    hum = sum(np.sin(2 * np.pi * 50 * k * t) * a for k, a in [(1, 1), (2, .5), (3, .35), (5, .15)]) * 0.012
    return h + hum[:, None].astype(np.float32)

def heartbeat(d, bpm0=58, bpm1=104):
    y = np.zeros(int(d * SR), np.float32); t = 0.0
    while t < d - 1:
        bpm = bpm0 + (bpm1 - bpm0) * (t / d) ** 1.5
        g = 0.35 + 0.65 * (t / d)
        for off, a in ((0, 1.0), (0.24 * 60 / bpm * 1.3, 0.7)):
            h = subhit(52, 0.5) * a * g; i = int((t + off) * SR)
            y[i:i + len(h)] += h[:len(y) - i]
        t += 60 / bpm
    return filt(y, hi=140)

def ringback(d=1.0):
    """日本の呼出音(400Hz を 16Hz で断続)を受話器ごしに"""
    t = tt(d)
    y = np.sin(2 * np.pi * 400 * t) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 16 * t))) * env(d, 0.01, 0.01)
    return filt(y.astype(np.float32), 350, 3000) * 0.12

def swell(d=2.0, seed=0):
    """吸い込まれるような逆再生風のふくらみ"""
    r = np.random.default_rng(seed); t = tt(d)
    y = filt(r.standard_normal((len(t), 2)).astype(np.float32), 400, 5000) * (np.exp((t - d) / (d / 5)))[:, None]
    y += (np.sin(2 * np.pi * (180 + 240 * (t / d) ** 3) * t) * np.exp((t - d) / (d / 4)))[:, None] * 0.4
    return y.astype(np.float32) * 0.25


# ───────── 音声 ─────────
lines = TL["lines"]
has = lambda *names: all(n in MK for n in names)
found_wav = norm(pitch(load_wav(TL["assets"]["found"]), 1.2), 0.1) if "found" in TL.get("assets", {}) else None
for ln in lines:
    x = load(ln["i"]); who = ln["who"]; t = ln["t"]; tag = ln.get("tag")
    if who == "N":
        put(reverb(norm(x, 0.085), 1.3, 0.16, 3800, seed=2), t)
    elif who == "W":
        final = has("final_start") and t > MK["final_start"]
        y = norm(x, 0.075)
        put(reverb(y, 1.8, 0.22 if not final else 0.12, 3500, seed=4), t, 1.15)
    elif who == "M":
        y = filt(norm(x, 0.12), 380, 2600, 3)
        y = np.tanh(y * 4) * 0.22
        y += filt(rng.standard_normal(len(y)).astype(np.float32), 2000, 6000) * 0.012
        put(reverb(y, 0.5, 0.25, 2500, seed=6), t, 0.85)
    elif who == "X":
        put(reverb(norm(whisperize(x), 0.08), 0.8, 0.15, 5000, seed=11), t, 1.2)
    elif who == "C":
        x = norm(pitch(x, 1.2), 0.1)
        if tag == "far":      # 廊下の奥で数える声(遠い)
            put(reverb(filt(x, hi=2600), 2.6, 0.75, 2800, seed=8), t, 0.42, -0.35)
        elif tag == "near":   # 近づく
            put(reverb(filt(x, hi=4000), 2.2, 0.55, 3500, seed=8), t, 0.7, -0.2)
        elif tag == "shoji":  # 障子のすぐ向こう
            put(reverb(x, 1.4, 0.28, 5000, seed=8), t, 1.0, 0.25)
        elif tag == "found":  # みいつけた: 左耳のすぐそば
            w = norm(whisperize(x), 0.09)
            near = np.stack([x * 0.9 + w * 1.2, x * 0.12 + w * 0.15], 1)
            put(near, t, 1.0)
            put(reverb(x, 2.5, 0.9, 2500, seed=9), t + 0.05, 0.2)
        elif tag == "tally":  # 蝋燭が消えたあと、遠くで話数を数える声
            put(reverb(filt(x, hi=2800), 2.8, 0.75, 2800, seed=8), t, 0.5, -0.3)
        elif tag == "count":  # 九十八、九十九(暗闇の遠くから)
            put(reverb(filt(x, hi=3000), 2.8, 0.7, 3000, seed=8), t, 0.5, 0.5)
        elif tag == "hyaku":  # ひゃーく(近い)
            put(reverb(x, 1.8, 0.35, 4500, seed=8), t, 0.95, 0.35)
        elif tag == "ear":    # もういいかい(右耳のすぐ後ろ)
            w = norm(whisperize(x), 0.09)
            put(np.stack([x * 0.15 + w * 0.15, x * 0.95 + w * 1.1], 1), t, 1.3)


# ───────── 環境音のベッド ─────────
def bed(sig, t0, gains):
    """gains: [(時刻, 音量), ...] を線形補間した包絡で敷く"""
    n = len(sig); t = t0 + np.arange(n) / SR
    g = np.interp(t, [p[0] for p in gains], [p[1] for p in gains]).astype(np.float32)
    put(sig * g[:, None], t0)

sc = TL["scenes"]
def scene_times(prefix):
    out = []
    for i, s in enumerate(sc):
        if s["name"].startswith(prefix):
            out.append((s["t"], sc[i + 1]["t"] if i + 1 < len(sc) else TOTAL))
    return out

# 低い持続音: 蝋燭の間が続くあいだ鳴り、最後の一本が消えた瞬間に断ち切る。シリーズ版では次回の札でフェードアウト
t_on = MK["drone_on"]
t_out3 = MK.get("out3")
nxt = scene_times("next")
t_off = t_out3 if t_out3 is not None else nxt[0][0] + 3.0
cards = [(c["name"], (c["t"], sc[i + 1]["t"])) for i, c in enumerate(sc) if c["name"].startswith("card")]
g = [(t_on, 0), (t_on + 4, 1)]
for n, (a, b) in cards:
    g += [(a - 2.5, 0.75), (a, 0.12), (b - 0.5, 0.12), (b + 2.5, 1)]
if has("drone_dip", "found"):
    g += [(MK["drone_dip"], 1), (MK["drone_dip"] + 3.0, 0.0), (MK["found"] - 9.5, 0.0), (MK["found"] - 1.0, 0.8), (MK["found"], 0.25)]
if has("out1"): g += [(MK["out1"], 0.6), (MK["out1"] + 0.3, 0.3)]
if has("out"): g += [(MK["out"], 0.6), (MK["out"] + 0.3, 0.3)]
if has("drone_dip2", "ring"):
    g += [(MK["drone_dip2"], 1), (MK["drone_dip2"] + 1.5, 0.15), (MK["ring"] + 6.0, 0.15)]
if has("out2"): g += [(MK["out2"], 0.5), (MK["out2"] + 0.3, 0.25)]
if has("final_start", "heart_on"):
    g += [(MK["final_start"], 0.8), (MK["heart_on"], 1.25), (t_out3 - 0.3, 1.6), (t_out3, 1.7), (t_out3 + 0.06, 0)]
if nxt:
    g += [(nxt[0][0] - 3.0, 0.45), (nxt[0][0], 0.3), (t_off, 0)]
g.sort()
d = drone(t_off - t_on + 0.2, 1)
bed(d * 0.3, t_on, g)

# 緊張の高音: 廊下〜障子、監視カメラ、最終話
spans = []
if scene_times("corridor:0"): spans.append((scene_times("corridor:0")[0][0], scene_times("shoji:1")[0][1], 1.0, False))
if has("cam_on"): spans += [(MK["cam_on"], MK["cam_off"], 0.8, False), (MK["cam_on2"], MK["cam_off2"], 1.0, False)]
if has("found"): spans.append((MK["found"] - 6, MK["found"], 0.9, True))
if has("final_start"): spans.append((MK["final_start"] + 20, t_out3, 1.3, True))
for (a, b, lv, cut) in spans:
    e = eerie(b - a, int(a))
    k = np.arange(len(e)) / SR
    ee = np.minimum(k / 5.0, 1) * (np.clip((b - a + 0.05 - k) / 0.05, 0, 1) if cut else np.clip((b - a - k) / 2.0, 0, 1))
    put(e * ee[:, None].astype(np.float32), a, lv)

# タイトルと各話の札
put(reverb(bell(392, 10) + stereo(subhit(38, 10) * 0.35), 4.0, 0.5, 5000, seed=20), MK["bell"] + 0.8, 0.8)
for n, (a, b) in cards:
    f = {"card99": 494, "card100": 415}.get(n, 523)
    put(reverb(clap(), 1.6, 0.35, 6000, seed=21), a + 0.5, 0.75)
    if n == "card100":
        put(reverb(clap(), 1.6, 0.35, 6000, seed=22), a + 1.1, 0.5)
    put(reverb(bell(f, 8), 3.5, 0.5, 5000, seed=23), a + 1.6, 0.5)

# 第九十八話
if has("insects_on"):
    a, b = MK["insects_on"], MK["insects_off"]
    ins = insects(b - a); k = np.arange(len(ins)) / SR
    put(ins * (np.minimum(k / 2.5, 1) * (k < b - a - 0.02))[:, None].astype(np.float32), a)
    s0 = MK["steps"]
    for j in range(7):
        tj = s0 + 0.2 + j * 0.78 + rng.uniform(-.05, .05)
        put(reverb(step(j), 1.8, 0.5, 2500, seed=30 + j), tj, 0.25 + j * 0.09, -0.3)
        if j in (1, 4, 6):
            put(reverb(creak(rng.uniform(.5, .9), j), 1.8, 0.45, 3500, seed=40 + j), tj + 0.08, 0.05 + j * 0.012, -0.2)
    put(reverb(lay(subhit(60, 1.2) * 0.5, filt(rng.standard_normal(int(.25 * SR)).astype(np.float32), 200, 1200) * env(.25, .002, .2) * .3),
               1.0, 0.3, 2000, seed=50), MK["thud"] - 0.25, 0.9, 0.25)
    put(swell(2.2, 5), MK["found"] - 2.2, 0.8)
    put(stereo(subhit(41, 4.0)), MK["found"], 0.5)

# 蝋燭を吹き消す息(視聴者の耳元から。左→右→真後ろ)
n_ep = TL["meta"].get("n")
hall_pan = (candle_order()[n_ep - 1][1] - 4.5) / 4.5 * 0.8 if n_ep else 0.0     # 消える蝋燭の側の耳元で
for name, pan, seed in (("out1", -0.75, 3), ("out2", 0.75, 4), ("out3", 0.0, 5), ("out", hall_pan, 3 + (n_ep or 0))):
    if not has(name): continue
    put(breath(0.8, seed), MK[name] - 0.12, 1.15 if name != "out3" else 1.5, pan)
    put(stereo(subhit(36, 3.5)), MK[name] + 0.05, 0.3)

# 第九十九話
if has("cam_on"):
    for (a, b, up) in ((MK["cam_on"], MK["cam_off"], MK["cam_up"]), (MK["cam_on2"], MK["cam_off2"], None)):
        h = camhiss(b - a, int(a)); k = a + np.arange(len(h)) / SR
        gg = np.ones(len(h), np.float32) * 0.8
        if up: gg = np.interp(k, [a, up, up + 2.0, b], [0.8, 0.8, 2.6, 2.6]).astype(np.float32)
        put(h * gg[:, None], a)
    put(reverb(lay(filt(rng.standard_normal(int(0.6 * SR)).astype(np.float32), 500, 2500) * env(0.6, 0.1, 0.1) * 0.05,
                   np.pad(clap(0.2) * 0.15, (int(0.52 * SR), 0))), 0.6, 0.3, 2500, seed=60), MK["slide"] + 3.2, 0.9)
    r0 = MK["ring"]
    h = camhiss(6.2, 99); put(h, r0, 0.9)
    for j in range(2):
        put(ringback(1.0), r0 + 0.6 + j * 3.0, 1.0)
    st = rng.standard_normal((int(0.9 * SR), 2)).astype(np.float32) * 0.16 * env(0.9, 0.01, 0.02)[:, None]
    put(st, r0 + 5.3)
    put(clap(0.15) * 0.4, r0 + 5.3)

if has("heart_on", "out3", "mirror"):
    # 第百話: 心音が速くなり、最後の一本とともに全てが止まる
    hb = heartbeat(t_out3 - MK["heart_on"])
    put(hb, MK["heart_on"], 0.55)
    mix[int((t_out3 + 0.07) * SR):int((t_out3 + 0.4) * SR)] *= 0.15
    # 暗転後
    m0 = MK["mirror"]; m1 = scene_times("noreply")[0][0]
    rumble = filt(rng.standard_normal((int((m1 - m0 + 6) * SR), 2)).astype(np.float32), 25, 90, 3)
    k = np.arange(len(rumble)) / SR
    put(rumble * (np.minimum(k / (m1 - m0), 1) ** 2 * np.clip((m1 - m0 + 6 - k) / 6.0, 0, 1))[:, None].astype(np.float32), m0, 0.5)
    room = filt(rng.standard_normal((int(40 * SR), 2)).astype(np.float32), 100, 1500) * 0.0018
    put(room, t_out3 + 0.1)

mix *= 0.8

if has("scare"):
    # 最後の一撃
    ts = MK["scare"]
    d = 1.0; t = tt(d)
    nz = filt(rng.standard_normal((len(t), 2)).astype(np.float32), lo=900) * (np.exp(-t / 0.5))[:, None] * 0.5
    scr = np.zeros(len(t), np.float32)
    for f in (740, 932, 1109, 1397, 1568, 2217):
        ph = 2 * np.pi * np.cumsum(f * (1 + 0.5 * (t / d) ** 2 + 0.03 * np.sin(2 * np.pi * 31 * t))) / SR
        scr += signal.sawtooth(ph + 3 * np.sin(ph * 0.501)).astype(np.float32)
    scr = np.tanh(filt(scr, 500, 7000) * 0.6) * np.minimum(t / 0.004, 1)
    hit = np.stack([scr, np.roll(scr, 211)], 1) * 0.5 + nz + stereo(subhit(47, 1.0)) * 0.9
    if found_wav is not None:
        for semi, gg in ((-12, 1.0), (-5, 0.8), (7, 0.5)):
            v = np.tanh(pitch(found_wav, semi) * 14)[:len(t)]
            hit[:len(v)] += stereo(v) * gg * 0.3
    hit = np.tanh(hit * 1.4) * 0.97
    hit[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))[:, None]
    put(hit, ts)
    tail = reverb(hit[-int(0.25 * SR):] * 0.5, 4.0, 1.0, 1800, seed=77)
    put(tail[int(0.25 * SR):], ts + d, 0.22)

# 終幕 / 次回の札
if has("endbell"):
    e0 = MK["endbell"]
    put(reverb(bell(392, 10), 4.0, 0.5, 5000, seed=20), e0 + 1.0, 0.45)
    if not nxt:
        dd = drone(10.5, 9); k = np.arange(len(dd)) / SR
        put(dd * (np.minimum(k / 3, 1) * np.clip((10.2 - k) / 4.0, 0, 1))[:, None].astype(np.float32), e0, 0.3)

# ───────── マスター ─────────
mix = filt(mix, lo=22)
pk = np.abs(mix).max()
mix = np.where(np.abs(mix) > 0.85, np.sign(mix) * (0.85 + np.tanh((np.abs(mix) - 0.85) / 0.15) * 0.14), mix)
out = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
with wave.open(os.path.join(BUILD, "mix.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
print(f"[{EP}] wrote mix.wav {len(out) / SR:.1f}s (peak before limit {pk:.2f})")
