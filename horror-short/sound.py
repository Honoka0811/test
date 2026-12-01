# -*- coding: utf-8 -*-
"""効果音・環境音・音楽的な持続音をすべて numpy で合成し、ナレーション(voice/*.wav)とミックスする。
外部の音源は使わない。出力: output/mix.wav (48kHz ステレオ)
"""
import os, json, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
EV = json.load(open(os.path.join(HERE, 'events.json')))
T, VOICE, DUR = EV['T'], EV['VOICE'], EV['DURATION']
N = int(DUR * SR)
rng = np.random.default_rng(1313)

# ---------- 基本部品 ----------
def wn(n): return rng.standard_normal(n).astype(np.float32)
def _sos(kind, f, order=2): return butter(order, f, kind, fs=SR, output='sos')
def lp(x, f, o=2): return sosfilt(_sos('lowpass', f, o), x)
def hp(x, f, o=2): return sosfilt(_sos('highpass', f, o), x)
def bp(x, lo, hi, o=2): return sosfilt(_sos('bandpass', [lo, hi], o), x)
def tt(d): return np.arange(int(d * SR)) / SR
def sm(a, b, x): u = np.clip((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)
def kf(times, vals): return np.interp(np.arange(N) / SR, times, vals).astype(np.float32)   # キーフレームの包絡
def fade(x, a=0.005, r=0.01):
    x = x.copy(); na, nr = int(a * SR), int(r * SR)
    if na: x[:na] *= np.linspace(0, 1, na)
    if nr: x[-nr:] *= np.linspace(1, 0, nr)
    return x

dry = np.zeros((N, 2), np.float32)     # 直接音
send = np.zeros(N, np.float32)         # トンネル残響へ送る音
def put(t, sig, gain=1.0, pan=0.0, rev=0.3):
    s = int(t * SR)
    if s >= N or s + len(sig) <= 0: return
    if s < 0: sig = sig[-s:]; s = 0
    e = min(N, s + len(sig)); sig = sig[:e - s] * gain
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    dry[s:e, 0] += sig * l * 1.414; dry[s:e, 1] += sig * r * 1.414
    send[s:e] += sig * rev

# ---------- 個々の音 ----------
def step_shoe(pitch=1.0, hard=1.0):
    t = tt(0.3)
    heel = bp(wn(len(t)), 900 * pitch, 3400 * pitch) * np.exp(-t / 0.010)
    thud = np.sin(2 * np.pi * 92 * pitch * t * (1 + 0.5 * np.exp(-t / 0.02))) * np.exp(-t / 0.055)
    toe = bp(wn(len(t)), 1300, 4200) * np.exp(-np.maximum(t - 0.09, 0) / 0.008) * (t > 0.09) * 0.35
    scuff = bp(wn(len(t)), 2500, 7000) * np.exp(-((t - 0.05) / 0.03) ** 2) * 0.10
    return fade((heel * 0.9 * hard + thud * 0.9 + toe + scuff).astype(np.float32), 0.001, 0.02)

def step_wet(size=1.0):
    t = tt(0.4)
    slap = lp(wn(len(t)), 1700) * np.exp(-t / 0.022)
    squelch = bp(wn(len(t)), 350, 1300) * np.exp(-((t - 0.055) / 0.04) ** 2) * 0.6
    low = np.sin(2 * np.pi * 62 * t) * np.exp(-t / 0.05) * 0.9
    return fade(((slap * 1.3 + squelch + low) * size).astype(np.float32), 0.001, 0.03)

def clunk(close):
    """灯りが落ちる音。close: 0(遠い)..1(頭上)"""
    t = tt(1.2)
    thump = np.sin(2 * np.pi * np.cumsum(38 + 26 * np.exp(-t / 0.05)) / SR) * np.exp(-t / 0.2)
    click = bp(wn(len(t)), 1500, 7000) * np.exp(-t / 0.004)
    zap = np.sign(np.sin(2 * np.pi * 100 * t)) * (0.6 + 0.4 * wn(len(t))) * np.exp(-t / 0.045)
    zap = bp(zap, 200, 5000)
    ring = sum(np.sin(2 * np.pi * f * t + i) * np.exp(-t / d) for i, (f, d) in enumerate([(523, .35), (1337, .25), (2113, .18), (3301, .12)])) * 0.08
    x = thump * 1.2 + click * (0.5 + 0.8 * close) + zap * (0.25 + 0.5 * close) + ring
    if close < 0.6: x = lp(x, 900 + 5000 * close)
    return fade(x.astype(np.float32), 0.0005, 0.05)

def glass_pop():
    t = tt(1.1)
    burst = hp(wn(len(t)), 2500) * np.exp(-t / 0.03)
    tink = np.zeros(len(t))
    for _ in range(14):
        d = rng.uniform(0.02, 0.7); f = rng.uniform(3000, 9500); m = t > d
        tink += m * np.sin(2 * np.pi * f * (t - d)) * np.exp(-np.maximum(t - d, 0) / rng.uniform(0.01, 0.05)) * rng.uniform(0.1, 0.4)
    siz = hp(wn(len(t)), 5000) * (rng.random(len(t)) > 0.985) * np.exp(-t / 0.3) * 3
    thump = np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.08)
    return fade((burst + tink + siz + thump * 0.8).astype(np.float32), 0.0005, 0.05)

def croak(dur, r0, r1, vol0=1.0, vol1=1.0):
    """喉の奥で鳴る、がらがらという声"""
    n = int(dur * SR); x = np.zeros(n, np.float32); t = 0.0
    while t < dur:
        u = t / dur; x[int(t * SR)] = (0.5 + 0.5 * rng.random()) * (vol0 + (vol1 - vol0) * u)
        t += 1.0 / ((r0 + (r1 - r0) * u) * rng.uniform(0.7, 1.35))
    k = np.arange(400) / SR; pulse = np.exp(-k / 0.0016) * np.sin(2 * np.pi * 210 * k)
    y = np.convolve(x, pulse)[:n]
    y = bp(y, 450, 950) * 1.0 + bp(y, 1100, 1700) * 0.7 + bp(y, 2300, 3100) * 0.35
    y += bp(wn(n), 600, 2400) * np.abs(lp(np.abs(y), 30)) * 0.8        # 息の混じり
    return fade((y * np.hanning(n) ** 0.4).astype(np.float32), 0.02, 0.05)

def scream(dur=1.1):
    t = tt(dur); n = len(t)
    f = 640 + 520 * (1 - np.exp(-t / 0.045)) + 70 * np.sin(2 * np.pi * 29 * t) + 120 * lp(wn(n), 40) + 160 * (t / dur) ** 2
    out = np.zeros(n)
    for mult, g in [(1.0, 1.0), (1.435, 0.7), (0.5, 0.5)]:           # 不協和な 3 声
        ph = 2 * np.pi * np.cumsum(f * mult) / SR
        jit = lp(wn(n), 300) * 1.4
        out += g * sum(np.sin(k * ph + k * 0.6 * jit) / k ** 0.55 for k in range(1, 10))
    out *= 1 + 0.75 * np.sign(np.sin(2 * np.pi * 71 * t + 2 * lp(wn(n), 20)))   # ざらつき
    out = bp(out, 700, 4200) * 0.5 + hp(out, 4200) * 0.18
    out += hp(wn(n), 2200) * 1.3 * (0.6 + 0.4 * np.sin(2 * np.pi * 53 * t) ** 2)
    out = np.tanh(out * 1.1)
    sub = np.sin(2 * np.pi * np.cumsum(34 + 60 * np.exp(-t / 0.25)) / SR) * np.exp(-t / 0.7) * 1.2
    x = out * 0.8 + sub
    return fade(x.astype(np.float32), 0.003, 0.012)

def slam():
    t = tt(2.6); n = len(t)
    low = np.sin(2 * np.pi * np.cumsum(38 + 40 * np.exp(-t / 0.06)) / SR) * np.exp(-t / 0.32) * 1.5
    crash = bp(wn(n), 150, 6000) * np.exp(-t / 0.10)
    rat = np.zeros(n)
    exc = wn(n) * np.exp(-t / 0.5) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 26 * t * (1 + 0.3 * t))))
    for f in [173, 311, 447, 733, 1180, 1870]: rat += bp(exc, f * 0.97, f * 1.03) * 3
    return fade((low + crash * 1.2 + rat * 0.8).astype(np.float32), 0.0005, 0.1)

def bang():
    t = tt(1.6); n = len(t)
    low = np.sin(2 * np.pi * np.cumsum(44 + 50 * np.exp(-t / 0.04)) / SR) * np.exp(-t / 0.2) * 1.5
    hit = bp(wn(n), 200, 3500) * np.exp(-t / 0.035)
    exc = wn(n) * np.exp(-t / 0.3); rat = sum(bp(exc, f * 0.97, f * 1.03) for f in [205, 367, 512, 890, 1420]) * 2.2
    return fade((low + hit * 1.2 + rat).astype(np.float32), 0.0005, 0.08)

def whoosh(dur=0.5, f0=300, f1=2600):
    t = tt(dur); n = len(t); x = wn(n); out = np.zeros(n)
    for i in range(6):                                         # 帯域を動かしながら重ねる
        u0, u1 = i / 6, (i + 1) / 6; fc = f0 * (f1 / f0) ** np.sin(np.pi * (u0 + u1) / 2)
        out += bp(x, fc * 0.6, fc * 1.6) * np.exp(-((t / dur - (u0 + u1) / 2) / 0.22) ** 2)
    return fade((out * np.hanning(n)).astype(np.float32))

def heartbeat(strength=1.0):
    t = tt(0.42); x = np.zeros(len(t))
    for d, g in [(0.0, 1.0), (0.15, 0.7)]:
        m = t >= d; x += m * g * np.sin(2 * np.pi * np.cumsum(42 + 25 * np.exp(-np.maximum(t - d, 0) / 0.03)) / SR) * np.exp(-np.maximum(t - d, 0) / 0.07)
    return fade((lp(x, 160) * strength * 0.42).astype(np.float32), 0.002, 0.03)

def breath(dur, inhale=True, harsh=1.0):
    t = tt(dur); n = len(t)
    x = bp(wn(n), 900, 3600) if inhale else bp(wn(n), 450, 2000)
    x = x + bp(wn(n), 2500, 6000) * 0.3 * harsh
    env = np.sin(np.pi * (t / dur) ** (0.6 if inhale else 0.45)) ** 1.5
    return fade((x * env).astype(np.float32), 0.01, 0.02)

def scratch(dur=0.22):
    t = tt(dur); n = len(t)
    f = 2300 + 1500 * lp(wn(n), 30) + 900 * t / dur
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 140 * t)))
    return fade((x * 0.6 + hp(wn(n), 4000) * 0.5).astype(np.float32) * np.hanning(n).astype(np.float32))

# ---------- 配置 ----------
ev = EV['events']
def E(name): return [e for e in ev if e['type'] == name]
camz = np.array(EV['cam'])

# 足音(自分)
for e in E('step_stair'): put(e['t'], step_shoe(0.92 + 0.06 * rng.random(), 0.9), 0.30, pan=(-0.12 if e['k'] % 2 else 0.12), rev=0.5)
for e in E('step'): put(e['t'], step_shoe(1.0 + 0.06 * rng.random()), 0.33, pan=(-0.12 if e['k'] % 2 else 0.12), rev=0.75)
for e in E('step_run'): put(e['t'], step_shoe(0.86 + 0.08 * rng.random(), 1.3), 0.5, pan=(-0.18 if e['k'] % 2 else 0.18), rev=0.6)
# もうひとつの足音: 少し遅れて、濡れた裸足で
for e in E('step'):
    if 13.0 < e['t'] < T['stop']:
        g = 0.14 + 0.22 * sm(13.0, 16.0, e['t'])
        put(e['t'] + 0.27, lp(step_wet(), 2600), g, pan=0.3, rev=1.3)
put(T['extraStep'], step_wet(1.2), 1.15, pan=0.35, rev=1.4)            # 一歩、多い
put(T['stepBehind'], step_wet(1.2), 0.95, pan=-0.45, rev=0.6)          # 背後で一歩
# 追ってくる足音(走っている間)
t_ = T['run0'] + 0.25
while t_ < T['under']:
    put(t_, step_wet(1.0), 0.22 + 0.2 * sm(T['run0'], T['under'], t_), pan=rng.uniform(-0.5, 0.5), rev=1.0)
    t_ += rng.uniform(0.13, 0.22)

# 冒頭フック
for e in E('hook_out'):
    c = (e['k'] + 1) / 7
    put(e['t'], clunk(c), 0.22 + 0.45 * c, pan=rng.uniform(-0.2, 0.2), rev=0.9 - 0.5 * c)
put(1.04, slam()[: int(1.6 * SR)], 0.4, rev=0.8)
put(0.0, whoosh(0.25, 200, 1500), 0.3)
# 灯りが消えていく
for e in E('light_out'):
    c = float(np.clip(1 - e['dist'] / 42, 0, 1))
    put(e['t'], clunk(c), 0.34 + 0.5 * c ** 1.5, pan=rng.uniform(-0.15, 0.15), rev=1.3 - 0.9 * c)
for e in E('light_pop'): put(e['t'], glass_pop(), 0.5, pan=rng.uniform(-0.4, 0.4), rev=0.5)

# がらがら声
put(T['shadowIn'] + 0.3, croak(3.6, 9, 15, 0.3, 1.0), 0.20, pan=0.4, rev=0.7)       # 影が立ち上がる
put(T['outs'][5] + 0.05, croak(0.75, 16, 30, 0.6, 1.0), 0.45, pan=0.0, rev=0.5)    # 目の前に
put(T['lunge'] - 0.05, croak(0.4, 30, 55), 0.7, rev=0.4)
put(T['glance0'], croak(0.75, 28, 45), 0.6, pan=0.1, rev=0.4)
put(T['handsOut'] - 0.05, croak(0.55, 30, 50), 0.6, rev=0.5)
for k in range(5): put(T['handsOut'] + 0.02 + k * 0.075, scratch(0.12 + 0.05 * rng.random()), 0.28, pan=rng.uniform(-0.4, 0.4), rev=0.4)

# 振り向き・走り出しなどの風切り音
put(T['turn0'] - 0.05, whoosh(0.6, 250, 1800), 0.45, rev=0.3)
put(T['whipA0'] - 0.02, whoosh(0.35, 300, 3000), 0.6, rev=0.2)
put(T['glance0'] - 0.03, whoosh(0.25, 400, 3000), 0.35)
put(T['glance1'] - 0.22, whoosh(0.25, 400, 3000), 0.35)
put(T['under'] + 0.08, whoosh(0.5, 300, 2200), 0.4)
put(T['whipB0'] - 0.04, whoosh(0.3, 300, 3400), 0.7)
put(T['turnB0'], whoosh(1.9, 120, 500), 0.12)

# スライディング: 服が床をこする
t = tt(1.25); n = len(t)
scrape = bp(wn(n), 500, 4200) * (0.6 + 0.4 * lp(wn(n), 25) * 4) * np.exp(-((t - 0.45) / 0.42) ** 2)
put(T['slide0'] - 0.05, fade(scrape.astype(np.float32), 0.02, 0.1), 0.5, rev=0.4)
put(T['slide0'] + 0.02, step_shoe(0.7, 1.5), 0.6, rev=0.5)

# シャッター: モーター音 + 警告ブザー(近づくほど大きく)→ 落下
a, b = T['shutter0'], T['slam']
t = tt(b - a); n = len(t)
dist = np.interp(a + t, camz[:, 0], np.abs(camz[:, 1] - EV['SHUTTER_Z']))
prox = (1.0 / (1 + dist / 5.0)).astype(np.float32)
motor = (np.sign(np.sin(2 * np.pi * 54 * t)) * 0.4 + np.sin(2 * np.pi * 108 * t) * 0.5)
motor = bp(motor + wn(n) * 0.5, 80, 1400) + bp(wn(n), 1500, 5000) * (rng.random(n) > 0.9995) * 60
beep = np.sin(2 * np.pi * 1975 * t) * (np.sin(2 * np.pi * 2.4 * t) > 0) * 0.25
beep = beep * (1 - np.exp(-((t * 2.4) % 1) / 0.01))
put(a, fade(((motor * 0.5 + beep) * prox ** 1.6).astype(np.float32), 0.3, 0.01), 0.5, rev=0.6)
put(T['slam'], slam(), 0.8, rev=0.7)
for i, e in enumerate(E('bang')): put(e['t'], bang(), [0.7, 0.6, 0.75][i], pan=[-0.3, 0.35, -0.05][i], rev=0.6)
put(T['bangs'][2] + 0.1, croak(0.5, 22, 12, 1.0, 0.2), 0.16, rev=1.2)            # シャッターの向こうで遠ざかる声

# 貼り紙が現れる瞬間: 電球のジジッという音
t = tt(0.3); put(T['paperIn'] - 0.16, fade((np.sign(np.sin(2 * np.pi * 100 * t)) * bp(wn(len(t)), 800, 6000) * 0.5).astype(np.float32)), 0.22, rev=0.2)

# 心音
tb = 17.3
while tb < T['whipA0']:
    u = sm(17.3, 28.5, tb); put(tb, heartbeat(), 0.25 + 0.75 * u, rev=0.0); tb += 60.0 / (64 + 80 * u)
tb = T['run0'] + 0.2
while tb < T['slam']: put(tb, heartbeat(), 0.45, rev=0.0); tb += 60.0 / 172
tb = T['slam'] + 0.6
while tb < 48.25:
    u = sm(36, 44, tb); put(tb, heartbeat(), (0.75 - 0.4 * u) * (1 + 0.5 * sm(45.2, 48, tb)), rev=0.0); tb += 60.0 / (150 - 62 * u + 40 * sm(45.2, 48, tb))

# 息づかい
tb = T['turn1'] + 0.1
put(T['turn0'] + 0.1, breath(0.35, True, 1.2), 0.22)                   # 息をのむ
tb = T['run0'] + 0.15
while tb < T['slide0']:
    put(tb, breath(0.2, True, 1.2), 0.2, pan=-0.05, rev=0.1); put(tb + 0.21, breath(0.2, False, 1.0), 0.24, pan=0.05, rev=0.1); tb += 0.44
tb = T['slam'] + 0.35
while tb < 45.0:
    u = sm(35.8, 44.5, tb); per = 0.62 + 0.9 * u; g = 0.3 - 0.2 * u
    put(tb, breath(per * 0.42, True, 1.1), g, pan=-0.05, rev=0.15); put(tb + per * 0.46, breath(per * 0.5, False, 0.9), g * 1.1, pan=0.05, rev=0.15); tb += per
put(T['stepBehind'] + 0.25, breath(0.3, True, 1.3), 0.2)               # 足音に気づいて息が止まる
put(T['whipB0'] - 0.5, breath(0.4, True, 1.4), 0.12)

# 絶叫
sc = scream(T['black'] - T['face0'] + 0.02)
put(T['face0'] - 0.02, sc, 0.85, pan=-0.15, rev=0.5); put(T['face0'] - 0.012, sc, 0.85, pan=0.15, rev=0.0)
put(T['face0'] - 0.02, slam()[: int(1.0 * SR)], 0.7, rev=0.3)

# ---------- 持続音(環境・ドローン・弦のクラスター)----------
tN = np.arange(N) / SR
def stereo_noise(lo, hi):
    return np.stack([bp(wn(N), lo, hi), bp(wn(N), lo, hi)], 1).astype(np.float32)
bed = np.zeros((N, 2), np.float32)
# 蛍光灯のハム
hum = (np.sin(2 * np.pi * 100 * tN) * 0.6 + np.sin(2 * np.pi * 200 * tN + 1) * 0.3 + np.sign(np.sin(2 * np.pi * 100 * tN)) * 0.08 + np.sin(2 * np.pi * 50 * tN) * 0.4)
hum = hum * (1 + 0.15 * lp(wn(N), 6) * 4)
hum_env = kf([0, 0.05, 1.04, 1.1, 1.4, 2.5, 6.6, 11.5, 23, 25, 29.0, 29.15, 29.3, 34, 35.5, 35.6, DUR], [0, .9, .9, 0, 0, .5, 1, 1, 1, .8, .25, 0.05, .3, .6, .6, 0, 0])
bed += (hum * hum_env * 0.028)[:, None]
# 地下の低いうなり
rumble = stereo_noise(25, 110) * 4
rum_env = kf([0, 1.4, 6, 23, 29, 35.5, 37, 49.4, 50.7, 51, 53, 57, DUR], [.5, .5, .8, 1.1, 1.4, 1.4, .7, .7, 1.2, .5, .6, .5, 0])
bed += rumble * rum_env[:, None] * 0.05
# 雨
rain = stereo_noise(900, 9000) * (1 + 0.25 * np.stack([lp(wn(N), 3), lp(wn(N), 3)], 1) * 6)
rain_env = kf([0, 1.4, 1.45, 4.5, 6.6, 7.5, 34.4, 34.7, 35.5, 37, 45.8, 47.8, 49.3, 49.62, 50.7, 50.72, DUR], [0, 0, .55, .3, .1, 0, 0, .25, .22, .28, .3, .55, .5, .3, .3, 0, 0])
bed += rain * rain_env[:, None] * 0.085
# 不協和なドローン(D と E♭ のうなり)
dr = np.zeros(N)
for f, g in [(36.7, 1.0), (38.9, 0.9), (73.4, 0.5), (77.8, 0.45), (110.0, 0.2), (155.6, 0.12)]:
    dr += g * np.sin(2 * np.pi * f * tN + rng.uniform(0, 6)) * (1 + 0.3 * np.sin(2 * np.pi * rng.uniform(0.05, 0.2) * tN + rng.uniform(0, 6)))
res = sum(bp(wn(N), f * 0.985, f * 1.015) * 14 * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(0.03, 0.11) * tN + rng.uniform(0, 6))) for f in [311, 466, 622, 932])
drone_env = kf([0, 1.4, 6.6, 11.6, 16.9, 23.2, 24.5, 29.0, 29.2, 33, 35.5, 37.3, 41, 48.3, 48.4, 49.6, 50.7, 51.5, 53, 57, DUR],
               [.5, .25, .35, .5, .7, 1.0, 1.1, 1.7, 1.0, 1.3, 1.3, .35, .5, .95, .2, .2, 1.6, .5, .7, .6, 0])
bed += ((dr * 0.05 + res * 0.012) * drone_env)[:, None]
# 弦のクラスター(高音の半音でぶつかる持続音)
def saw(f, vib=0.0):
    ph = np.cumsum(f * (1 + vib * np.sin(2 * np.pi * 5.3 * tN + rng.uniform(0, 6)))) / SR
    return 2 * (ph % 1) - 1
cl = sum(saw(f * (1 + rng.uniform(-0.004, 0.004)), 0.004) for f in [987.8, 1046.5, 1108.7, 1174.7, 1480.0, 1568.0] for _ in range(2))
cl = lp(hp(cl, 600), 5200) * (0.75 + 0.25 * np.sin(2 * np.pi * 8.7 * tN))
cl2 = sum(saw(f * (1 + rng.uniform(-0.006, 0.006)), 0.003) for f in [73.4, 77.8, 146.8, 155.6] for _ in range(2)); cl2 = lp(cl2, 900)
str_env = kf([0, 16.9, 19.2, 23.2, 23.3, 24.6, 28.9, 29.1, 29.15, 41.2, 43.6, 48.2, 48.35, 49.62, 49.64, 50.7, 50.72, DUR],
             [0, 0, .12, .5, .1, .15, 1.0, 1.2, 0, 0, .12, .55, 0, 0, .9, 1.0, 0, 0])
bed[:, 0] += (cl * str_env * 0.020); bed[:, 1] += (np.roll(cl, 331) * str_env * 0.020)
bed += (cl2 * str_env * 0.03)[:, None]
# 消灯シーケンスに向かって上がっていくライザー
a, b = 24.6, T['lastOut']; t = tt(b - a); n = len(t); u = t / (b - a)
ris = np.zeros(n); src = wn(n)
for i in range(8):
    fc = 180 * (40 ** ((i + 0.5) / 8)); ris += bp(src, fc * 0.7, fc * 1.4) * np.exp(-((u - (i + 0.5) / 8) / 0.22) ** 2)
gl = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (u * 3.2)) / SR) + np.sin(2 * np.pi * np.cumsum(116.5 * 2 ** (u * 3.2)) / SR)
put(a, fade(((ris * 0.5 + gl * 0.16) * u ** 2.2).astype(np.float32), 0.05, 0.004), 0.55, rev=0.5)
# 走っているあいだの風と鼓動するパルス
a, b = T['run0'], T['slam']; t = tt(b - a); n = len(t)
wind = bp(wn(n), 150, 1200) * (0.6 + 0.4 * lp(wn(n), 4) * 5) * sm(0, 1.2, t)
pulse = np.sin(2 * np.pi * 55 * t) * (np.sin(2 * np.pi * 5.8 * t) > 0.2) * 0.9 + np.sin(2 * np.pi * 58.3 * t) * 0.4
put(a, fade((wind * 0.22 + lp(pulse, 200) * 0.3).astype(np.float32), 0.05, 0.01), 0.45, rev=0.2)
# 絶叫のあとの耳鳴り
a = T['black']; t = tt(3.4)
tin = (np.sin(2 * np.pi * 7230 * t) + 0.6 * np.sin(2 * np.pi * 7410 * t)) * np.exp(-t / 1.0)
put(a, fade(tin.astype(np.float32), 0.002, 0.3), 0.045, rev=0.0)
# タイトル: 低い一撃
put(T['title0'] - 0.02, bang()[: int(1.4 * SR)], 0.35, rev=1.5)
t = tt(1.6); rv = (bp(wn(len(t)), 500, 6000) * (t / 1.6) ** 3).astype(np.float32)       # 逆再生風の吸い込み
put(T['title0'] - 1.55, fade(rv, 0.01, 0.003), 0.16, rev=0.2)

# ---------- 残響 ----------
def ir(dur, decay, lo, hi, pre=0.018):
    t = tt(dur); x = bp(wn(len(t)), lo, hi) * np.exp(-t / decay)
    x[: int(pre * SR)] = 0
    for _ in range(14): x[int(rng.uniform(0.02, 0.12) * SR)] += rng.uniform(-3, 3)     # 初期反射
    return (x / np.sqrt(np.sum(x ** 2))).astype(np.float32)
wet = np.stack([fftconvolve(send, ir(3.2, 0.65, 120, 5200))[:N], fftconvolve(send, ir(3.2, 0.65, 120, 5200))[:N]], 1)

# ---------- ナレーション ----------
def load(k):
    with wave.open(os.path.join(HERE, 'voice', k + '.wav')) as w:
        assert w.getframerate() == SR
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
voice = np.zeros(N, np.float32); vsend = np.zeros(N, np.float32); her = np.zeros((N, 2), np.float32)
for k, t0 in VOICE.items():
    x = load(k); x = x / (np.max(np.abs(x)) + 1e-9)
    s = int(t0 * SR); e = min(N, s + len(x))
    if k == 'her':
        # 耳もとの囁き: 息を混ぜ、左右にずらして重ねる
        env = np.abs(lp(np.abs(x), 40)); br = bp(wn(len(x)), 1500, 7000) * env * 2.2
        y = hp(x, 350) * 0.45 + br
        y = y / np.max(np.abs(y))
        her[s:e, 0] += y[: e - s] * 0.62; d = int(0.011 * SR); her[s + d:min(N, e + d), 1] += y[: min(N, e + d) - s - d] * 0.5
        vsend[s:e] += y[: e - s] * 0.5
        continue
    g = {'n6': 0.9, 'n7': 0.95, 'n10': 0.75}.get(k, 0.8)
    x = np.tanh(x * 1.6) / np.tanh(1.6)                      # 軽いコンプレッション
    x = x + hp(x, 3000) * 0.25                                # 子音をはっきり
    voice[s:e] += x[: e - s] * g
    vsend[s:e] += x[: e - s] * g * (0.5 if k == 'n10' else 0.16)
vwet = fftconvolve(vsend, ir(1.6, 0.32, 200, 6000))[:N]

# ナレーション中は環境音を少し下げる
hop = SR // 50; nb = N // hop
rms = np.sqrt(np.mean(voice[: nb * hop].reshape(nb, hop) ** 2, axis=1)); envv = np.zeros(nb)
for i in range(nb): envv[i] = max(rms[i], envv[i - 1] * 0.94 if i else 0)
duck = np.interp(np.arange(N), np.arange(nb) * hop, np.clip(envv / 0.1, 0, 1)); duck = lp(duck, 8)
bed *= (1 - 0.4 * duck)[:, None]
sfx = (dry + wet * 0.5) * 0.72
sfx *= (1 - 0.18 * duck)[:, None]

def _db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
print('sec    bed   sfx  voice')
for a in range(0, int(DUR), 4):
    sl = slice(a * SR, (a + 4) * SR); print(f'{a:3d} {_db(bed[sl]):6.1f} {_db(sfx[sl]):6.1f} {_db(voice[sl] * 0.62):6.1f}')
mix = bed + sfx + her + (voice * 0.62)[:, None] + (vwet * 0.5)[:, None]
# 全体のフェード(頭と終わり)
g = np.ones(N, np.float32); k = int(0.02 * SR); g[:k] = np.linspace(0, 1, k); k = int(1.2 * SR); g[-k:] = np.linspace(1, 0, k)
mix *= g[:, None]
mix = hp(mix.T, 22).T
# ソフトリミッター
mix = mix * 1.15
mix = np.where(np.abs(mix) < 0.7, mix, np.sign(mix) * (0.7 + 0.29 * np.tanh((np.abs(mix) - 0.7) / 0.29)))
print('peak', float(np.max(np.abs(mix))), 'rms', float(np.sqrt(np.mean(mix ** 2))))
os.makedirs(os.path.join(HERE, 'output'), exist_ok=True)
with wave.open(os.path.join(HERE, 'output', 'mix.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
print('wrote output/mix.wav')
