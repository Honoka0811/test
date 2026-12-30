# -*- coding: utf-8 -*-
"""明るいポップ調の BGM を numpy だけで合成する(外部音源なし・権利表記不要)。
120 BPM / C メジャー。コード進行 C–G–Am–F。キック・クラップ・ハイハット、ベース、プラック(アルペジオ)、ベル(メロディ)、パッド。
hits に渡した時刻(シーンの頭)にはライザー+シンバル風のアクセントを入れる。
使い方: python3 bgm.py <秒数> <出力wav>"""
import sys, wave
import numpy as np

SR = 48000
BPM = 120.0
BEAT = 60.0 / BPM

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def lowpass(x, cutoff):
    # 指数移動平均(1次ローパス)を畳み込みで近似
    a = np.exp(-2 * np.pi * cutoff / SR)
    k = (1 - a) * a ** np.arange(int(min(SR * 0.05, 6 / (1 - a))))
    return np.convolve(x, k)[:len(x)]

def add(buf, x, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    if i >= buf.shape[1] or i < 0: return
    n = min(len(x), buf.shape[1] - i)
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[0, i:i + n] += x[:n] * gain * l; buf[1, i:i + n] += x[:n] * gain * r

def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1.0) * np.exp(-np.maximum(t - a, 0) / d)

def kick():
    n = int(0.28 * SR); t = np.arange(n) / SR
    f = 48 + 110 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)

def clap(rng):
    n = int(0.18 * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n); x = x - lowpass(x, 900)
    e = sum(np.exp(-np.maximum(t - d, 0) / 0.035) * (t >= d) for d in (0, 0.011, 0.023))
    return lowpass(x, 6000) * e * 0.5

def hat(rng, open_=False):
    n = int((0.16 if open_ else 0.045) * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n); x = x - lowpass(x, 6000)
    return x * np.exp(-t / (0.06 if open_ else 0.012))

def pluck(f, dur=0.32):
    n = int(dur * SR); t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.3 * np.exp(-t * (3 + 2.5 * k)) for k in range(1, 7))
    return x * np.minimum(t / 0.004, 1)

def bell(f, dur=0.9):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 6) + 0.2 * np.sin(2 * np.pi * f * 4.02 * t) * np.exp(-t * 12)
    return x * np.minimum(t / 0.003, 1) * np.exp(-t * 4.5)

def bass(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return x * np.minimum(t / 0.006, 1) * np.exp(-t / 0.22) * np.minimum((dur - t) / 0.02, 1)

def pad(freqs, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * (1 + d) * t + p) for f in freqs for d, p in ((-0.003, 0), (0.003, 1.3)))
    x += 0.3 * sum(np.sin(2 * np.pi * 2 * f * t) for f in freqs)
    return x / len(freqs) * np.minimum(t / 0.25, 1) * np.minimum((dur - t) / 0.3, 1)

def riser(rng, dur=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n); x = x - lowpass(x, 2500)
    return x * (t / dur) ** 2.5

def crash(rng):
    n = int(0.9 * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n); x = x - lowpass(x, 3500)
    return x * np.exp(-t / 0.22)

# コード(ルート, 構成音)  C  G  Am  F
CHORDS = [(36, [60, 64, 67]), (43, [59, 62, 67]), (45, [60, 64, 69]), (41, [60, 65, 69])]
# ベルのメロディ(8分音符 16 個 = 2 小節ぶんを 4 小節で 2 パターン)。0 は休符
MELODY = [[76, 0, 79, 0, 76, 72, 0, 74, 0, 74, 0, 79, 74, 71, 0, 0],
          [72, 0, 76, 0, 81, 0, 76, 72, 0, 72, 77, 0, 81, 0, 79, 0]]

def generate(total, hits=(), finale=None):
    """total 秒の BGM(ステレオ, shape=(2, N))。hits: アクセントを入れる時刻。finale: ここから盛り上げる(1位のシーン)。"""
    rng = np.random.default_rng(7)
    N = int(total * SR); buf = np.zeros((2, N + SR), dtype=np.float64)
    K, C, H, HO = kick(), clap(rng), hat(rng), hat(rng, True)
    nbars = int(np.ceil(total / (4 * BEAT)))
    first = hits[0] if len(hits) else 0.0   # 最初のシーン頭からドラムが入る
    for bar in range(nbars):
        t0 = bar * 4 * BEAT
        root, tones = CHORDS[bar % 4]
        drums = t0 >= first - 1e-6
        big = finale is not None and t0 >= finale - 1e-6
        add(buf, pad([midi(n) for n in tones], 4 * BEAT + 0.3), t0, 0.055)
        for b in range(4):
            tb = t0 + b * BEAT
            if drums:
                add(buf, K, tb, 0.55 if b % 2 == 0 or big else 0.0)
                if b % 2 == 1: add(buf, C, tb, 0.30)
            for e in range(2):                       # 8分
                te = tb + e * BEAT / 2
                if drums: add(buf, HO if (e == 1 and b == 3) else H, te, 0.045 if e == 0 else 0.075, 0.25)
                add(buf, bass(midi(root + (12 if e == 1 and b % 2 == 1 else 0)), BEAT / 2), te, 0.30)
            for s in range(4):                       # 16分アルペジオ
                ts = tb + s * BEAT / 4
                note = tones[(b * 4 + s) % 3] + (12 if (b * 4 + s) % 4 == 3 else 0)
                add(buf, pluck(midi(note)), ts, 0.085 if drums else 0.11, -0.35 if s % 2 == 0 else 0.35)
        if drums:
            mel = MELODY[(bar // 2) % 2][(bar % 2) * 8:(bar % 2) * 8 + 8]
            for i, n in enumerate(mel):
                if n: add(buf, bell(midi(n + (12 if big else 0))), t0 + i * BEAT / 2, 0.13, 0.1)
    for h in hits:
        r = riser(rng); add(buf, r, h - len(r) / SR, 0.07)
        add(buf, crash(rng), h, 0.11); add(buf, K, h, 0.5)
    if finale is not None:                           # 1位の直前にスネアロール
        for i in range(8):
            add(buf, C, finale - (8 - i) * BEAT / 4, 0.18 + 0.04 * i)
    out = buf[:, :N]
    # 簡易ディレイ(付点8分)で広がりを出す
    d = int(0.75 * BEAT * SR)
    wet = np.zeros_like(out); wet[:, d:] = out[::-1, :-d] * 0.18
    out = out + wet
    fo = int(1.6 * SR); out[:, -fo:] *= np.linspace(1, 0, fo) ** 1.5
    fi = int(0.05 * SR); out[:, :fi] *= np.linspace(0, 1, fi)
    out = out / np.max(np.abs(out))
    return (np.tanh(out * 1.6) / np.tanh(1.6) * 0.9).astype(np.float32)   # 軽いソフトクリップ

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total, hits=[4.0, 10.0])
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x.T * 32767).astype(np.int16).tobytes())
    print('wrote', out)
