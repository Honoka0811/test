# -*- coding: utf-8 -*-
"""ショート動画用の明るいBGMを numpy だけで合成する(外部音源なし・権利フリー)。
120BPM / Cメジャー / F–G–Em–Am の循環。マリンバ風アルペジオ+パッド+ベース+軽いドラム+ベルのメロディ。
使い方: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 120
BEAT = 60.0 / BPM
BAR = BEAT * 4

_TR = 0
def hz(n):  # MIDI ノート番号 → 周波数(_TR 半音ぶん移調)
    return 440.0 * 2 ** ((n + _TR - 69) / 12)

def env_exp(n, decay, attack=0.004):
    t = np.arange(n) / SR
    return np.minimum(t / attack, 1.0) * np.exp(-t / decay)

def marimba(note, dur=0.5, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(note)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.04) \
        + 0.12 * np.sin(2 * np.pi * 10 * f * t) * np.exp(-t / 0.015)
    return x * env_exp(n, 0.16) * vel

def bell(note, dur=1.2, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(note)
    x = np.sin(2 * np.pi * f * t + 1.5 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.25))
    x += 0.25 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t / 0.12)
    return x * env_exp(n, 0.38, 0.006) * vel

def pad(notes, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.zeros(n)
    for note in notes:
        f = hz(note)
        for det in (-0.004, 0.004):
            for h, a in ((1, 1.0), (2, 0.28), (3, 0.12), (4, 0.05)):
                x += a * np.sin(2 * np.pi * f * (1 + det) * h * t + h * note)
    a = int(0.25 * SR); r = int(0.5 * SR)
    e = np.ones(n); e[:a] = np.linspace(0, 1, a); e[-r:] = np.linspace(1, 0, r)
    return x * e / (len(notes) * 2)

def bass(note, dur, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(note)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.08 * np.sin(2 * np.pi * 3 * f * t)
    e = np.minimum(t / 0.008, 1.0) * np.exp(-t / 0.35)
    r = int(0.03 * SR); e[-r:] *= np.linspace(1, 0, r)
    return x * e * vel

def kick(vel=1.0):
    n = int(0.28 * SR); t = np.arange(n) / SR
    f = 48 + 90 * np.exp(-t / 0.035)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * vel

def noise_hit(rng, dur, decay, lo, hi, vel=1.0):
    n = int(dur * SR)
    X = np.fft.rfft(rng.standard_normal(n)); fr = np.fft.rfftfreq(n, 1 / SR)
    X[(fr < lo) | (fr > hi)] = 0
    return np.fft.irfft(X, n) * env_exp(n, decay, 0.001) * vel

def add(buf, x, t, gain=1.0, pan=0.0):
    s = int(t * SR)
    if s >= buf.shape[0]: return
    e = min(s + len(x), buf.shape[0]); x = x[:e - s] * gain
    buf[s:e, 0] += x * np.sqrt(0.5 * (1 - pan)) * 1.414
    buf[s:e, 1] += x * np.sqrt(0.5 * (1 + pan)) * 1.414

def reverb(x, rng, mix=0.22, rt=1.4):
    n = int(rt * SR); t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-t / (rt / 5)); ir[:int(0.012 * SR)] = 0
        m = len(x) + n - 1; N = 1 << (m - 1).bit_length()
        y = np.fft.irfft(np.fft.rfft(x[:, ch], N) * np.fft.rfft(ir, N), N)[:len(x)]
        out[:, ch] = y / np.sqrt(np.sum(ir ** 2))
    return x * (1 - mix * 0.3) + out * mix

# コード(ルート, 構成音) F – G – Em – Am
CHORDS = [
    (41, [65, 69, 72, 76]),   # Fmaj7
    (43, [67, 71, 74, 79]),   # G
    (40, [64, 67, 71, 74]),   # Em7
    (45, [69, 72, 76, 79]),   # Am7
]
ARP = [0, 2, 1, 3, 2, 1, 3, 2]            # 8分音符のアルペジオ型
# メロディ(ベル): (小節内の拍, ノート) を4小節ぶん ×2 パターン
MELO_A = [[(0, 81), (1.5, 84), (2.5, 81)], [(0, 79), (1.5, 83), (2.5, 86)],
          [(0, 88), (1, 86), (2, 83), (3, 79)], [(0, 81), (2, 84), (3, 88)]]
MELO_B = [[(0, 84), (1, 81), (2.5, 84)], [(0, 86), (1.5, 83), (3, 86)],
          [(0, 88), (1.5, 91), (2.5, 88)], [(0, 84), (1, 81), (2, 76)]]

def generate(total, transpose=0, variant=0):
    """total 秒のステレオBGM (N,2) float32 を返す。最後の小節は主和音で締める。
    transpose は半音単位の移調、variant=1 でアルペジオの型とメロディの順番を変える(動画ごとに雰囲気を変える用)。"""
    global _TR
    _TR = transpose
    rng = np.random.default_rng(7 + variant)
    arp = ARP if variant == 0 else [0, 1, 2, 3, 1, 2, 3, 1]
    n = int(total * SR)
    dry = np.zeros((n, 2)); wet = np.zeros((n, 2)); drums = np.zeros((n, 2))
    nbars = int(np.ceil(total / BAR))
    end_bar = max(1, int((total - 2.2) // BAR))     # ここで終止和音
    for b in range(nbars):
        t0 = b * BAR
        if b >= end_bar:
            if b == end_bar:
                add(wet, pad([60, 64, 67, 72, 76], min(3.5, total - t0 + 0.5)), t0, 0.55)
                for i, nt in enumerate([60, 64, 67, 72, 76, 79, 84]):
                    add(wet, bell(nt, 2.5, 0.9), t0 + i * 0.09, 0.30, pan=(i - 3) / 5)
                add(dry, bass(36, 1.6), t0, 0.55)
                add(drums, kick(), t0, 0.7)
            continue
        root, tones = CHORDS[b % 4]
        loop = b // 4
        add(wet, pad(tones[:3] + [tones[0] - 12], BAR + 0.3), t0, 0.42)
        for i, k in enumerate(arp):
            v = 0.9 if i % 2 == 0 else 0.6
            add(wet, marimba(tones[k] + (12 if (i == 7 and b % 2) else 0), 0.5, v), t0 + i * BEAT / 2, 0.36, pan=(-0.35 if i % 2 else 0.35))
        if loop >= 1:
            for beat, v in ((0, 1.0), (1.5, 0.7), (2, 0.9), (3.5, 0.6)):
                add(dry, bass(root, BEAT * 0.9, v), t0 + beat * BEAT, 0.5)
            for beat in (0, 2):
                add(drums, kick(), t0 + beat * BEAT, 0.62)
            add(drums, kick(0.6), t0 + 2.5 * BEAT, 0.5)
            for beat in (1, 3):
                add(drums, noise_hit(rng, 0.2, 0.05, 900, 7000), t0 + beat * BEAT, 0.26)
            for i in range(8):
                add(drums, noise_hit(rng, 0.06, 0.012, 7000, 16000), t0 + i * BEAT / 2, 0.10 if i % 2 else 0.05, pan=0.25)
        if loop >= 1:
            mel = (MELO_A if (loop + variant) % 2 else MELO_B)[b % 4]
            for beat, nt in mel:
                add(wet, bell(nt, 1.2), t0 + beat * BEAT, 0.20, pan=-0.15)
        if b % 4 == 3 and b + 1 < end_bar:   # ループ終わりのフィル
            for i in range(4):
                add(drums, noise_hit(rng, 0.12, 0.03, 500, 5000), t0 + (3 + i / 4) * BEAT, 0.12 + 0.04 * i)
    mix = reverb(wet, rng, 0.25) + dry + reverb(drums, rng, 0.08, 0.6)
    fo = int(0.4 * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    fi = int(0.05 * SR); mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix = np.tanh(mix / (np.max(np.abs(mix)) * 0.9) * 1.2) / np.tanh(1.2)   # 軽くサチュレーション
    return (mix * 0.9).astype(np.float32)

def write_wav(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(x.shape[1] if x.ndim > 1 else 1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 50.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    write_wav(out, generate(total)); print('wrote', out)
