# -*- coding: utf-8 -*-
"""解説動画向けの軽快なBGMを numpy だけで合成する(外部音源不要・権利フリー)。
Cメジャー / 108BPM。マリンバ風のアルペジオ + ベース + やわらかいキック/ハット + パッド。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 108
BEAT = 60.0 / BPM
BAR = BEAT * 4

# 8小節ループ(MIDIノート): C - Am - F - G - C - Em - F - G
PROG = [
    (48, [60, 64, 67, 72]),  # C
    (45, [57, 60, 64, 69]),  # Am
    (41, [57, 60, 65, 69]),  # F
    (43, [59, 62, 67, 71]),  # G
    (48, [60, 64, 67, 72]),  # C
    (40, [59, 64, 67, 71]),  # Em
    (41, [57, 60, 65, 69]),  # F
    (43, [59, 62, 65, 67]),  # G7
]
# 8分音符ごとのアルペジオ音型(コード構成音のインデックス、-1 は休符)
ARP_A = [0, 2, 1, 2, 3, 2, 1, 2]
ARP_B = [0, 1, 2, 3, 2, 3, 1, -1]
# 2小節ごとの短いメロディ(Cメジャーペンタ、(拍位置, MIDI, 長さ[拍]))
MELODY = [
    [(0, 76, 1), (1, 79, 0.5), (1.5, 76, 0.5), (2, 74, 1), (3, 72, 1), (4, 74, 1.5), (5.5, 72, 0.5), (6, 69, 2)],
    [(0, 72, 1), (1, 74, 1), (2, 76, 1.5), (3.5, 79, 0.5), (4, 81, 1), (5, 79, 1), (6, 76, 2)],
    [(0, 79, 1.5), (1.5, 76, 0.5), (2, 74, 1), (3, 76, 1), (4, 72, 1), (5, 69, 1), (6, 67, 2)],
    [(0, 76, 0.5), (0.5, 74, 0.5), (1, 72, 1), (2, 74, 1), (3, 76, 1), (4, 79, 2), (6, 74, 2)],
]

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig):
    s = int(start_s * SR); e = min(s + len(sig), len(buf))
    if e > s and s >= 0: buf[s:e] += sig[:e - s]

def env_ar(n, a, r):
    env = np.ones(n, dtype=np.float32)
    na, nr = max(1, min(int(a * SR), n)), max(1, min(int(r * SR), n))
    env[:na] = np.linspace(0, 1, na); env[n - nr:] *= np.linspace(1, 0, nr)
    return env

def marimba(f, dur=0.9):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.22) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.05)
    return (sig * env_ar(n, 0.003, 0.05)).astype(np.float32)

def bell(f, dur):
    n = int((dur + 0.6) * SR); t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)) * np.exp(-t / (0.25 + dur * 0.35))
    return (sig * env_ar(n, 0.008, 0.2)).astype(np.float32)

def bass(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.1 * np.sin(2 * np.pi * 3 * f * t)
    return (sig * np.exp(-t / 0.5) * env_ar(n, 0.01, 0.06)).astype(np.float32)

def pad(f, dur, rng):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n, dtype=np.float32)
    for det in (-0.003, 0.003):
        for h in (1, 2, 3):
            sig += (1 / h ** 2) * np.sin(2 * np.pi * f * h * (1 + det) * t + rng.uniform(0, 6.28))
    return sig * env_ar(n, 0.6, 0.8)

def kick():
    n = int(0.28 * SR); t = np.arange(n) / SR
    f = 48 + 70 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)).astype(np.float32)

def hat(rng, dur=0.05):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = x - np.convolve(x, np.ones(24) / 24, mode='same')   # 低域を落とす
    return x * np.exp(-t / 0.014)

def clap(rng):
    n = int(0.16 * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = np.convolve(x, np.ones(10) / 10, mode='same') - np.convolve(x, np.ones(80) / 80, mode='same')
    return x * np.exp(-t / 0.045)

def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y

def reverb(x, mix=0.2):
    wet = sum(comb(x, d, g) for d, g in ((1553, 0.66), (1877, 0.64), (2251, 0.62))) / 3
    return (1 - mix) * x + mix * wet

def generate(total, seed=3):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    arp = np.zeros(n, np.float32); mel = np.zeros(n, np.float32); bs = np.zeros(n, np.float32)
    pd = np.zeros(n, np.float32); dr = np.zeros(n, np.float32)
    nbars = int(np.ceil(total / BAR))
    for b in range(nbars):
        t0 = b * BAR; root, chord = PROG[b % 8]
        # パッド
        for m in chord[:3]:
            add(pd, t0, pad(midi(m), BAR + 0.6, rng))
        # アルペジオ(8分)
        pat = ARP_A if (b // 2) % 2 == 0 else ARP_B
        for k, idx in enumerate(pat):
            if idx < 0: continue
            add(arp, t0 + k * BEAT / 2, marimba(midi(chord[idx] + 12)) * (1.0 if k % 2 == 0 else 0.7))
        # ベース: 1拍目・2拍裏・3拍目
        for pos, vel in ((0, 1.0), (1.5, 0.6), (2, 0.9), (3.5, 0.5)):
            add(bs, t0 + pos * BEAT, bass(midi(root - 12 if root > 43 else root), BEAT * 0.9) * vel)
        # ドラム(2小節目から)
        if b >= 2:
            for beat in range(4):
                add(dr, t0 + beat * BEAT, kick() * (1.0 if beat % 2 == 0 else 0.75))
                add(dr, t0 + (beat + 0.5) * BEAT, hat(rng) * 0.5)
                if beat % 2 == 1:
                    add(dr, t0 + beat * BEAT, clap(rng) * 0.55)
        # メロディ(4小節目から、2小節単位)
        if b >= 4 and b % 2 == 0:
            for pos, m, d in MELODY[(b // 2) % 4]:
                add(mel, t0 + pos * BEAT, bell(midi(m), d * BEAT) * 0.9)
    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    mix = 0.50 * reverb(norm(arp), 0.25) + 0.42 * reverb(norm(mel), 0.35) + 0.55 * norm(bs) + 0.22 * norm(pd) + 0.50 * norm(dr)
    mix *= env_ar(len(mix), 0.8, 3.0)
    return (mix / (np.max(np.abs(mix)) + 1e-9) * 0.9).astype(np.float32)

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 80
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
