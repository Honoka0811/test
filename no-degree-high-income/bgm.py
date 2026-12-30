# -*- coding: utf-8 -*-
"""明るいポップ調のBGMと効果音を numpy だけで合成する(外部音源不要・権利フリー)。
Cメジャー / 132BPM。進行は F–G–Em–Am / F–G–C–C の8小節ループ。
キック+クラップ+ハイハット、ベース、裏打ちのコード、マリンバ風のメロディ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 132
BEAT = 60.0 / BPM
BAR = BEAT * 4
E8 = BEAT / 2

CHORDS = [  # (ベースのルート, 和音)
    (41, [65, 69, 72]),  # F
    (43, [67, 71, 74]),  # G
    (40, [64, 67, 71]),  # Em
    (45, [69, 72, 76]),  # Am
    (41, [65, 69, 72]),  # F
    (43, [67, 71, 74]),  # G
    (36, [64, 67, 72]),  # C
    (36, [64, 67, 72]),  # C
]
MELODY = [  # 8分音符×8(None は休符)
    [69, None, 72, 69, None, 67, 69, None],
    [71, None, 74, 71, None, 67, None, 74],
    [76, None, 74, 71, None, 67, 71, None],
    [72, None, None, 69, None, 72, 76, None],
    [69, None, 72, 77, None, 76, 72, None],
    [74, None, 71, 74, None, 79, None, 74],
    [76, None, 79, 76, None, 72, 74, 76],
    [72, None, None, None, 67, None, 72, None],
]


def midi(n): return 440.0 * 2 ** ((n - 69) / 12)


def add(buf, start_s, sig, gain=1.0):
    s = int(start_s * SR)
    if s >= len(buf) or s < 0: return
    e = min(s + len(sig), len(buf))
    buf[s:e] += sig[:e - s] * gain


def tt(dur): return np.arange(int(dur * SR)) / SR


def kick():
    t = tt(0.28)
    f = 48 + 110 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)).astype(np.float32)


def noise(dur, rng): return rng.standard_normal(int(dur * SR)).astype(np.float32)


def clap(rng):
    t = tt(0.2)
    n = np.diff(noise(0.2, rng), prepend=0)                 # 高域寄り
    n = np.convolve(n, np.ones(6) / 6, mode='same')
    env = np.exp(-t / 0.05) + 0.6 * np.exp(-np.abs(t - 0.012) / 0.004) + 0.5 * np.exp(-np.abs(t - 0.024) / 0.004)
    return (n * env * 0.5 + 0.25 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04)).astype(np.float32)


def hat(rng, dur=0.05):
    t = tt(dur)
    n = np.diff(np.diff(noise(dur, rng), prepend=0), prepend=0)
    return (n * np.exp(-t / (dur / 3)) * 0.25).astype(np.float32)


def bass(f, dur):
    t = tt(dur)
    sig = sum(np.sin(2 * np.pi * f * h * t) / h for h in range(1, 6))
    return (sig * np.exp(-t / 0.16) * np.minimum(1, t / 0.004)).astype(np.float32)


def stab(notes, dur=0.2):
    t = tt(dur)
    sig = np.zeros(len(t), dtype=np.float32)
    for m in notes:
        f = midi(m)
        for det in (0.997, 1.003):
            sig += sum(np.sin(2 * np.pi * f * det * h * t) / h for h in (1, 3, 5))
    return (sig * np.exp(-t / 0.07) * np.minimum(1, t / 0.003)).astype(np.float32)


def bell(f, dur=0.55):
    t = tt(dur)
    sig = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.08) \
        + 0.2 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.03)
    return (sig * np.exp(-t / 0.18) * np.minimum(1, t / 0.002)).astype(np.float32)


def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y


def reverb(x, mix=0.2):
    wet = sum(comb(x, d, g) for d, g in ((1553, 0.6), (1877, 0.58), (2251, 0.55))) / 3
    return (1 - mix) * x + mix * wet


def norm(x): return x / (np.max(np.abs(x)) + 1e-9)


def generate(total, seed=5):
    """total 秒ぶんのBGM(モノラル float32, ピーク 0.9)"""
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    drums = np.zeros(n, np.float32); low = np.zeros(n, np.float32)
    chords = np.zeros(n, np.float32); lead = np.zeros(n, np.float32)
    K, C, H = kick(), clap(rng), hat(rng)
    for b in range(int(np.ceil(total / BAR))):
        t0 = b * BAR
        root, chord = CHORDS[b % 8]
        full = b >= 2                      # 最初の2小節はドラム控えめ
        for q in range(4):
            add(drums, t0 + q * BEAT, K, 1.0 if full else 0.0)
            if q % 2 == 1: add(drums, t0 + q * BEAT, C, 0.8 if full else 0.35)
        for e in range(8):
            add(drums, t0 + e * E8, H, 0.9 if e % 2 else 0.45)
            add(low, t0 + e * E8, bass(midi(root + (12 if e % 4 == 3 else 0)), E8 * 0.95), 1.0 if full else 0.6)
            if e % 2 == 1: add(chords, t0 + e * E8, stab(chord))
            m = MELODY[b % 8][e]
            if m is not None: add(lead, t0 + e * E8, bell(midi(m)), 1.0)
        if b % 8 == 7:                     # ループ終わりのフィル
            for k in range(4): add(drums, t0 + 3 * BEAT + k * BEAT / 4, C, 0.35 + 0.12 * k)
    mix = 0.9 * norm(drums) + 0.55 * norm(low) + 0.32 * norm(chords) + 0.5 * reverb(norm(lead), 0.3)
    mix = np.tanh(mix * 1.2)
    return (norm(mix) * 0.9).astype(np.float32)


# ---------- 効果音 ----------
def sfx_hit(rng):
    """順位が出るときの「ドン!」"""
    t = tt(0.6)
    f = 42 + 90 * np.exp(-t / 0.05)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.2)
    click = np.convolve(noise(0.6, rng), np.ones(24) / 24, mode='same') * np.exp(-t / 0.03)
    return norm(boom + 0.5 * click).astype(np.float32)


def sfx_whoosh(rng, dur=0.3):
    """直前の「シュッ」"""
    t = tt(dur)
    n = np.diff(noise(dur, rng), prepend=0)
    k = 40
    n = np.convolve(n, np.ones(k) / k, mode='same')
    return (norm(n) * (t / dur) ** 2.5).astype(np.float32)


def sfx_pop():
    """年収が出るときの「ピコン」"""
    out = np.zeros(int(0.32 * SR), np.float32)
    for i, m in enumerate((84, 91)):
        add(out, i * 0.085, bell(midi(m), 0.22))
    return norm(out)


def sfx_roll(dur, rng):
    """ドラムロール(だんだん強く)"""
    out = np.zeros(int(dur * SR), np.float32)
    t = 0.0
    while t < dur - 0.03:
        g = 0.25 + 0.75 * (t / dur) ** 1.5
        tk = tt(0.06)
        hitn = np.convolve(noise(0.06, rng), np.ones(8) / 8, mode='same') * np.exp(-tk / 0.018) \
            + 0.4 * np.sin(2 * np.pi * 200 * tk) * np.exp(-tk / 0.02)
        add(out, t, hitn.astype(np.float32), g)
        t += 0.042
    return norm(out)


def sfx_fanfare(rng):
    """1位発表の「ジャーン!」: クラッシュ + 上昇アルペジオ + 和音"""
    out = np.zeros(int(2.2 * SR), np.float32)
    t = tt(2.0)
    crash = np.diff(noise(2.0, rng), prepend=0) * np.exp(-t / 0.5)
    add(out, 0, norm(crash).astype(np.float32), 0.55)
    add(out, 0, sfx_hit(rng), 0.9)
    for i, m in enumerate((72, 76, 79, 84)):
        add(out, i * 0.07, bell(midi(m), 1.2), 0.5)
    for m in (60, 64, 67, 72):
        f = midi(m); tl = tt(1.4)
        brass = sum(np.sin(2 * np.pi * f * h * tl) / h for h in range(1, 7)) * np.exp(-tl / 0.6) * np.minimum(1, tl / 0.02)
        add(out, 0.0, brass.astype(np.float32), 0.12)
    return norm(out)


if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 30
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
