#!/usr/bin/env python3
"""サウンドトラックをすべて波形合成で生成する (素材ファイル不使用)。
timeline.json を映像と共有しているので、効果音は映像のイベントと同期する。"""
import json, sys, os
import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, 'timeline.json')))
SR = 48000
DUR = T['duration']
N = int(DUR * SR)
rs = np.random.RandomState(404)

def sos(kind, f, order=2):
    return signal.butter(order, np.array(f) / (SR / 2), kind, output='sos')
def filt(x, kind, f, order=2):
    return signal.sosfilt(sos(kind, f, order), x)
def noise(n):
    return rs.randn(int(n))
def env_exp(n, tau):
    return np.exp(-np.arange(int(n)) / (tau * SR))
def fade(x, a=0.005, r=0.01):
    n = len(x); a = min(int(a * SR), n // 2); r = min(int(r * SR), n // 2)
    y = x.copy()
    if a > 0: y[:a] *= np.linspace(0, 1, a)
    if r > 0: y[-r:] *= np.linspace(1, 0, r)
    return y
def tri_env(n, peak=0.5, p=1.0):
    n = int(n); k = int(n * peak)
    return np.concatenate([np.linspace(0, 1, max(k, 1)) ** p, np.linspace(1, 0, max(n - k, 1)) ** p])[:n]

def mixs(*xs):
    n = max(len(x) for x in xs); o = np.zeros(n)
    for x in xs: o[:len(x)] += x
    return o

class Bus:
    def __init__(self):
        self.buf = np.zeros((N + SR * 4, 2))
    def add(self, x, t, gain=1.0, pan=0.0):
        i = int(t * SR)
        if i < 0: x = x[-i:]; i = 0
        n = min(len(x), len(self.buf) - i)
        if n <= 0: return
        l = np.cos((pan + 1) * np.pi / 4); r = np.sin((pan + 1) * np.pi / 4)
        self.buf[i:i + n, 0] += x[:n] * gain * l * 1.414
        self.buf[i:i + n, 1] += x[:n] * gain * r * 1.414

def make_ir(rt, bright, seed, pre=0.0):
    r = np.random.RandomState(seed)
    n = int(rt * 1.3 * SR)
    ir = np.zeros((n, 2))
    for c in range(2):
        x = r.randn(n) * np.exp(-np.arange(n) / (rt / 6.9 * SR))
        x = signal.sosfilt(sos('low', bright), x)
        x = signal.sosfilt(sos('high', 120), x)
        ir[:, c] = x
    ir /= np.sqrt((ir ** 2).sum(axis=0)).max()
    if pre > 0: ir = np.concatenate([np.zeros((int(pre * SR), 2)), ir])
    return ir
def reverb(bus, ir, wet):
    out = np.zeros_like(bus.buf)
    for c in range(2):
        out[:, c] = signal.fftconvolve(bus.buf[:, c], ir[:, c])[:len(out)]
    return bus.buf + out * wet

corr = Bus()   # 廊下 (長い残響)
apt = Bus()    # 室内 (デッド)
dry = Bus()    # 体に近い音・劇伴

# ------------------------------------------------------------------ 基本音色
def footstep(heavy=1.0):
    n = int(0.16 * SR); t = np.arange(n) / SR
    thump = np.sin(2 * np.pi * (95 * np.exp(-t * 22) + 48) * t) * np.exp(-t * 38)
    scuff = filt(noise(n), 'band', [700, 3200]) * np.exp(-t * 55) * 0.5
    tap = filt(noise(n), 'high', 2500) * np.exp(-t * 300) * 0.35
    return fade(thump * heavy + scuff + tap, 0.001, 0.02)
def thud(f=60, dur=0.5, drop=0.5, dec=9):
    n = int(dur * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f * (drop + (1 - drop) * np.exp(-t * 14))) / SR
    return fade(np.sin(ph) * np.exp(-t * dec), 0.001, 0.03)
def clack():
    n = int(0.25 * SR); t = np.arange(n) / SR
    click = filt(noise(n), 'high', 3000) * np.exp(-t * 500)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 45) * 0.8 + np.sin(2 * np.pi * 523 * t) * np.exp(-t * 70) * 0.3
    zap = filt(noise(n), 'band', [1500, 6000]) * np.exp(-t * 60) * (np.sin(2 * np.pi * 100 * t) > 0.2) * 0.4
    return fade(click + body + zap, 0.0005, 0.02)
def door_bang(power=1.0):
    n = int(0.9 * SR); t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (58 + 40 * np.exp(-t * 30)) * t) * np.exp(-t * 9)
    metal = sum(np.sin(2 * np.pi * f * t + rs.rand() * 6) * np.exp(-t * d) for f, d in [(212, 14), (347, 18), (531, 24), (789, 30), (1130, 40)]) * 0.22
    hit = filt(noise(n), 'band', [200, 5000]) * np.exp(-t * 60) * 0.9
    rattle = filt(noise(n), 'band', [1800, 7000]) * np.exp(-t * 12) * (np.sin(2 * np.pi * 37 * t) ** 2) * 0.25
    return fade((body * 1.3 + metal + hit + rattle) * power, 0.0005, 0.05)
def croak(dur, rate0=22, rate1=22, seed=0, bright=1.0):
    """喉の奥で鳴る断続音: 不規則なパルス列を声道のフォルマントに通す"""
    r = np.random.RandomState(seed + 7)
    n = int(dur * SR); x = np.zeros(n); t = 0.0
    while t < dur:
        u = t / dur; rate = rate0 + (rate1 - rate0) * u
        i = int(t * SR)
        if i < n: x[i] = 0.5 + r.rand()
        t += (1.0 / rate) * (0.6 + 0.8 * r.rand())
    g = np.exp(-np.arange(int(0.004 * SR)) / (0.0009 * SR))
    x = np.convolve(x, g)[:n]
    y = np.zeros(n)
    for f, q, a in [(420, 5, 1.0), (980, 7, 0.8), (2350, 9, 0.5 * bright), (3400, 9, 0.25 * bright)]:
        b, aa = signal.iirpeak(f / (SR / 2), q)
        y += signal.lfilter(b, aa, x) * a
    y += filt(noise(n), 'band', [900, 3000]) * 0.02 * np.abs(signal.hilbert(y)) ** 0.5
    return y / (np.abs(y).max() + 1e-9)
def shriek(dur, f0=650, f1=1500, seed=1):
    r = np.random.RandomState(seed)
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    jit = signal.sosfilt(sos('low', 40), r.randn(n)) * 14
    out = np.zeros(n)
    for k, det in enumerate([1.0, 1.013, 0.5, 1.498, 2.01]):
        f = (f0 + (f1 - f0) * u ** 0.6) * det * (1 + 0.035 * np.sin(2 * np.pi * (31 + 5 * k) * t) + jit * 0.01)
        ph = 2 * np.pi * np.cumsum(f) / SR
        out += signal.sawtooth(ph) * (1.0 if k < 2 else 0.5)
    out += filt(r.randn(n), 'band', [1500, 7000]) * 1.2
    for f, q in [(1100, 3), (2700, 4), (3900, 4)]:
        b, a = signal.iirpeak(f / (SR / 2), q); out += signal.lfilter(b, a, out) * 0.8
    out = np.tanh(out * 1.6)
    out *= (0.75 + 0.25 * np.sign(np.sin(2 * np.pi * 47 * t)))  # 声が割れる
    return fade(out, 0.004, 0.06)
def breath(dur, kind='in', strength=1.0):
    n = int(dur * SR)
    x = noise(n)
    if kind == 'in':
        y = filt(x, 'band', [1400, 5200]) + filt(x, 'band', [600, 1100]) * 0.35
        e = tri_env(n, 0.65, 1.3)
    else:
        y = filt(x, 'band', [500, 2400]) + filt(x, 'band', [2400, 4200]) * 0.3
        e = tri_env(n, 0.2, 1.5)
    trem = 1 + 0.25 * signal.sosfilt(sos('low', 18), noise(n))
    return y * e * trem * strength
def creak(dur, f0=320, f1=470, seed=3):
    r = np.random.RandomState(seed)
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    f = f0 + (f1 - f0) * u + signal.sosfilt(sos('low', 12), r.randn(n)) * 300
    ph = 2 * np.pi * np.cumsum(f) / SR
    stick = (np.sin(2 * np.pi * (14 + 22 * u) * t) > -0.2).astype(float)
    stick = signal.sosfilt(sos('low', 300), stick)
    y = (signal.sawtooth(ph) * 0.6 + np.sin(ph * 2.01) * 0.4) * stick
    y = filt(y, 'band', [250, 2600])
    return fade(y * tri_env(n, 0.3), 0.01, 0.05)
def whoosh(dur, f0=300, f1=2500):
    n = int(dur * SR); x = noise(n); e = tri_env(n, 0.5, 2)
    lo = filt(x, 'band', [f0, f0 * 3]); hi = filt(x, 'band', [f1 * 0.5, f1])
    u = np.linspace(0, 1, n)
    return (lo * (1 - u) + hi * u) * e
def glitch(dur, seed=5):
    r = np.random.RandomState(seed)
    n = int(dur * SR); out = np.zeros(n); i = 0
    while i < n:
        k = int(SR * (0.004 + r.rand() * 0.035)); f = r.choice([55, 110, 220, 440, 880, 1760, 3520, 7040])
        seg = signal.square(2 * np.pi * f * np.arange(k) / SR) if r.rand() < 0.6 else r.randn(k)
        if r.rand() < 0.25: seg *= 0
        out[i:i + k] = seg[:max(0, min(k, n - i))]; i += k
    hold = 6
    out = np.repeat(out[::hold], hold)[:n]
    return out * 0.6

# ------------------------------------------------------------------ 環境音
t = np.arange(N) / SR
OFF = {int(k): v for k, v in T['lightsOff'].items()}
hum = np.zeros(N)
for i in range(1, 8):
    f = 50 * (1 + (i - 4) * 0.0009)
    gate = (t < OFF[i]).astype(float)
    gate = signal.sosfilt(sos('low', 60), gate)
    buzz = sum(np.sin(2 * np.pi * f * k * t + i) / k ** 0.9 for k in (2, 4, 6, 8, 12, 16, 24))
    near = 1.0 / (0.6 + 0.35 * (i - 1))   # 手前の灯具ほど大きい
    hum += buzz * gate * near
hum = filt(hum, 'low', 4500) * 0.012
# チラつく蛍光灯のジジッという音
crk = filt(noise(N), 'band', [2500, 8000]) * (signal.sosfilt(sos('low', 30), (rs.rand(N) < 0.0006).astype(float) * 40) ** 1.0)
crk *= (t < OFF[3]) * 0.05
room = filt(noise(N), 'low', 180, 2) * 0.02 + filt(noise(N), 'band', [200, 900]) * 0.0025
inside = (t > T['doorSlam']).astype(float)
inside = signal.sosfilt(sos('low', 8), inside)
fridge = (np.sin(2 * np.pi * 100 * t) * 0.5 + np.sin(2 * np.pi * 50 * t) + np.sin(2 * np.pi * 150.3 * t) * 0.2) * 0.0035 * inside
amb = np.stack([hum + crk + room + fridge, hum + np.roll(crk, 700) + np.roll(room, 5000) + fridge], axis=1)

# ------------------------------------------------------------------ イベント
# 歩く足音
k = 1
while k / T['stepRate'] < T['walkEnd']:
    st = k / T['stepRate']
    corr.add(footstep(0.8), st, 0.34 * (1 if st < 5.3 else 0.7), pan=0.18 * (1 if k % 2 else -1)); k += 1
for st, g in [(11.66, 0.3), (11.86, 0.26), (20.0, 0.2), (20.25, 0.22)]:
    corr.add(footstep(0.7), st, g, pan=0.1)

# 蛍光灯が奥から順に落ちる
order = [7, 6, 5, 4, 3, 2, 1]
for j, i in enumerate(order):
    tt = OFF[i]; dist = (i - 1) / 6.0
    c = clack()
    c = filt(c, 'low', 9000 - 6500 * dist)
    corr.add(c, tt, 0.25 + 0.55 * (1 - dist), pan=0.0)
    dry.add(thud(52 - j * 2.5, 1.6, 0.55, 3.2), tt, 0.16 + 0.085 * j)
# ライト点灯のクリック
dry.add(filt(noise(int(0.01 * SR)), 'high', 2000) * env_exp(0.01 * SR, 0.002), T['flashOn'], 0.25)
dry.add(thud(900, 0.03, 0.8, 120), T['flashOn'], 0.1)

# 背後の物音 → 振り返る
corr.add(thud(70, 0.6, 0.5, 9) + np.pad(filt(noise(int(0.25 * SR)), 'band', [150, 1200]) * env_exp(0.25 * SR, 0.03), (0, int(0.35 * SR))) * 0.6, T['thump'], 0.75, pan=0.5)
dry.add(whoosh(0.45, 200, 1800), T['whip'][0], 0.12)
# 水滴
for dt_, f in [(17.95, 1500), (18.5, 1250), (18.95, 1700)]:
    n = int(0.05 * SR); tt = np.arange(n) / SR
    corr.add(np.sin(2 * np.pi * f * np.exp(-tt * 14) * tt) * np.exp(-tt * 70), dt_, 0.1, pan=-0.2)

# 喉の音
dry.add(filt(croak(0.9, 16, 24, 1), 'low', 3500), 14.0, 0.13, pan=-0.6)
dry.add(filt(croak(0.5, 20, 26, 2), 'low', 3500), 14.45, 0.1, pan=0.5)
dry.add(croak(1.3, 14, 22, 3) * np.linspace(0.3, 1, int(1.3 * SR)), 18.35, 0.2, pan=0.1)

# 天井の顔
st = T['sting']
dry.add(thud(95, 2.2, 0.3, 2.2), st, 0.6)
n = int(1.6 * SR); tt = np.arange(n) / SR
cluster = sum(signal.sawtooth(2 * np.pi * f * (1 + 0.006 * np.sin(2 * np.pi * (5 + j) * tt)) * tt) for j, f in enumerate([233, 247, 311, 466, 494, 622, 932]))
cluster = filt(cluster, 'band', [200, 5000]) * np.exp(-tt * 2.2) / 7
dry.add(fade(np.tanh(cluster * 3), 0.002, 0.2), st, 0.5)
dry.add(filt(noise(int(0.4 * SR)), 'band', [300, 6000]) * env_exp(0.4 * SR, 0.07), st, 0.4)
dry.add(shriek(0.75, 600, 1350, 11), T['ceilLunge'] - 0.12, 0.6)
corr.add(shriek(0.75, 600, 1350, 11), T['ceilLunge'] - 0.12, 0.25)
dry.add(whoosh(0.4, 300, 2500), T['ceilLunge'], 0.18)

# 走る
r0, r1 = T['run']
k = 0
while r0 + k / T['runStepRate'] < r1 + 0.1:
    st = r0 + k / T['runStepRate']
    corr.add(footstep(1.5), st, 0.6, pan=0.25 * (1 if k % 2 else -1)); k += 1
# 天井を這う音 (不規則な連打) と追ってくる声
tt_ = r0 + 0.2
while tt_ < 24.15:
    kn = thud(140 + rs.rand() * 120, 0.09, 0.6, 50) + filt(noise(int(0.09 * SR)), 'band', [500, 3000]) * env_exp(0.09 * SR, 0.012) * 0.5
    prox = 0.5 + 0.5 * np.clip((tt_ - r0) / 3.0, 0, 1)
    corr.add(kn, tt_, 0.42 * prox, pan=rs.uniform(-0.7, 0.7)); tt_ += 0.055 + rs.rand() * 0.07
ch = croak(3.3, 26, 40, 5, 1.4); ch *= np.linspace(0.35, 1.0, len(ch))
corr.add(ch, r0 + 0.2, 0.3)
corr.add(shriek(0.9, 800, 1250, 12), T['lookBack'][0] + 0.2, 0.38)
# 鼓動のような低音の連打
k = 0
while r0 + k * 0.27 < 25.3:
    dry.add(thud(62, 0.22, 0.6, 16), r0 + k * 0.27, 0.34 if k % 2 == 0 else 0.22); k += 1

# 404号室のドア
do = T['doorOpen']
for j in range(5):
    dry.add(mixs(filt(noise(int(0.02 * SR)), 'band', [1500, 6000]) * env_exp(0.02 * SR, 0.004), thud(700 + 150 * j, 0.03, 0.9, 90) * 0.5), do - 0.05 + j * 0.045, 0.35, pan=0.3)
corr.add(creak(0.33, 380, 620, 4), do + 0.08, 0.3, pan=0.3)
for st in (24.45, 24.68, 24.88): apt.add(footstep(1.3), st, 0.5)
dry.add(whoosh(0.35, 150, 900), T['doorSlam'] - 0.36, 0.2)
apt.add(door_bang(1.3), T['doorSlam'], 1.0)
dry.add(thud(48, 1.4, 0.5, 4), T['doorSlam'], 0.85)
dry.add(mixs(filt(noise(int(0.03 * SR)), 'high', 1500) * env_exp(0.03 * SR, 0.004), thud(420, 0.06, 0.8, 60)), T['doorSlam'] + 0.27, 0.4)  # 鍵
corr.add(shriek(0.4, 900, 1500, 13), T['doorSlam'] - 0.3, 0.3)
for j, b in enumerate(T['bangs']):
    apt.add(door_bang(1.0 + 0.12 * j), b, 0.95)
    dry.add(thud(44, 1.0, 0.5, 5), b, 0.55)
# 爪でドアを引っ掻く
n = int(0.95 * SR); tt = np.arange(n) / SR
scr = filt(noise(n), 'band', [1800, 5200]) * (0.5 + 0.5 * np.sin(2 * np.pi * (38 + 10 * np.sin(tt * 9)) * tt)) ** 3 * tri_env(n, 0.3)
apt.add(scr, 27.35, 0.2); apt.add(scr[::-1] * tri_env(n, 0.5), 28.2, 0.07)

# 背後の床鳴り
apt.add(filt(creak(0.75, 240, 330, 8), 'low', 1800), T['creak'], 0.16, pan=0.55)
apt.add(filt(creak(0.3, 300, 260, 9), 'low', 1500), T['creak'] + 1.05, 0.08, pan=0.5)
dry.add(filt(croak(0.7, 12, 17, 21), 'low', 1600), T['creak'] + 0.2, 0.05, pan=0.6)
# コートに驚く
dry.add(thud(110, 0.5, 0.5, 8), T['coat'] + 0.03, 0.3)
# 足が見える → 見上げる
n = int((T['lunge'] - T['feet']) * SR); tt = np.arange(n) / SR; u = tt / tt[-1]
sub = np.sin(2 * np.pi * 36 * tt) * u ** 1.6 * 0.55 + np.sin(2 * np.pi * 38.2 * tt) * u ** 2 * 0.4
whine = (np.sin(2 * np.pi * 5900 * tt) + np.sin(2 * np.pi * 6044 * tt + 1) + np.sin(2 * np.pi * (3100 + 500 * u) * tt)) * u ** 2.2 * 0.035
dry.add(fade(sub + whine, 0.3, 0.004), T['feet'], 0.85)
cr = croak(T['lunge'] - T['feet'] - 0.25, 9, 24, 31, 1.2); cr *= np.linspace(0.12, 1.0, len(cr)) ** 1.5
apt.add(cr, T['feet'] + 0.25, 0.4)
# 飛びかかる
lg = T['lunge']
dry.add(shriek(0.62, 520, 1700, 14), lg - 0.02, 1.0)
dry.add(thud(100, 1.2, 0.3, 4), lg, 1.0)
dry.add(filt(noise(int(0.5 * SR)), 'band', [200, 7000]) * env_exp(0.5 * SR, 0.09), lg, 0.55)
dry.add(glitch(T['floor'] - lg - 0.12, 6) * np.linspace(0.3, 1, int((T['floor'] - lg - 0.12) * SR)), lg + 0.12, 0.3)
for j, dt_ in enumerate([0.36, 0.5, 0.58]):
    apt.add(thud(260 - 40 * j, 0.06, 0.7, 60) + filt(noise(int(0.06 * SR)), 'band', [1200, 6000]) * env_exp(0.06 * SR, 0.008), lg + dt_, 0.5 / (1 + j))
# 床から: 屈み込んでくる
b0, b1 = T['bend']
cr = croak(T['cut'] - b0 + 0.1, 8, 30, 41, 1.5); cr *= np.linspace(0.1, 1.0, len(cr)) ** 1.3
dry.add(cr, b0 - 0.1, 0.6, pan=0.15)
n = int((T['cut'] - 35.3) * SR); tt = np.arange(n) / SR; u = tt / tt[-1]
dry.add(fade((np.sin(2 * np.pi * 33 * tt) + 0.6 * np.sin(2 * np.pi * 49.5 * tt)) * u ** 2.5, 0.2, 0.002), 35.3, 0.8)
apt.add(filt(noise(int(0.5 * SR)), 'band', [900, 4000]) * tri_env(int(0.5 * SR), 0.4) * 0.5, b0 - 0.05, 0.12)  # 衣擦れ
dry.add(glitch(0.09, 9), T['cut'], 0.5)

# ------------------------------------------------------------------ 息づかい
def breathe(t0, t1, period, strength, shake=0.0, pan=0.0):
    tt_ = t0
    while tt_ < t1:
        p = period * (1 + rs.uniform(-0.12, 0.12))
        dry.add(breath(p * 0.42, 'in', strength * (1 + rs.uniform(-shake, shake))), tt_, 0.5, pan)
        dry.add(breath(p * 0.5, 'out', strength * 0.9), tt_ + p * 0.46, 0.5, pan)
        tt_ += p
breathe(0.6, 6.0, 2.6, 0.035)
breathe(6.3, 8.0, 1.9, 0.06, 0.2)
breathe(8.1, 12.0, 1.25, 0.1, 0.3)
breathe(12.1, 13.5, 0.85, 0.15, 0.4)
breathe(13.75, 16.5, 0.7, 0.12, 0.5)
breathe(17.3, 19.0, 1.0, 0.11, 0.4)
dry.add(breath(0.35, 'in', 0.5), 19.85, 0.5)                    # 息を呑む
breathe(20.7, 25.3, 0.5, 0.3, 0.3)
breathe(25.5, 27.6, 0.62, 0.28, 0.3)
breathe(27.6, 29.9, 1.0, 0.16, 0.3)
dry.add(breath(0.3, 'in', 0.42), T['coat'] + 0.02, 0.5)          # コートに驚く
dry.add(breath(1.0, 'out', 0.3) * (1 + 0.5 * np.sin(2 * np.pi * 9 * np.arange(int(1.0 * SR)) / SR)), T['coat'] + 0.55, 0.5)
dry.add(breath(0.22, 'in', 0.4), T['feet'] + 0.05, 0.5)

# 緊張を高める持続音 (ズーム〜消灯まで)
n = int((OFF[1] - 6.0) * SR); tt = np.arange(n) / SR; u = tt / tt[-1]
dr = sum(signal.sawtooth(2 * np.pi * f * tt + j) for j, f in enumerate([41.2, 43.6, 61.9])) / 3
dr = filt(dr, 'low', 160, 4) * (0.15 + 0.85 * u ** 1.5) * 0.5
hi = sum(np.sin(2 * np.pi * (f * (1 + 0.05 * u)) * tt + j * 1.3) * (1 + 0.5 * np.sin(2 * np.pi * (0.7 + 0.3 * j) * tt)) for j, f in enumerate([1975, 2093, 2794, 2960, 3136])) / 5
hi *= u ** 2.5 * 0.07
dry.add(fade(dr + hi, 1.0, 0.01), 6.0, 0.4)
# 暗闇の鼓動
for k in range(8):
    b = 13.75 + k * 0.62
    if b > 16.4: break
    dry.add(thud(55, 0.2, 0.6, 18), b, 0.22); dry.add(thud(50, 0.2, 0.6, 18), b + 0.2, 0.15)

# ------------------------------------------------------------------ ミックス
ir_c = make_ir(1.9, 3800, 1, 0.012)
ir_a = make_ir(0.45, 5000, 2, 0.004)
mix = reverb(corr, ir_c, 0.55) + reverb(apt, ir_a, 0.3) + dry.buf
mix = mix[:N]
# 室内に入ったら廊下の音はドア越しにこもる
slam = int(T['doorSlam'] * SR)
tail = reverb(corr, ir_c, 0.55)[:N]
muff = np.stack([filt(tail[:, c], 'low', 500, 2) for c in range(2)], axis=1) * 0.5
g = np.zeros(N); g[slam:] = 1; g = signal.sosfilt(sos('low', 30), g)[:, None]
mix = mix - tail * g + muff * g
mix += amb
# 完全な無音にするところ
def duck(t0, t1, level, ramp=0.03):
    i0, i1, r = int(t0 * SR), int(min(t1, DUR) * SR), int(ramp * SR)
    e = np.ones(N); e[i0:i1] = level
    e[i0:i0 + r] = np.linspace(1, level, r)
    if i1 + r < N: e[i1:i1 + r] = np.linspace(level, 1, r)
    return e[:, None]
mix *= duck(T['floor'], T['floor'] + 0.5, 0.25, 0.01)
mix *= duck(T['cut'] + 0.09, DUR, 0.0, 0.004)
mix[:int(0.4 * SR)] *= np.linspace(0, 1, int(0.4 * SR))[:, None]
mix = np.tanh(mix * 1.1) / np.tanh(1.1)
mix = mix / np.abs(mix).max() * 0.94
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'build', 'soundtrack.wav')
os.makedirs(os.path.dirname(out), exist_ok=True)
wavfile.write(out, SR, (mix * 32767).astype(np.int16))
print('wrote', out, 'peak', np.abs(mix).max(), 'rms', np.sqrt((mix ** 2).mean()))
