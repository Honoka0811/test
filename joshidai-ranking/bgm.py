# -*- coding: utf-8 -*-
"""明るいポップ調の BGM と効果音をプログラムで合成する(外部音源不要・権利フリー)。
C メジャー / 116BPM。エレピ風コード + マリンバ風アルペジオ + ベース + 軽いキック・クラップ・ハット。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 116
BEAT = 60.0 / BPM
BAR = BEAT * 4

# 8 小節ループ: F - G - Em - Am - Dm - G - C - C(王道進行 + 解決)
PROG = [
    (41, [65, 69, 72, 76]),  # Fmaj7
    (43, [67, 71, 74, 79]),  # G
    (40, [64, 67, 71, 74]),  # Em7
    (45, [64, 69, 72, 76]),  # Am
    (38, [65, 69, 72, 74]),  # Dm7
    (43, [65, 67, 71, 74]),  # G7
    (36, [64, 67, 72, 76]),  # C
    (36, [64, 67, 72, 79]),  # C
]

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig, gain=1.0):
    s = int(start_s * SR)
    if s >= len(buf) or s < 0: return
    e = min(s + len(sig), len(buf))
    buf[s:e] += sig[:e - s] * gain

def _t(dur): return np.arange(int(dur * SR)) / SR

def epiano(f, dur=0.9):
    t = _t(dur)
    x = np.sin(2 * np.pi * f * t + 0.6 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t / 0.25))   # 軽い FM でエレピ風
    x += 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.12)
    env = np.minimum(t / 0.004, 1) * np.exp(-t / 0.38)
    return (x * env).astype(np.float32)

def marimba(f, dur=0.5):
    t = _t(dur)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.03)
    return (x * np.minimum(t / 0.002, 1) * np.exp(-t / 0.10)).astype(np.float32)

def bass(f, dur=0.42):
    t = _t(dur)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.1 * np.sin(2 * np.pi * 3 * f * t)
    env = np.minimum(t / 0.006, 1) * np.exp(-t / 0.3) * np.minimum((dur - t) / 0.03, 1)
    return (x * env).astype(np.float32)

def kick(dur=0.22):
    t = _t(dur)
    f = 48 + 90 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)).astype(np.float32)

def _highpass(x, k):
    return x - np.convolve(x, np.ones(k) / k, mode='same')

def clap(rng, dur=0.12):
    t = _t(dur)
    n = _highpass(rng.standard_normal(len(t)), 24)
    n = np.convolve(n, np.ones(6) / 6, mode='same')
    return (n * np.exp(-t / 0.035)).astype(np.float32)

def hat(rng, dur=0.05):
    t = _t(dur)
    return (_highpass(rng.standard_normal(len(t)), 6) * np.exp(-t / 0.012)).astype(np.float32)

def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y

def reverb(x, mix=0.2):
    wet = sum(comb(x, d, g) for d, g in ((1553, 0.62), (1877, 0.60), (2251, 0.58), (2903, 0.55))) / 4
    return (1 - mix) * x + mix * wet

def _norm(x): return x / (np.max(np.abs(x)) + 1e-9)

def generate(total, seed=3):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    keys = np.zeros(n, np.float32); arp = np.zeros(n, np.float32); low = np.zeros(n, np.float32); drums = np.zeros(n, np.float32)
    ARP = [0, 2, 1, 3, 2, 1, 3, 2]                         # コードトーンの 8 分アルペジオ
    for b in range(int(np.ceil(total / BAR))):
        t0 = b * BAR; root, chord = PROG[b % 8]
        # エレピ: 1 拍目と 2 拍裏(シンコペーション)、4 拍目に軽く
        for beat, g in ((0, 1.0), (1.5, 0.8), (3, 0.55)):
            for m in chord: add(keys, t0 + beat * BEAT, epiano(midi(m - 12)), g)
        # マリンバ: 8 分のアルペジオを間引いて軽く。最初の 1 小節は休み
        if b >= 1:
            for k in (0, 2, 3, 5, 6) if b % 2 else (0, 1, 3, 4, 6):
                add(arp, t0 + k * BEAT / 2, marimba(midi(chord[ARP[k]] + 12)), 0.7 if k % 2 else 1.0)
        # ベース: 1 拍目・2 拍裏・3 拍目・4 拍裏
        for beat, off in ((0, 0), (1.5, 0), (2, 0), (3.5, 7 if b % 2 else 0)):
            add(low, t0 + beat * BEAT, bass(midi(root + off)))
        # ドラム(2 小節目から)
        if b >= 1:
            add(drums, t0, kick(), 1.0); add(drums, t0 + 2 * BEAT, kick(), 0.9); add(drums, t0 + 2.5 * BEAT, kick(), 0.5)
            add(drums, t0 + BEAT, clap(rng), 0.5); add(drums, t0 + 3 * BEAT, clap(rng), 0.55)
            for k in range(8): add(drums, t0 + k * BEAT / 2, hat(rng), 0.16 if k % 2 else 0.08)
    mix = 0.6 * _norm(keys) + 0.17 * reverb(_norm(arp), 0.15) + 0.42 * _norm(low) + 0.4 * _norm(drums)
    mix = reverb(mix, 0.12)
    env = np.ones(n, np.float32)
    fi, fo = int(0.4 * SR), int(min(2.2, total / 4) * SR)
    env[:fi] = np.linspace(0, 1, fi); env[n - fo:] = np.linspace(1, 0, fo) ** 1.5
    return (_norm(mix * env) * 0.9).astype(np.float32)

# ---------- 効果音 ----------
def ding(note, dur=0.9):
    """順位発表のベル"""
    f = midi(note); t = _t(dur)
    x = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t / 0.12) + 0.2 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t / 0.05)
    return (x * np.minimum(t / 0.002, 1) * np.exp(-t / 0.22)).astype(np.float32)

def whoosh(rng, dur=0.3):
    """シーン切り替えの風切り音(弱め)"""
    t = _t(dur)
    n = rng.standard_normal(len(t))
    n = np.convolve(n, np.ones(40) / 40, mode='same') * 4
    return (n * np.sin(np.pi * t / dur) ** 2).astype(np.float32)

def fanfare():
    """第 1 位: 上行アルペジオ + 和音"""
    out = np.zeros(int(1.8 * SR), np.float32)
    for i, m in enumerate((72, 76, 79, 84)):
        add(out, i * 0.075, ding(m, 1.3), 0.8)
    for m in (84, 88, 91):
        add(out, 0.32, ding(m, 1.4), 0.5)
    return out

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
