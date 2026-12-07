# -*- coding: utf-8 -*-
"""環境音・効果音を numpy/scipy だけで合成し、ナレーションとミックスして動画に合成する(外部音源なし)。
映像側(render.html)が書き出した output/events.json のタイミング(足音・ノック・扉・暗視など)に同期させる。
使い方: python3 sound.py   → output/mix.wav, output/haunted_hospital.mp4
"""
import os, json, wave, subprocess
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
ev = json.load(open(os.path.join(OUT, 'events.json')))
T = ev['T']
D = ev['duration']
N = int(D * SR)
rng = np.random.default_rng(20261114)
L = np.zeros(N); R = np.zeros(N)       # ドライ
SEND = np.zeros(N)                     # リバーブ送り(モノラル)

def tt(sec): return np.arange(int(sec * SR)) / SR
def bp(x, lo, hi, order=2): return signal.sosfilt(signal.butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), x)
def lp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, 'lowpass', fs=SR, output='sos'), x)
def hp(x, f, order=2): return signal.sosfilt(signal.butter(order, f, 'highpass', fs=SR, output='sos'), x)
def noise(sec): return rng.standard_normal(int(sec * SR))
def smoothrand(sec, rate, seed):  # 0..1 のゆっくり変化する乱数
    r = np.random.default_rng(seed)
    pts = r.random(int(sec * rate) + 3)
    return np.interp(np.arange(int(sec * SR)) / SR * rate, np.arange(len(pts)), pts)

def add(x, t0, gain=1.0, pan=0.0, send=0.0):
    s = int(t0 * SR)
    if s >= N: return
    if s < 0: x = x[-s:]; s = 0
    x = x[: N - s] * gain
    a = (pan + 1) * np.pi / 4
    L[s: s + len(x)] += x * np.cos(a)
    R[s: s + len(x)] += x * np.sin(a)
    SEND[s: s + len(x)] += x * send

def hash1(n):  # render.html の hash1 と同じ値を返す
    n &= 0xffffffff
    n = (n ^ 61) ^ (n >> 16)
    n = (n * 9) & 0xffffffff
    n ^= n >> 4
    n = (n * 0x27d4eb2d) & 0xffffffff
    n ^= n >> 15
    return n / 4294967296

END_AMB = T['static'][0]

# ---------- 環境音 ----------
# 部屋鳴り(ブラウンノイズ)
b = np.cumsum(rng.standard_normal(N)) * 0.02
b = hp(b, 25); b = lp(b, 180)
b2 = lp(hp(np.cumsum(rng.standard_normal(N)) * 0.02, 25), 180)
amb_gate = np.ones(N); amb_gate[int(END_AMB * SR):] = 0
L += b / np.std(b) * 0.010 * amb_gate; R += b2 / np.std(b2) * 0.010 * amb_gate
# 隙間風
wind = bp(noise(D), 250, 900) * (0.3 + 0.7 * smoothrand(D, 0.25, 3) ** 2)
wind2 = bp(noise(D), 250, 900) * (0.3 + 0.7 * smoothrand(D, 0.25, 4) ** 2)
L += wind / np.std(wind) * 0.006 * amb_gate; R += wind2 / np.std(wind2) * 0.006 * amb_gate
# 風の笛鳴り
t = tt(D)
wf = 760 + 160 * (smoothrand(D, 0.15, 5) - 0.5) * 2
whistle = np.sin(2 * np.pi * np.cumsum(wf) / SR) * np.clip(smoothrand(D, 0.12, 6) * 1.6 - 0.9, 0, 1) ** 2
add(whistle * amb_gate * 0.004, 0, pan=0.3, send=0.002)
# カメラのヒスノイズ
hiss = hp(noise(D), 4000) * amb_gate
L += hiss * 0.0018; R += hiss * 0.0018

# 不穏なドローン(緊張度カーブで音量が変わる)
TENSION = [(0, .25), (20, .3), (26.4, .3), (27, .6), (33, .45), (40, .55), (45.1, .55), (45.4, .9), (50, .7), (56.4, 1.0),
           (57.0, .08), (58.45, .08), (58.5, 1.2), (62.6, 1.2), (63.2, .25), (64.8, .9), (65.25, 0), (68, 0), (68.5, .35), (71.5, .3), (77, 0)]
tension = np.interp(t, [p[0] for p in TENSION], [p[1] for p in TENSION])
tension = np.convolve(tension, np.ones(SR // 10) / (SR // 10), mode='same')
drone = np.zeros(N)
for f0, a in [(41.2, 1.0), (43.6, 0.8), (61.7, 0.5), (82.4, 0.35), (87.3, 0.3), (123.5, 0.15), (174.6, 0.08)]:
    drone += a * np.sin(2 * np.pi * f0 * t + 0.3 * np.sin(2 * np.pi * 0.07 * t * f0 / 41))
drone = drone / np.max(np.abs(drone))
add(drone * tension * 0.11, 0, send=0.02)
# 高音の金属的なうなり(弓で擦ったような音)
def bowed(sec, f, seed):
    tt_ = tt(sec)
    env = np.sin(np.pi * tt_ / sec) ** 2
    mod = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * tt_)
    x = np.sin(2 * np.pi * f * np.cumsum(mod) / SR + 1.8 * np.sin(2 * np.pi * f * 1.41 * tt_))
    return x * env
add(bowed(4.0, 1320, 1) * 0.012, 29.0, pan=-0.3, send=0.05)
add(bowed(5.5, 1560, 2) * 0.014, 51.0, pan=0.2, send=0.05)
add(bowed(3.0, 1180, 3) * 0.010, 36.5, pan=0.4, send=0.05)
# 遠くの水滴
for i in range(14):
    t0 = 3 + rng.random() * 58
    tt_ = tt(0.08)
    drop = np.sin(2 * np.pi * (1800 + 900 * tt_ / 0.08) * tt_) * np.exp(-tt_ / 0.015)
    add(drop * 0.02, t0, pan=rng.uniform(-0.7, 0.7), send=0.5)

# ---------- 効果音 ----------
# 録画開始のビープ
bt = tt(0.11); add(np.sin(2 * np.pi * 2400 * bt) * np.minimum(1, (0.11 - bt) * 60) * 0.06, 0.12)

# 足音
def footstep(v, seed):
    r = np.random.default_rng(seed)
    run = min(1.0, max(0.0, (v - 1.4) / 1.4))
    tt_ = tt(0.25)
    thump = np.sin(2 * np.pi * (70 + 30 * r.random()) * tt_) * np.exp(-tt_ / (0.03 + 0.02 * run))
    thump += lp(r.standard_normal(len(tt_)), 400) * np.exp(-tt_ / 0.02) * 0.6
    grit = bp(r.standard_normal(len(tt_)), 1800, 7000) * np.exp(-tt_ / 0.05)
    grains = np.zeros(len(tt_))
    for _ in range(r.integers(4, 12)):
        p = r.integers(0, int(0.12 * SR)); grains[p: p + 30] += r.uniform(-1, 1)
    grit = grit * 0.25 + bp(grains, 2000, 9000) * 0.6
    return thump * (0.5 + 0.6 * run) + grit * (0.35 + 0.3 * run)
for i, s in enumerate(ev['steps']):
    v = s['v']
    g = 0.10 + 0.12 * min(1.0, v / 2.5)
    add(footstep(v, i), s['t'], gain=g * rng.uniform(0.8, 1.15), pan=0.12 if i % 2 else -0.12, send=0.25)

# ノック 3 回(廊下の奥)
def knock(seed):
    r = np.random.default_rng(seed)
    tt_ = tt(0.5)
    x = np.zeros(len(tt_))
    for f, a, dcy in [(148, 1, .12), (305, .7, .09), (520, .45, .07), (860, .3, .05), (1310, .15, .03)]:
        x += a * np.sin(2 * np.pi * f * (1 + 0.01 * r.random()) * tt_) * np.exp(-tt_ / dcy)
    x += lp(r.standard_normal(len(tt_)), 3000) * np.exp(-tt_ / 0.006) * 0.8
    return lp(x, 1600)
for k, dt in enumerate([0.0, 0.34, 0.68]):
    add(knock(k), T['knock'] + dt, gain=0.16, pan=0.05, send=0.9)

# 扉が勢いよく閉まる音(背後)
def slam():
    tt_ = tt(1.6)
    boom = np.sin(2 * np.pi * (55 * np.exp(-tt_ / 0.4) + 32) * tt_) * np.exp(-tt_ / 0.35)
    hit = lp(noise(1.6), 2500) * np.exp(-tt_ / 0.08)
    rattle = np.zeros(len(tt_))
    for f in [1130, 1620, 2240, 2950]:
        rattle += np.sin(2 * np.pi * f * tt_) * np.exp(-tt_ / 0.25) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * tt_))
    return boom * 1.0 + hit * 0.8 + rattle * 0.08
add(slam(), T['slam'], gain=0.55, pan=0.25, send=0.8)
# 振り向いた時のマイクの擦れ
sw = tt(0.5); add(bp(noise(0.5), 300, 3000) * np.sin(np.pi * sw / 0.5) ** 2 * 0.05, T['slam'] + 0.1)
add(lp(noise(0.12), 200) * np.exp(-tt(0.12) / 0.03) * 0.25, T['slam'] + 0.2)

# 懐中電灯の明滅(映像と同じ乱数で同期)
f0, f1 = T['flicker']
prev = True
for k in range(int(f0 * 30), int(f1 * 30) + 1):
    on = hash1(k * 977 + 3) > 0.42
    if on != prev:
        c = tt(0.02); add(bp(noise(0.02), 1500, 8000) * np.exp(-c / 0.003) * 0.12, k / 30)
    if on:
        bz = tt(1 / 30)
        add(np.sign(np.sin(2 * np.pi * 120 * bz)) * 0.008 + bp(noise(1 / 30), 2000, 6000) * 0.006, k / 30)
    prev = on
c = tt(0.05); add(bp(noise(0.05), 2500, 9000) * np.exp(-c / 0.006) * 0.15, f1)  # 電球が切れる

# 暗視モード起動
c = tt(0.08); add(np.sin(2 * np.pi * 1900 * c) * 0.05, T['nvOn'] - 0.25)
c = tt(0.08); add(np.sin(2 * np.pi * 2500 * c) * 0.05, T['nvOn'] - 0.12)
c = tt(0.9); add(np.sin(2 * np.pi * (7000 + 1500 * c) * c) * np.exp(-c / 0.35) * 0.008, T['nvOn'])

# 心音(人影を見つけてから)
hb_t = 51.4
while hb_t < 56.4:
    for dt, a in [(0, 1.0), (0.18, 0.7)]:
        c = tt(0.25)
        add(np.sin(2 * np.pi * 48 * c) * np.exp(-c / 0.07) * (1 - np.exp(-c / 0.004)) * a * 0.22, hb_t + dt, send=0.05)
    hb_t += 0.95 - 0.35 * (hb_t - 51.4) / 5

# デジタルノイズ(グリッチ)
def glitch(sec, seed):
    r = np.random.default_rng(seed)
    x = r.standard_normal(int(sec * SR))
    x = np.round(x * 3) / 3                       # ビットクラッシュ
    gate = np.repeat(r.random(int(sec * 30) + 1) > 0.35, SR // 30)[: len(x)]
    buzz = np.sign(np.sin(2 * np.pi * 60 * np.arange(len(x)) / SR)) * 0.5
    return (hp(x, 800) * 0.6 + buzz) * gate
for i, (a, bb) in enumerate([T['glitch1'], T['glitch2'], [T['slam'], T['slam'] + 0.12]]):
    add(glitch(bb - a, 50 + i), a, gain=0.09)

# 静寂の中の息づかい
def breath(sec, rate, seed, amp=1.0):
    tt_ = tt(sec)
    r = np.random.default_rng(seed)
    env = np.maximum(0, np.sin(2 * np.pi * rate * tt_)) ** 1.5 * (0.7 + 0.3 * r.random(len(tt_)))
    return bp(r.standard_normal(len(tt_)), 700, 2600) * env * amp
add(breath(1.4, 0.7, 7) * 0.035, T['glitch1'][1] + 0.05)

# ジャンプスケア
def sting(sec=2.2):
    tt_ = tt(sec)
    x = np.zeros(len(tt_))
    for f in [207.7, 220.0, 311.1, 329.6, 466.2, 622.3, 659.3]:
        ph = 2 * np.pi * f * tt_ * (1 + 0.003 * np.sin(2 * np.pi * 6 * tt_))
        x += signal.sawtooth(ph) * 0.3
    env = np.exp(-tt_ / 0.7) * (1 - np.exp(-tt_ / 0.004))
    screech = np.sin(2 * np.pi * np.cumsum(2900 - 1100 * np.minimum(tt_ / 0.6, 1)) / SR) * np.exp(-tt_ / 0.5)
    screech *= 1 + 0.7 * np.sin(2 * np.pi * 37 * tt_)
    boom = np.sin(2 * np.pi * (60 * np.exp(-tt_ / 0.3) + 28) * tt_) * np.exp(-tt_ / 0.6)
    burst = hp(noise(sec), 500) * np.exp(-tt_ / 0.15)
    return lp(x, 6000) * env * 0.45 + screech * 0.18 + boom * 0.9 + burst * 0.35
add(sting(), T['scare'], gain=0.75, send=0.4)
add(lp(noise(0.3), 300) * np.exp(-tt(0.3) / 0.08) * 0.4, T['scare'] + 0.02)  # カメラを握り直す音

# 逃走: 荒い息・マイクの風切り
r0, r1 = T['run']
add(breath(r1 - r0 + 0.3, 2.6, 11, 1.0) * 0.07, r0 - 0.2)
rum = lp(noise(r1 - r0), 250) * (0.5 + 0.5 * smoothrand(r1 - r0, 8, 12))
add(rum * 0.12, r0)

# 転倒
def fall_sfx():
    tt_ = tt(1.0)
    x = np.sin(2 * np.pi * (70 * np.exp(-tt_ / 0.2) + 35) * tt_) * np.exp(-tt_ / 0.25) + lp(noise(1.0), 1500) * np.exp(-tt_ / 0.06)
    for dt in [0.18, 0.31, 0.39, 0.52]:  # カメラが床を転がる
        s = int(dt * SR); k = tt(0.12)
        clack = bp(noise(0.12), 900, 5000) * np.exp(-k / 0.02)
        x[s: s + len(clack)] += clack[: len(x) - s] * 0.8
    return x
add(fall_sfx(), T['fall'], gain=0.55, send=0.4)
# 倒れたまま: 耳鳴り → 人影に向かって上昇するうなり
c = tt(1.8); add(np.sin(2 * np.pi * 5600 * c) * np.exp(-c / 1.2) * 0.006, T['fall'] + 0.2)
f3a, f3b = T['figure3'][0], T['lunge']
c = tt(f3b - f3a)
riser = sum(np.sin(2 * np.pi * np.cumsum(f * (1 + 0.6 * c / c[-1])) / SR) for f in [180, 190.5, 270, 360.4])
add(riser * (c / c[-1]) ** 2 * 0.06, f3a, send=0.3)
add(sting(1.0) * 0.6, T['lunge'])
add(glitch(T['static'][0] - T['lunge'], 77), T['lunge'], gain=0.12)

# 砂嵐
s0, s1 = T['static']
c = tt(s1 - s0)
k = np.clip(c / 0.3, 0, 1) * (1 - np.clip((c - (s1 - s0 - 0.6)) / 0.6, 0, 1) * 0.85)
st = hp(noise(s1 - s0), 300) * k
crackle = np.zeros(len(c)); idx = rng.integers(0, len(c), 300); crackle[idx] = rng.uniform(-1, 1, 300)
add((st * 0.09 + crackle * 0.3), s0)

# エンディング: 低い鐘のような音
c = tt(5.0)
bell = sum(a * np.sin(2 * np.pi * f * c) * np.exp(-c / d) for f, a, d in [(73.4, 1, 2.5), (146.8, .5, 1.6), (220.9, .3, 1.0), (367.0, .15, .7)])
add(bell * 0.12, T['card'][0] + 0.1, send=0.4)

# ---------- リバーブ(廊下の残響) ----------
def ir(sec, seed):
    r = np.random.default_rng(seed)
    tt_ = tt(sec)
    x = r.standard_normal(len(tt_)) * np.exp(-tt_ / 0.45)
    x = lp(x, 3500)
    x[: int(0.012 * SR)] = 0
    return x / np.sqrt(np.sum(x ** 2))
wetL = signal.fftconvolve(SEND, ir(2.2, 1))[:N]
wetR = signal.fftconvolve(SEND, ir(2.2, 2))[:N]
L += wetL * 0.5; R += wetR * 0.5

# ---------- ナレーション(ダッキング付き) ----------
with wave.open(os.path.join(OUT, 'narration.wav')) as w:
    nar = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
nar = np.pad(nar, (0, max(0, N - len(nar))))[:N]
hop = SR // 20
rms = np.sqrt(np.mean(nar[: N // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms): envl[i] = max(v, (envl[i - 1] if i else 0) * 0.88)
envl = np.pad(np.repeat(envl, hop), (0, N - len(rms) * hop))
duck = 1 - 0.35 * np.clip(envl / 0.05, 0, 1)
L *= duck; R *= duck
nar_wet = signal.fftconvolve(nar, ir(1.2, 3))[:N] * 0.06
L += nar * 0.9 + nar_wet; R += nar * 0.9 + nar_wet

# ---------- 仕上げ ----------
mix = np.stack([L, R], axis=1)
peak = np.max(np.abs(mix))
mix = mix / peak * 1.4
mix = np.tanh(mix) / np.tanh(1.4) * 0.95   # ソフトクリップでピークを丸める
MIX = os.path.join(OUT, 'mix.wav')
with wave.open(MIX, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print('wrote', MIX)

SRC = os.path.join(OUT, 'haunted_hospital_silent.mp4')
DST = os.path.join(OUT, 'haunted_hospital.mp4')
if os.path.exists(SRC):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-shortest', '-movflags', '+faststart', DST], check=True)
    print('wrote', DST)
