# -*- coding: utf-8 -*-
"""明るいポップ調のBGMをプログラムで合成する(外部音源不要・権利フリー)。
F メジャー / 124BPM。I–V–vi–IV のコード進行。
ベース + プラック風コード(裏拍) + キック/クラップ/ハイハット + 木琴風メロディ + 簡易リバーブ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 124
BEAT = 60.0 / BPM
BAR = BEAT * 4

# F – C – Dm – Bb (MIDI)
PROG = [[65, 69, 72], [64, 67, 72], [62, 65, 69], [62, 65, 70]]
ROOTS = [41, 36, 38, 34]
# 2小節で1フレーズのメロディ(拍位置, 長さ拍, 音)。コードごとに 2 パターンを交互に
MEL = [
    [(0, .5, 77), (.5, .5, 76), (1, 1, 72), (2, .5, 74), (2.5, .5, 76), (3, 1, 77)],
    [(0, 1, 79), (1, .5, 76), (1.5, .5, 72), (2, 1.5, 74), (3.5, .5, 72)],
    [(0, .5, 74), (.5, .5, 76), (1, 1, 77), (2, .5, 81), (2.5, .5, 79), (3, 1, 77)],
    [(0, 1, 74), (1, 1, 77), (2, .5, 79), (2.5, .5, 77), (3, 1, 76)],
]

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig):
    s = int(start_s * SR); e = min(s + len(sig), len(buf))
    if e > s: buf[s:e] += sig[:e - s]

def decay(n, tau):
    return np.exp(-np.arange(n) / SR / tau).astype(np.float32)

def pluck(f, dur, tau=0.18, bright=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + bright * np.sin(2 * np.pi * 2 * f * t) + 0.25 * bright * np.sin(2 * np.pi * 3 * f * t)
    env = decay(n, tau); a = int(0.004 * SR); env[:a] *= np.linspace(0, 1, a)
    return (s * env).astype(np.float32)

def marimba(f, dur=0.6):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) * decay(n, 0.25) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * decay(n, 0.03)
    a = int(0.002 * SR); s[:a] *= np.linspace(0, 1, a)
    return s.astype(np.float32)

def bass(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    env = np.ones(n, dtype=np.float32); r = min(int(0.05 * SR), n); env[-r:] = np.linspace(1, 0, r)
    a = int(0.005 * SR); env[:a] = np.linspace(0, 1, a)
    return (s * env).astype(np.float32)

def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 50 + 90 * np.exp(-t / 0.03)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * decay(n, 0.12)).astype(np.float32)

def noise_hit(rng, dur, tau, smooth):
    n = int(dur * SR)
    x = rng.standard_normal(n).astype(np.float32)
    if smooth > 1:
        x = x - np.convolve(x, np.ones(smooth) / smooth, mode='same')  # 簡易ハイパス
    return x * decay(n, tau)

def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y))
        y[s:e] += g * y[s - delay:e - delay]
    return y

def reverb(x, mix=0.2):
    wet = sum(comb(x, d, g) for d, g in ((1553, 0.6), (1877, 0.58), (2251, 0.55))) / 3
    return (1 - mix) * x + mix * wet

def generate(total, seed=3):
    rng = np.random.default_rng(seed)
    n = int(total * SR)
    tr = {k: np.zeros(n, dtype=np.float32) for k in ('bass', 'chord', 'drum', 'hat', 'mel')}
    nbars = int(np.ceil(total / BAR))
    for b in range(nbars):
        t0 = b * BAR; ci = b % 4
        chord, root = PROG[ci], ROOTS[ci]
        last = t0 + BAR > total - 2.5   # 最後の小節はジャーンと伸ばす
        # ベース: 8分で ルート/オクターブ
        for k in range(8):
            m = root + (12 if k % 4 == 3 else 0)
            add(tr['bass'], t0 + k * BEAT / 2, bass(midi(m), BEAT / 2 * 0.9) * (1.0 if k % 2 == 0 else 0.75))
        # コード: 裏拍のプラック
        for k in range(4):
            for m in chord:
                add(tr['chord'], t0 + (k + 0.5) * BEAT, pluck(midi(m), 0.4, tau=0.12))
        # ドラム(最初の 2 小節はキックなしで軽く)
        if b >= 2 and not last:
            for k in range(4):
                add(tr['drum'], t0 + k * BEAT, kick())
            for k in (1, 3):
                add(tr['drum'], t0 + k * BEAT, noise_hit(rng, 0.25, 0.06, 24) * 0.55)
        for k in range(8):
            add(tr['hat'], t0 + k * BEAT / 2, noise_hit(rng, 0.06, 0.012, 4) * (0.6 if k % 2 else 0.35))
        # メロディ(4 小節目以降)
        if b >= 4:
            for pos, ln, m in MEL[ci if (b // 4) % 2 == 0 else (ci + 2) % 4]:
                add(tr['mel'], t0 + pos * BEAT, marimba(midi(m), max(0.4, ln * BEAT + 0.2)))
    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    mix = (0.55 * norm(tr['bass']) + 0.42 * norm(tr['chord']) + 0.6 * norm(tr['drum'])
           + 0.16 * norm(tr['hat']) + 0.38 * reverb(norm(tr['mel']), 0.3))
    mix = reverb(mix, 0.1)
    env = np.ones(n, dtype=np.float32)
    fi, fo = int(0.3 * SR), int(2.5 * SR)
    env[:fi] = np.linspace(0, 1, fi); env[-fo:] = np.linspace(1, 0, fo)
    mix *= env
    return (mix / (np.max(np.abs(mix)) + 1e-9) * 0.9).astype(np.float32)

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 58
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
