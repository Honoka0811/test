# -*- coding: utf-8 -*-
"""解説動画向けの軽いBGMをプログラムで合成する(外部音源不要・権利フリー)。
Cメジャー / 104BPM。マリンバ風のアルペジオ + やわらかいパッド + ベース + 軽いパーカッション + 短いメロディ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 104
BEAT = 60.0 / BPM
BAR = BEAT * 4

# 8小節ループ(MIDIノート): C  Am  F  G | C  Am  Dm  G
PROG = [
    [60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62],
    [60, 64, 67], [57, 60, 64], [50, 53, 57], [55, 59, 62],
]
ROOTS = [36, 33, 29, 31, 36, 33, 26, 31]
# メロディ(小節ごとの (拍位置, ノート, 長さ[拍]))。Cメジャー・ペンタトニック中心
MELODY = [
    [(0, 76, 1), (1, 79, 1), (2, 84, 1.5), (3.5, 81, 0.5)],
    [(0, 81, 1.5), (2, 79, 1), (3, 76, 1)],
    [(0, 77, 1), (1, 81, 1), (2, 84, 1.5), (3.5, 81, 0.5)],
    [(0, 79, 2), (2.5, 74, 0.5), (3, 79, 1)],
    [(0, 76, 1), (1, 79, 1), (2, 84, 1), (3, 86, 1)],
    [(0, 88, 1.5), (2, 84, 1), (3, 81, 1)],
    [(0, 77, 1), (1, 81, 1), (2, 86, 1.5), (3.5, 84, 0.5)],
    [(0, 83, 1), (1, 79, 1), (2, 74, 2)],
]

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig):
    s = int(start_s * SR); e = min(s + len(sig), len(buf))
    if s < len(buf) and e > s: buf[s:e] += sig[:e - s]

def env_ar(n, a, r):
    env = np.ones(n, dtype=np.float32)
    na, nr = min(int(a * SR), n), min(int(r * SR), n)
    if na: env[:na] = np.linspace(0, 1, na)
    if nr: env[n - nr:] = np.linspace(1, 0, nr)
    return env

def marimba(f, dur=0.9, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.28) + 0.35 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t / 0.05) \
        + 0.12 * np.sin(2 * np.pi * f * 10 * t) * np.exp(-t / 0.02)
    return (sig * env_ar(n, 0.003, 0.05) * vel).astype(np.float32)

def bell(f, dur, vel=1.0):
    n = int((dur + 0.6) * SR); t = np.arange(n) / SR
    sig = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2 * f * t + 0.3) + 0.15 * np.sin(2 * np.pi * 3 * f * t)) * np.exp(-t / (0.35 + dur * 0.35))
    return (sig * env_ar(n, 0.008, 0.1) * vel).astype(np.float32)

def pad(f, dur, rng):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n, dtype=np.float32)
    for det in (-0.003, 0.003):
        for h in (1, 2, 3):
            sig += (1 / h ** 2) * np.sin(2 * np.pi * f * h * (1 + det) * t + rng.uniform(0, 6.28))
    return sig

def bass(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return (sig * np.exp(-t / 0.5) * env_ar(n, 0.006, 0.06)).astype(np.float32)

def kick():
    n = int(0.3 * SR); t = np.arange(n) / SR
    f = 48 + 70 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.1)).astype(np.float32)

def shaker(rng, dur=0.07, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = x - np.convolve(x, np.ones(8) / 8, mode='same')       # 高域だけ残す
    return x * np.exp(-t / 0.02) * vel

def clap(rng):
    n = int(0.16 * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = np.convolve(x, np.ones(6) / 6, mode='same') - np.convolve(x, np.ones(60) / 60, mode='same')
    return x * np.exp(-t / 0.045)

def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y

def reverb(x, mix=0.2):
    wet = sum(comb(x, d, g) for d, g in ((1487, 0.62), (1777, 0.6), (2141, 0.58))) / 3
    return (1 - mix) * x + mix * wet

def generate(total, seed=11):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    arp = np.zeros(n, np.float32); pd = np.zeros(n, np.float32); bs = np.zeros(n, np.float32)
    dr = np.zeros(n, np.float32); mel = np.zeros(n, np.float32)
    nbars = int(np.ceil(total / BAR))
    for b in range(nbars):
        t0 = b * BAR; chord = PROG[b % 8]; root = ROOTS[b % 8]
        full = b >= 2                       # 最初の2小節はアルペジオとパッドだけ
        # パッド
        sig = sum(pad(midi(m), BAR + 0.5, rng) for m in chord)
        add(pd, t0, sig * env_ar(len(sig), 0.5, 0.5))
        # アルペジオ(8分音符)
        pat = [0, 1, 2, 1, 0, 2, 1, 2]
        for k in range(8):
            m = chord[pat[k]] + (12 if k in (2, 5) else 0)
            add(arp, t0 + k * BEAT / 2, marimba(midi(m), vel=0.95 if k % 2 == 0 else 0.6))
        if full:
            # ベース: 1拍目と3拍目、2拍裏に軽く
            add(bs, t0, bass(midi(root), BEAT * 1.4)); add(bs, t0 + 2 * BEAT, bass(midi(root), BEAT * 1.2))
            add(bs, t0 + 1.5 * BEAT, bass(midi(root + 7), BEAT * 0.4) * 0.5)
            # ドラム
            add(dr, t0, kick()); add(dr, t0 + 2 * BEAT, kick() * 0.85)
            add(dr, t0 + BEAT, clap(rng) * 0.35); add(dr, t0 + 3 * BEAT, clap(rng) * 0.4)
            for k in range(8):
                add(dr, t0 + k * BEAT / 2, shaker(rng, vel=0.22 if k % 2 else 0.12))
        # メロディ: 4小節演奏して4小節休む(ナレーションの邪魔をしない)
        if b >= 4 and (b // 4) % 2 == 1:
            for beat, note, length in MELODY[b % 8]:
                add(mel, t0 + beat * BEAT, bell(midi(note), length * BEAT, 0.8))
    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    mix = 0.5 * norm(arp) + 0.2 * norm(pd) + 0.5 * norm(bs) + 0.4 * norm(dr) + 0.32 * reverb(norm(mel), 0.35)
    mix = reverb(mix, 0.12)
    mix *= env_ar(len(mix), 0.6, 3.0)       # 最後 3 秒でフェードアウト
    return (mix / (np.max(np.abs(mix)) + 1e-9) * 0.9).astype(np.float32)

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 96.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
