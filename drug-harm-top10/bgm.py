# -*- coding: utf-8 -*-
"""カウントダウン用のBGMと効果音を numpy だけで合成する(外部音源不要・権利フリー)。
Aマイナー / 112BPM。ベースの8分刻み + キック + パッド。1位発表の直前で一度止め、
ライザー → インパクトで再開する。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 112
BEAT = 60.0 / BPM
BAR = BEAT * 4
# Am - F - C - G(ルートと三和音、MIDIノート)
PROG = [(45, [57, 60, 64]), (41, [53, 57, 60]), (48, [55, 60, 64]), (43, [55, 59, 62])]


def midi(n): return 440.0 * 2 ** ((n - 69) / 12)


def add(buf, start_s, sig, gain=1.0):
    s = int(start_s * SR)
    if s < 0: sig = sig[-s:]; s = 0
    e = min(s + len(sig), len(buf))
    if e > s: buf[s:e] += gain * sig[:e - s]


def env_ar(n, a, r):
    env = np.ones(n, dtype=np.float32)
    na, nr = min(int(a * SR), n // 2), min(int(r * SR), n // 2)
    if na: env[:na] = np.linspace(0, 1, na)
    if nr: env[n - nr:] = np.linspace(1, 0, nr)
    return env


def bass(f, dur=0.22):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2 * f * t) + 0.2 * np.sin(2 * np.pi * 3 * f * t)
    return (sig * np.exp(-t / 0.09) * env_ar(n, 0.004, 0.02)).astype(np.float32)


def kick(dur=0.32):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 42 + 90 * np.exp(-t / 0.035)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)).astype(np.float32)


def hat(rng, dur=0.05):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = x - np.convolve(x, np.ones(8) / 8, mode='same')  # 簡易ハイパス
    return x * np.exp(-t / 0.012)


def pad(freqs, dur, rng):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n, dtype=np.float32)
    for f in freqs:
        for det in (-0.003, 0.003):
            for h in (1, 2, 3):
                sig += (1 / h ** 2) * np.sin(2 * np.pi * f * h * (1 + det) * t + rng.uniform(0, 6.28))
    return sig * env_ar(n, 0.5, 0.6)


def blip(step):
    """順位が上がるたびに少しずつ高くなる短い合図音"""
    n = int(0.16 * SR); t = np.arange(n) / SR
    f = midi(69 + step) * (1 + 0.5 * np.clip(t / 0.05, 0, 1) * 0)
    sig = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)
    return (sig * np.exp(-t / 0.05) * env_ar(n, 0.003, 0.02)).astype(np.float32)


def riser(dur, rng):
    """ノイズ + 上昇するサイン + 加速するスネア風ロール"""
    n = int(dur * SR); t = np.arange(n) / SR; p = t / dur
    noise = rng.standard_normal(n).astype(np.float32)
    k = 64
    noise = noise - np.convolve(noise, np.ones(k) / k, mode='same')
    tone = np.sin(2 * np.pi * np.cumsum(180 * 2 ** (2.2 * p)) / SR)
    sig = (0.5 * noise + 0.5 * tone) * p ** 2
    tt = 0.0; gap = 0.16
    while tt < dur - 0.03:
        m = int(0.05 * SR); u = np.arange(m) / SR
        hit = rng.standard_normal(m).astype(np.float32) * np.exp(-u / 0.015)
        add(sig, tt, hit, 0.5 * (0.3 + 0.7 * tt / dur))
        gap = max(0.035, gap * 0.9); tt += gap
    return sig.astype(np.float32)


def impact(rng, dur=2.2):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 38 + 70 * np.exp(-t / 0.06)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.5)
    crash = rng.standard_normal(n).astype(np.float32)
    crash = crash - np.convolve(crash, np.ones(16) / 16, mode='same')
    chord = sum(np.sin(2 * np.pi * midi(m) * t) for m in (57, 64, 69, 72)) / 4 * np.exp(-t / 0.9)
    return (boom + 0.35 * crash * np.exp(-t / 0.35) + 0.5 * chord).astype(np.float32)


def generate(total, t_ranks=0.0, t_break=None, t_reveal=None, rank_times=(), seed=11):
    """total 秒のBGMを返す。
    t_ranks: ランキング開始(ここからリズムが入る) / t_break: 1位発表前にBGMを止める時刻 /
    t_reveal: 1位発表の時刻 / rank_times: 各順位の表示時刻(合図音を入れる)"""
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    music = np.zeros(n, dtype=np.float32)   # リズム隊(ブレイクで止まる)
    padb = np.zeros(n, dtype=np.float32)
    fx = np.zeros(n, dtype=np.float32)

    def groove(t_from, t_to, full_from):
        b = 0
        while t_from + b * BAR < t_to:
            t0 = t_from + b * BAR; root, chord = PROG[b % 4]
            add(padb, t0, pad([midi(m) for m in chord], BAR + 0.5, rng), 0.5)
            full = t0 >= full_from - 1e-6
            for k in range(8):
                tk = t0 + k * BEAT / 2
                if tk >= t_to: break
                add(music, tk, bass(midi(root - 12 if k % 4 else root - 24)), 0.9 if full else 0.5)
                if full and k % 2 == 0: add(music, tk, kick(), 1.0)
                if full and k % 2 == 1: add(music, tk, hat(rng), 0.16)
            b += 1

    end1 = t_break if t_break is not None else total
    groove(0.0, end1, t_ranks)
    if t_break is not None and t_reveal is not None:
        # ブレイク: リズムを 0.15 秒で切り、ライザーで 1 位の発表へつなぐ
        s = int(t_break * SR); f = int(0.15 * SR)
        for buf in (music, padb):
            buf[s:s + f] *= np.linspace(1, 0, f); buf[s + f:] = 0
        add(fx, t_break, riser(t_reveal - t_break, rng), 1.0)
        add(fx, t_reveal, impact(rng), 1.0)
        groove(t_reveal, total, t_reveal)
    for i, t in enumerate(rank_times):
        add(fx, t, blip(i), 0.35)

    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    mix = 0.75 * norm(music) + 0.3 * norm(padb) + 0.8 * norm(fx)
    mix *= env_ar(len(mix), 0.6, 2.5)
    return (mix / (np.max(np.abs(mix)) + 1e-9) * 0.9).astype(np.float32)


if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 58.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total, t_ranks=7.0, t_break=40.0, t_reveal=42.0)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
