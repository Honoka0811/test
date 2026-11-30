# -*- coding: utf-8 -*-
"""ランキング動画用のアップテンポBGMと効果音をプログラムで合成する(外部音源不要・権利フリー)。
Cメジャー / 124BPM / I–V–vi–IV。キック4つ打ち + 裏拍ハイハット + クラップ + 8分ベース + コードスタブ。
効果音: シーン切替のウーシュ、人数確定のポン、1位発表前のドラムロール + シンバル。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 124
BEAT = 60.0 / BPM
BAR = BEAT * 4
PROG = [[60, 64, 67], [59, 62, 67], [57, 60, 64], [57, 60, 65]]   # C, G/B, Am, F
ROOTS = [36, 43, 45, 41]
# シーン切替時刻(render.html と対応)
SCENE_STARTS = [4.0, 9.5, 15.0, 20.5, 26.0, 38.0]
COUNT_DONE = [s + 1.5 for s in [4.0, 9.5, 15.0, 20.5, 26.0]] + [31.5 + 0.9 + 1.5]
ROLL = (31.5, 32.4)   # 1位発表前の溜め

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
rng = np.random.default_rng(3)

def add(buf, start_s, sig, gain=1.0):
    s = int(start_s * SR)
    if s >= len(buf): return
    e = min(s + len(sig), len(buf))
    buf[s:e] += sig[:e - s] * gain

def env(n, a, r):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)

def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)

def noise_hit(dur, decay, hp=True):
    n = int(dur * SR); x = rng.standard_normal(n)
    if hp: x = np.diff(np.concatenate([[0], x]))
    return x * np.exp(-np.arange(n) / SR * decay)

def clap():
    x = noise_hit(0.25, 18, hp=False)
    lp = np.convolve(x, np.ones(6) / 6, mode='same')
    return (x - lp) * 0.9

def saw(freq, dur, bright=6):
    t = np.arange(int(dur * SR)) / SR
    return sum(np.sin(2 * np.pi * freq * k * t) / k * np.exp(-k / bright) for k in range(1, 9))

def generate(total):
    n = int(total * SR)
    drums = np.zeros(n); bass = np.zeros(n); stab = np.zeros(n); lead = np.zeros(n); sfx = np.zeros(n)
    K, CL = kick(), clap()
    bars = int(total / BAR) + 1
    for b in range(bars):
        t0 = b * BAR
        chord = PROG[b % 4]; root = ROOTS[b % 4]
        for k in range(4):
            tb = t0 + k * BEAT
            if ROLL[0] - 0.05 <= tb < ROLL[1] or tb < 0.5: continue
            add(drums, tb, K, 1.0)
            add(drums, tb + BEAT / 2, noise_hit(0.06, 70), 0.22)
            if k in (1, 3): add(drums, tb, CL, 0.5)
        for k in range(8):
            tb = t0 + k * BEAT / 2
            if ROLL[0] <= tb < ROLL[1]: continue
            note = root + (12 if k % 2 else 0)
            sig = saw(midi(note), BEAT / 2 * 0.9, 3) * env(int(BEAT / 2 * 0.9 * SR), 0.003, 0.12)
            add(bass, tb, sig)
        # コードスタブ(裏拍)
        for k in (0.5, 1.5, 2.5, 3.5):
            tb = t0 + k * BEAT
            if ROLL[0] <= tb < ROLL[1]: continue
            for m in chord:
                sig = saw(midi(m + 12), 0.18, 5) * env(int(0.18 * SR), 0.004, 0.07)
                add(stab, tb, sig)
        # きらきらアルペジオ(16分)
        for k in range(16):
            tb = t0 + k * BEAT / 4
            if ROLL[0] <= tb < ROLL[1] or rng.random() < 0.35: continue
            m = chord[k % 3] + 24
            tt = np.arange(int(0.2 * SR)) / SR
            add(lead, tb, np.sin(2 * np.pi * midi(m) * tt) * np.exp(-tt * 18))
    # ---- 効果音 ----
    for s in SCENE_STARTS:   # ウーシュ(帯域を動かすノイズ)
        m = int(0.45 * SR); x = rng.standard_normal(m)
        sh = np.sin(np.linspace(0, np.pi, m)) ** 2
        y = np.convolve(x, np.ones(8) / 8, mode='same') * sh
        add(sfx, s - 0.15, y, 0.9)
    for s in COUNT_DONE:     # ポン(ベル)
        tt = np.arange(int(0.6 * SR)) / SR
        bell = (np.sin(2 * np.pi * 1318 * tt) + 0.5 * np.sin(2 * np.pi * 1975 * tt)) * np.exp(-tt * 7)
        add(sfx, s, bell, 0.5)
    # ドラムロール + シンバル
    r0, r1 = ROLL
    t = r0
    while t < r1:
        p = (t - r0) / (r1 - r0)
        add(sfx, t, noise_hit(0.05, 60, hp=False), 0.25 + 0.5 * p)
        t += 0.045
    add(sfx, r1, noise_hit(1.6, 2.2), 0.9)
    add(sfx, r1, K, 1.2)

    def norm(x): return x / (np.max(np.abs(x)) + 1e-9)
    music = 0.85 * norm(drums) + 0.5 * norm(bass) + 0.32 * norm(stab) + 0.16 * norm(lead)
    fade = np.ones(n)
    fi, fo = int(0.5 * SR), int(1.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    music *= fade
    music = music / (np.max(np.abs(music)) + 1e-9) * 0.9
    sfx = sfx / (np.max(np.abs(sfx)) + 1e-9) * 0.7
    return music.astype(np.float32), sfx.astype(np.float32)

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 42.5
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    m, s = generate(total)
    x = np.clip(m * 0.8 + s * 0.6, -1, 1)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out, f'{len(x) / SR:.1f}s')
