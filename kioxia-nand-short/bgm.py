# -*- coding: utf-8 -*-
"""テック系の明るいBGMを numpy だけで合成する(外部音源不使用・権利フリー)。
Cメジャー / 118BPM。コード進行 C-G-Am-F。シンセパッド + ベース + 16分のプラック・アルペジオ + キック/ハイハット + 簡易リバーブ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 118
BEAT = 60.0 / BPM
BAR = BEAT * 4

PROG = [[60, 64, 67, 72], [59, 62, 67, 71], [57, 60, 64, 69], [57, 60, 65, 69]]  # C G/B Am F
ROOTS = [36, 43, 45, 41]

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig):
    s = int(start_s * SR)
    if s >= len(buf): return
    e = min(s + len(sig), len(buf)); buf[s:e] += sig[:e - s]

def env(n, a, r):
    e = np.ones(n, dtype=np.float32)
    na, nr = int(a * SR), int(r * SR)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e

def saw(f, n, detune=0.0):
    t = np.arange(n) / SR
    out = np.zeros(n, dtype=np.float32)
    for d in (-detune, 0, detune):
        ph = (t * f * (1 + d)) % 1.0
        out += (2 * ph - 1).astype(np.float32)
    return out / 3

def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x); acc = 0.0
    # 1次IIR(ベクトル化のため scipy 無しでループ。BGM 1本分なら十分速い)
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc; y[i] = acc
    return y

def lp_fast(x, cutoff):
    # FFT ベースのローパス(長い信号用)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)

def pluck(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.25 * np.sign(np.sin(2 * np.pi * f * t)) * 0.4)
    return (x * np.exp(-t * 9)).astype(np.float32)

def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 30)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)).astype(np.float32)

def hat(rng, open_=False):
    n = int((0.18 if open_ else 0.05) * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = x - np.concatenate([[0], x[:-1]])  # 高域強調
    return x * np.exp(-t * (18 if open_ else 70)).astype(np.float32)

def reverb(x, mix=0.25):
    out = x.copy()
    for d, g in ((0.031, .5), (0.047, .45), (0.071, .4), (0.113, .35), (0.167, .3), (0.241, .25)):
        k = int(d * SR); y = np.zeros_like(x); y[k:] = x[:-k] * g; out += y * mix
    return out

def generate(total, seed=3):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    pad = np.zeros(n, np.float32); bass = np.zeros(n, np.float32); arp = np.zeros(n, np.float32); drm = np.zeros(n, np.float32)
    bars = int(np.ceil(total / BAR)) + 1
    for b in range(bars):
        t0 = b * BAR; ch = PROG[b % 4]; root = ROOTS[b % 4]
        m = int(BAR * SR) + int(0.3 * SR)
        p = sum(saw(midi(x), m, 0.004) for x in ch) / 4
        add(pad, t0, p * env(m, 0.25, 0.4))
        for k in range(8):  # 8分ベース
            nn = int(BEAT / 2 * 0.9 * SR)
            add(bass, t0 + k * BEAT / 2, saw(midi(root + (12 if k % 4 == 3 else 0)), nn) * env(nn, 0.005, 0.05))
        pat = [0, 1, 2, 3, 2, 1, 2, 3] * 2
        for k in range(16):  # 16分アルペジオ
            if b == 0 and k < 8: continue
            note = ch[pat[k]] + 12
            add(arp, t0 + k * BEAT / 4, pluck(midi(note), 0.35) * (1.0 if k % 4 == 0 else 0.7))
        intro = b == 0
        for k in range(4):
            if not intro: add(drm, t0 + k * BEAT, kick() * 0.9)
            add(drm, t0 + k * BEAT + BEAT / 2, hat(rng, open_=(k == 3)) * (0.25 if intro else 0.35))
            add(drm, t0 + k * BEAT, hat(rng) * 0.15)
    pad = lp_fast(pad, 1400); bass = lp_fast(bass, 500)
    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    mix = 0.30 * norm(pad) + 0.42 * norm(bass) + 0.30 * norm(reverb(arp, 0.35)) + 0.45 * norm(drm)
    # 頭と尻のフェード
    f = int(1.0 * SR); mix[:f] *= np.linspace(0, 1, f); g = int(2.0 * SR); mix[-g:] *= np.linspace(1, 0, g)
    return (mix / np.max(np.abs(mix)) * 0.9).astype(np.float32)

if __name__ == '__main__':
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 62
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(dur)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out)
