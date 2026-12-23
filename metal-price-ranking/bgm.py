# -*- coding: utf-8 -*-
"""ランキング動画用の明るいBGMと効果音を numpy だけで合成する(外部音源なし・権利フリー)。
Fメジャー / 124BPM。キック・スネア・ハイハット + ベース + 裏打ちコード + マリンバ風のメロディ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 124
BEAT = 60.0 / BPM
BAR = BEAT * 4

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig, gain=1.0):
    s = int(round(start_s * SR))
    if s >= len(buf) or s < 0: return
    e = min(s + len(sig), len(buf))
    buf[s:e] += sig[:e - s] * gain

def fft_filter(x, lo=None, hi=None):
    """FFT による簡易バンドパス(なだらかな肩つき)"""
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if lo: g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-6)) ** 4)
    if hi: g *= 1 / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x)).astype(np.float32)

# ---------- 楽器 ----------
def kick():
    n = int(0.22 * SR); t = np.arange(n) / SR
    f = 48 + 110 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)).astype(np.float32)

def snare(rng, dur=0.16):
    n = int(dur * SR); t = np.arange(n) / SR
    noise = fft_filter(rng.standard_normal(n).astype(np.float32), 900, 7000)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05)
    return ((noise * 0.8 + tone * 0.5) * np.exp(-t / 0.055)).astype(np.float32)

def hat(rng, dur=0.05):
    n = int(dur * SR); t = np.arange(n) / SR
    return (fft_filter(rng.standard_normal(n).astype(np.float32), 7000) * np.exp(-t / 0.018)).astype(np.float32)

def bass(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = sum(np.sin(2 * np.pi * f * h * t) / h ** 1.3 for h in (1, 2, 3, 4))
    env = np.minimum(1, t / 0.006) * np.exp(-t / (dur * 0.9))
    return (sig * env).astype(np.float32)

def stab(freqs, dur=0.22):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n, dtype=np.float32)
    for f in freqs:
        for h, a in ((1, 1.0), (2, 0.35), (3, 0.2), (5, 0.06)):
            sig += a * np.sin(2 * np.pi * f * h * t)
    env = np.minimum(1, t / 0.004) * np.exp(-t / 0.07)
    return (sig * env / len(freqs)).astype(np.float32)

def marimba(f, dur=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.16) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.035)
    return (sig * np.minimum(1, t / 0.002)).astype(np.float32)

def bell(f, dur=1.2):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d)
              for r, a, d in ((1, 1, 0.5), (2.76, 0.45, 0.25), (5.4, 0.25, 0.12), (8.9, 0.12, 0.06)))
    return (sig * np.minimum(1, t / 0.002)).astype(np.float32)

def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y

def reverb(x, mix=0.18):
    wet = sum(comb(x, d, g) for d, g in ((1553, 0.62), (1877, 0.60), (2251, 0.58))) / 3
    return (1 - mix) * x + mix * wet

# ---------- 曲 ----------
# 王道進行 (IV-V-iii-vi / IV-V-I-I) を 8 小節でループ。 (ルート, コード構成音)
PROG = [
    (46, [58, 62, 65]),  # Bb
    (48, [60, 64, 67]),  # C
    (45, [57, 60, 64]),  # Am
    (50, [57, 62, 65]),  # Dm
    (46, [58, 62, 65]),  # Bb
    (48, [60, 64, 67]),  # C
    (41, [60, 65, 69]),  # F
    (41, [60, 65, 69]),  # F
]
# メロディ(Fメジャーペンタ)。1小節 = 8分音符×8、0 は休符
MELODY = [
    [77, 0, 74, 77, 0, 74, 72, 0],
    [76, 0, 72, 76, 0, 79, 76, 0],
    [72, 0, 69, 72, 0, 76, 72, 0],
    [74, 0, 69, 74, 0, 77, 74, 0],
    [77, 0, 74, 77, 0, 81, 79, 0],
    [79, 0, 76, 79, 0, 84, 79, 0],
    [81, 0, 77, 72, 0, 77, 81, 0],
    [77, 0, 0, 0, 0, 0, 0, 0],
]

def generate(total, seed=11):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    drums = np.zeros(n, dtype=np.float32); low = np.zeros(n, dtype=np.float32)
    chords = np.zeros(n, dtype=np.float32); lead = np.zeros(n, dtype=np.float32)
    k, sn = kick(), snare(rng)
    nbars = int(np.ceil(total / BAR))
    for b in range(nbars):
        t0 = b * BAR
        root, ch = PROG[b % 8]
        sect = (b // 8) % 3            # 8小節ごとに編成を変えて単調さを避ける
        fill = (b % 8 == 7)
        for q in range(4):
            add(drums, t0 + q * BEAT, k, 0.9)
            if q in (1, 3): add(drums, t0 + q * BEAT, sn, 0.5)
        for e in range(8):
            add(drums, t0 + e * BEAT / 2, hat(rng), 0.22 if e % 2 else 0.12)
            if b >= 2:
                add(low, t0 + e * BEAT / 2, bass(midi(root - 12 if e % 4 != 3 else root), BEAT / 2 * 0.9), 0.55)
            if e % 2 == 1:
                add(chords, t0 + e * BEAT / 2, stab([midi(x) for x in ch]), 0.5)
            m = MELODY[b % 8][e]
            if m and (sect != 1 or b < 2):   # 中間セクションはメロディを休ませる
                add(lead, t0 + e * BEAT / 2, marimba(midi(m)), 0.5)
        if sect == 1:                         # メロディの代わりに軽いアルペジオ
            for e in range(8):
                add(lead, t0 + e * BEAT / 2, marimba(midi(ch[e % 3] + 12), 0.3), 0.28)
        if fill:
            for i in range(4):
                add(drums, t0 + 3 * BEAT + i * BEAT / 4, sn, 0.3 + 0.08 * i)
    mix = drums * 0.8 + fft_filter(low, None, 900) * 0.9 + reverb(chords, 0.2) * 0.55 + reverb(lead, 0.25) * 0.75
    f = int(0.4 * SR); mix[:f] *= np.linspace(0, 1, f)
    f = int(2.0 * SR); mix[-f:] *= np.linspace(1, 0, f)
    return (mix / (np.max(np.abs(mix)) + 1e-9) * 0.9).astype(np.float32)

# ---------- 効果音 ----------
def sfx_ding(top=False):
    """順位が切り替わるときの「ピコン」"""
    notes = (84, 89) if not top else (84, 89, 93)
    n = int(1.3 * SR); out = np.zeros(n, dtype=np.float32)
    for i, m in enumerate(notes):
        add(out, i * 0.075, bell(midi(m), 1.0), 0.6)
    return out

def sfx_whoosh(rng, dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    # 周波数が上がっていくように、短い区間ごとに帯域を変える
    out = np.zeros(n, dtype=np.float32); seg = n // 8
    for i in range(8):
        s = slice(i * seg, (i + 1) * seg if i < 7 else n)
        out[s] = fft_filter(x, 500 + 600 * i, 2500 + 1200 * i)[s]
    return out * np.sin(np.pi * t / dur) ** 2 * 0.6

def sfx_drumroll(rng, dur=1.3):
    n = int(dur * SR); out = np.zeros(n, dtype=np.float32)
    t = 0.0
    while t < dur - 0.05:
        add(out, t, snare(rng, 0.07), 0.25 + 0.6 * (t / dur) ** 1.5)
        t += 0.042
    return out

def sfx_fanfare(rng):
    """1位発表の「ジャーン」: シンバル + Fメジャーの和音"""
    n = int(2.2 * SR); t = np.arange(n) / SR
    cym = fft_filter(rng.standard_normal(n).astype(np.float32), 5000) * np.exp(-t / 0.55) * 0.5
    chord = np.zeros(n, dtype=np.float32)
    for m in (53, 60, 65, 69, 72, 77):
        f = midi(m)
        chord += sum(np.sin(2 * np.pi * f * h * t) / h ** 1.2 for h in (1, 2, 3, 4, 5)).astype(np.float32)
    chord *= np.minimum(1, t / 0.005) * np.exp(-t / 0.7) / 6
    out = cym + chord * 0.8
    add(out, 0, kick(), 1.0)
    return reverb(out.astype(np.float32), 0.25)

def sfx_coin():
    """価格が出るときの「チャリン」"""
    n = int(0.6 * SR); out = np.zeros(n, dtype=np.float32)
    add(out, 0.0, bell(midi(96), 0.35), 0.5); add(out, 0.06, bell(midi(100), 0.5), 0.5)
    return out

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 30
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out)
