# -*- coding: utf-8 -*-
"""解説動画用の明るいアンビエントBGMをプログラムで合成する(外部音源不要・権利フリー)。
Cメジャー / 96BPM。やわらかいパッド + ベース + 左右に振ったアルペジオ + ごく控えめなリズム + 簡易リバーブ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 96
BEAT = 60.0 / BPM
BAR = BEAT * 4

# 8 小節でループするコード進行(MIDI ノート)
PROG = [
    [60, 64, 67, 71],  # Cmaj7
    [57, 60, 64, 67],  # Am7
    [53, 57, 60, 64],  # Fmaj7
    [55, 59, 62, 64],  # G6
    [60, 64, 67, 71],  # Cmaj7
    [52, 55, 59, 62],  # Em7
    [53, 57, 60, 64],  # Fmaj7
    [55, 60, 62, 67],  # Gsus4
]
ROOTS = [36, 33, 29, 31, 36, 28, 29, 31]


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def add(buf, start_s, sig, gain=1.0):
    s = int(start_s * SR)
    e = min(s + len(sig), len(buf))
    if e > s >= 0:
        buf[s:e] += sig[:e - s] * gain


def env_ar(n, a, r):
    env = np.ones(n, dtype=np.float32)
    na, nr = min(int(a * SR), n // 2), min(int(r * SR), n // 2)
    env[:na] = np.linspace(0, 1, na)
    env[n - nr:] = np.linspace(1, 0, nr)
    return env


def pad_note(f, dur, det, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    vib = 1 + 0.0015 * np.sin(2 * np.pi * 0.21 * t + rng.uniform(0, 6.28))
    sig = np.zeros(n, dtype=np.float32)
    for h in range(1, 6):
        sig += (1 / h ** 2.0) * np.sin(2 * np.pi * f * h * (1 + det) * vib * t + rng.uniform(0, 6.28))
    return sig * env_ar(n, 0.7, 0.9)


def pluck(f, dur=1.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.12) + 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t / 0.06)
    a = min(n, 96)
    env = np.exp(-t / 0.28)
    env[:a] *= np.linspace(0, 1, a)
    return (s * env).astype(np.float32)


def bass(f, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
    return (s * env_ar(n, 0.03, 0.25) * np.exp(-t / 1.6)).astype(np.float32)


def kick():
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    f = 46 + 60 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)).astype(np.float32)


def hat(rng):
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = x - np.convolve(x, np.ones(8) / 8, mode='same')  # 高域だけ残す
    return x * np.exp(-t / 0.012)


def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y


def reverb(x, mix, delays):
    wet = sum(comb(x, d, g) for d, g in delays) / len(delays)
    return (1 - mix) * x + mix * wet


def generate(total, seed=11):
    """ステレオ (n, 2) の float32 を返す"""
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)
    nbars = int(np.ceil(total / BAR))
    k, h = kick(), None
    for b in range(nbars):
        t0 = b * BAR
        chord = PROG[b % 8]
        last = b >= nbars - 2
        # パッド(左右でわずかにデチューン)
        for note in chord:
            f = midi(note)
            add(L, t0 - 0.2, pad_note(f, BAR + 0.9, -0.003, rng), 0.11)
            add(R, t0 - 0.2, pad_note(f, BAR + 0.9, +0.003, rng), 0.11)
        # ベース
        if b >= 2:
            bs = bass(midi(ROOTS[b % 8]), BEAT * 1.9)
            for off in (0, 2):
                add(L, t0 + off * BEAT, bs, 0.26)
                add(R, t0 + off * BEAT, bs, 0.26)
        # アルペジオ(8 分音符、左右交互)
        if b >= 1 and not last:
            pat = [0, 1, 2, 3, 2, 1, 2, 3] if b % 2 == 0 else [0, 2, 1, 3, 2, 3, 1, 2]
            for i, pi in enumerate(pat):
                if b < 4 and i % 2:      # 出だしは音数を減らす
                    continue
                p = pluck(midi(chord[pi] + 12 + (12 if (i == 7 and b % 4 == 3) else 0)))
                pan = 0.25 if i % 2 == 0 else 0.75
                g = 0.085 * (0.8 + 0.4 * rng.random())
                add(L, t0 + i * BEAT / 2, p, g * (1 - pan) * 2)
                add(R, t0 + i * BEAT / 2, p, g * pan * 2)
        # 控えめなリズム
        if b >= 4 and not last:
            for off in (0, 2):
                add(L, t0 + off * BEAT, k, 0.22)
                add(R, t0 + off * BEAT, k, 0.22)
            for i in range(8):
                if i % 2 == 1:
                    hh = hat(rng)
                    add(L, t0 + i * BEAT / 2, hh, 0.018)
                    add(R, t0 + i * BEAT / 2, hh, 0.022)
    L = reverb(L, 0.28, ((1553, 0.70), (1877, 0.68), (2251, 0.66), (11003, 0.42)))
    R = reverb(R, 0.28, ((1613, 0.70), (1931, 0.68), (2311, 0.66), (12007, 0.42)))
    out = np.stack([L, R], axis=1)
    fi, fo = int(1.2 * SR), int(3.5 * SR)
    out[:fi] *= np.linspace(0, 1, fi)[:, None]
    out[-fo:] *= np.linspace(1, 0, fo)[:, None]
    out /= np.max(np.abs(out)) or 1
    return (out * 0.9).astype(np.float32)


if __name__ == '__main__':
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    path = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(dur)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', path)
