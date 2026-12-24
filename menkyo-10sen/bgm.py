# -*- coding: utf-8 -*-
"""オリジナルBGM(明るいポップ調, Cメジャー / 124BPM / F-G-Em-Am)を numpy+scipy だけで合成する。
外部音源を使わないので権利表記は不要。
使い方: python3 bgm.py            -> timeline.json に合わせて output/bgm.wav を書き出す
"""
import os, json, wave
import numpy as np
from scipy.signal import butter, sosfilt, lfilter

SR = 48000
BPM = 124.0
BEAT = 60.0 / BPM
BAR = BEAT * 4
S16 = BEAT / 4

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)
def lp(x, fc, order=2): return sosfilt(butter(order, fc / (SR / 2), 'low', output='sos'), x)
def hp(x, fc, order=2): return sosfilt(butter(order, fc / (SR / 2), 'high', output='sos'), x)
def bp(x, lo, hi): return sosfilt(butter(2, [lo / (SR / 2), hi / (SR / 2)], 'band', output='sos'), x)

class Track:
    def __init__(self, total):
        self.n = int(total * SR) + SR
        self.L = np.zeros(self.n, dtype=np.float64); self.R = np.zeros(self.n, dtype=np.float64)
    def add(self, t, x, gain=1.0, pan=0.0):
        s = int(round(t * SR))
        if s >= self.n or s + len(x) <= 0: return
        if s < 0: x = x[-s:]; s = 0
        e = min(self.n, s + len(x)); x = x[:e - s] * gain
        self.L[s:e] += x * np.sqrt(0.5 * (1 - pan)) * 1.414
        self.R[s:e] += x * np.sqrt(0.5 * (1 + pan)) * 1.414

rng = np.random.default_rng(7)

def env(n, a=0.002, d=0.2, curve=4.0):
    t = np.arange(n) / SR
    e = np.exp(-t / d * curve / 4)
    k = max(1, int(a * SR)); e[:k] *= np.linspace(0, 1, k)
    k2 = min(n, 240); e[-k2:] *= np.linspace(1, 0, k2)
    return e

def kick():
    n = int(0.32 * SR); t = np.arange(n) / SR
    f = 46 + 110 * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)
    x += 0.25 * hp(rng.standard_normal(n), 2500) * np.exp(-t / 0.004)
    return np.tanh(x * 1.6) * 0.9

def clap():
    n = int(0.22 * SR); t = np.arange(n) / SR
    x = bp(rng.standard_normal(n), 900, 4200)
    e = np.zeros(n)
    for d in (0.0, 0.011, 0.023):
        k = int(d * SR); e[k:] += np.exp(-(t[:n - k]) / 0.012)
    e += 0.7 * np.exp(-np.maximum(t - 0.03, 0) / 0.06) * (t > 0.03)
    return x * e * 0.5

def hat(dur=0.045, open_=False):
    n = int((0.28 if open_ else dur * 2.2) * SR); t = np.arange(n) / SR
    x = hp(rng.standard_normal(n), 7500, 4)
    return x * np.exp(-t / (0.09 if open_ else dur / 2.6)) * 0.28

def crash():
    n = int(1.8 * SR); t = np.arange(n) / SR
    x = hp(rng.standard_normal(n), 4500, 2)
    return x * np.exp(-t / 0.5) * 0.3

def bass(note, dur):
    n = int(dur * SR); t = np.arange(n) / SR; f = midi(note)
    ph = f * t
    saw = 2 * (ph % 1) - 1
    x = lp(saw + 0.6 * np.sin(2 * np.pi * f * t), 520, 2) + 0.5 * np.sin(2 * np.pi * f * t)
    e = np.exp(-t / (dur * 1.1)); a = int(0.004 * SR); e[:a] *= np.linspace(0, 1, a); e[-200:] *= np.linspace(1, 0, 200)
    return x * e * 0.5

def pluck(note, dur=0.26, bright=3200):
    n = int(dur * SR); t = np.arange(n) / SR; f = midi(note)
    x = np.zeros(n)
    for det in (-0.006, 0.0, 0.007):
        ph = f * (1 + det) * t
        x += 2 * (ph % 1) - 1
    x += 0.5 * np.sign(np.sin(2 * np.pi * f * 0.5 * t)) * 0.4
    x = lp(x, bright, 2)
    return x * env(n, 0.002, dur * 0.45) * 0.16

def bell(note, dur=0.7):
    n = int(dur * SR); t = np.arange(n) / SR; f = midi(note)
    mod = np.sin(2 * np.pi * f * 3.5 * t) * 1.6 * np.exp(-t / 0.08)
    x = np.sin(2 * np.pi * f * t + mod) + 0.35 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t / 0.15)
    return x * env(n, 0.001, dur * 0.3) * 0.2

def pad(notes, dur):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for nt in notes:
        f = midi(nt)
        for det in (-0.004, 0.004):
            x += np.sin(2 * np.pi * f * (1 + det) * t) + 0.3 * np.sin(2 * np.pi * f * 2 * (1 + det) * t)
    a = int(0.25 * SR); r = int(0.35 * SR)
    e = np.ones(n); e[:a] = np.linspace(0, 1, a); e[-r:] *= np.linspace(1, 0, r)
    return x * e * 0.035

# コード進行(2小節 × 4 = 8小節ループ): F G | Em Am | F G | C C
CH = {'F': (41, [65, 69, 72, 77]), 'G': (43, [67, 71, 74, 79]), 'Em': (40, [64, 67, 71, 76]),
      'Am': (45, [64, 69, 72, 76]), 'C': (36, [64, 67, 72, 76])}
PROG = ['F', 'G', 'Em', 'Am', 'F', 'G', 'C', 'C']
# 8小節ごとのメロディ(16分音符の位置, MIDI音) 控えめなベル
MEL = {0: [(0, 81), (6, 79), (8, 76), (12, 79)], 1: [(0, 79), (6, 74), (8, 79), (12, 83)],
       2: [(0, 76), (4, 79), (8, 83), (12, 79)], 3: [(0, 81), (6, 84), (8, 81), (12, 76)],
       4: [(0, 81), (6, 79), (8, 76), (12, 72)], 5: [(0, 74), (4, 79), (8, 83), (12, 86)],
       6: [(0, 84), (6, 79), (8, 76), (12, 79)], 7: [(0, 84)]}

def generate(total, drop_t, end_t):
    """total: 全体の長さ / drop_t: ドラムが入る時刻(1つ目のシーン開始) / end_t: 最後の和音を鳴らす目安の時刻"""
    tr = Track(total); drums = Track(total); bs = Track(total)
    K, C, H, OH, CR = kick(), clap(), hat(), hat(open_=True), crash()
    # 小節グリッド: drop_t に小節頭が来るようにずらす
    first = -int(np.ceil(drop_t / BAR))
    nbar_end = int(np.floor((end_t - drop_t) / BAR))          # この小節頭で終止和音
    for b in range(first, nbar_end + 1):
        t0 = drop_t + b * BAR
        name = PROG[b % 8]; root, tones = CH[name]
        final = (b == nbar_end)
        if final:
            root, tones = CH['C']
            for nt in tones + [84]: tr.add(t0, pluck(nt, 1.6, 4200), 1.3, pan=(nt % 5 - 2) * 0.15)
            tr.add(t0, pad(tones, 2.2), 1.6); bs.add(t0, bass(root, 1.6), 1.0)
            tr.add(t0, bell(88, 1.8), 0.8, 0.2); tr.add(t0 + S16 * 2, bell(91, 1.8), 0.6, -0.2)
            drums.add(t0, K, 1.0); drums.add(t0, CR, 0.9)
            break
        intro = b < 0
        fill = (b % 8 == 7) and not intro
        # パッド
        tr.add(t0, pad(tones[:3], BAR + 0.15), 1.0 if not intro else 1.3)
        # コードのプラック(3-3-2 のリズム)
        for i, s in enumerate((0, 3, 6, 8, 11, 14)):
            for j, nt in enumerate(tones[:3]):
                tr.add(t0 + s * S16, pluck(nt, 0.24), 0.9 if i % 3 == 0 else 0.7, pan=(j - 1) * 0.35)
        # ベル(アルペジオ + メロディ)
        for s in range(0, 16, 2):
            nt = tones[(s // 2) % 4] + 12
            tr.add(t0 + s * S16, bell(nt, 0.35), 0.22, pan=0.5 if (s // 2) % 2 else -0.5)
        for s, nt in MEL[b % 8]:
            tr.add(t0 + s * S16, bell(nt, 0.9), 0.55, pan=0.12)
            tr.add(t0 + s * S16 + BEAT * 0.75, bell(nt, 0.7), 0.16, pan=-0.4)   # ディレイ
        if intro:
            # イントロはドラム無し。直前の1拍だけスネアロール風に盛り上げる
            if b == -1:
                for s in (12, 13, 14, 15): drums.add(t0 + s * S16, C, 0.35 + 0.12 * (s - 12))
            continue
        if b == 0: drums.add(t0, CR, 0.8)
        # ベース(8分, オクターブ跳ね)
        for s in range(0, 16, 2):
            nt = root + (12 if (s // 2) % 2 else 0)
            bs.add(t0 + s * S16, bass(nt, S16 * 1.9), 0.95)
        # ドラム
        for q in range(4):
            drums.add(t0 + q * BEAT, K, 1.0)
            if q in (1, 3): drums.add(t0 + q * BEAT, C, 0.9)
        for s in range(16):
            if s % 4 == 2: drums.add(t0 + s * S16, OH if s == 14 else H, 0.9, pan=0.2)
            elif s % 2 == 1: drums.add(t0 + s * S16, H, 0.35, pan=-0.2)
        if fill:
            for s in (13, 14, 15): drums.add(t0 + s * S16, C, 0.5)
    # ベースとパッド類をキックでサイドチェイン
    side = np.ones(tr.n)
    k = int(0.16 * SR); shape = 1 - 0.55 * np.exp(-np.arange(k) / (0.05 * SR))
    b = 0
    while True:
        t0 = drop_t + b * BAR
        if b >= nbar_end: break
        for q in range(4):
            s = int((t0 + q * BEAT) * SR)
            if 0 <= s < tr.n - k: side[s:s + k] = np.minimum(side[s:s + k], shape)
        b += 1
    L = tr.L * (0.6 + 0.4 * side) + bs.L * side + drums.L * 0.9
    R = tr.R * (0.6 + 0.4 * side) + bs.R * side + drums.R * 0.9
    # 簡易リバーブ(コムフィルタ数本)を上物にだけ薄く
    def rev(x):
        out = np.zeros_like(x)
        for d, g in ((0.0297, 0.72), (0.0371, 0.70), (0.0411, 0.68), (0.0437, 0.66)):
            dn = int(d * SR); a = np.zeros(dn + 1); a[0] = 1; a[dn] = -g
            out += lfilter([1.0], a, x)
        return lp(out, 5000) * 0.05
    L += rev(tr.L); R += rev(np.roll(tr.R, 113))
    n = int(total * SR)
    L, R = L[:n], R[:n]
    f = int(0.35 * SR); fade = np.linspace(1, 0, f) ** 1.5
    L[-f:] *= fade; R[-f:] *= fade
    L[:480] *= np.linspace(0, 1, 480); R[:480] *= np.linspace(0, 1, 480)
    m = max(np.max(np.abs(L)), np.max(np.abs(R)))
    x = np.stack([L, R], axis=1) / m
    return np.tanh(x * 1.25) / np.tanh(1.25) * 0.9

if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    tl = json.load(open(os.path.join(here, 'timeline.json')))
    x = generate(tl['total'], tl['scenes'][1]['start'], tl['total'] - 1.7)
    os.makedirs(os.path.join(here, 'output'), exist_ok=True)
    with wave.open(os.path.join(here, 'output', 'bgm.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote output/bgm.wav', round(len(x) / SR, 2), 's')
