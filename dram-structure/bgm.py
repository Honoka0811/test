# -*- coding: utf-8 -*-
"""解説動画向けの軽いエレクトロニカ風BGMをプログラムで合成する(外部音源不要・権利フリー)。
Cメジャー系 / 100BPM。パッド + 8分のアルペジオ(付点8分ディレイ) + ベース + 控えめなキックとハット + 簡易リバーブ。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 100
BEAT = 60.0 / BPM
BAR = BEAT * 4

# コード進行(MIDIノート)。8小節でループ
PROG = [
    [53, 57, 60, 64],  # Fmaj7
    [55, 59, 62, 64],  # G6
    [52, 55, 59, 62],  # Em7
    [57, 60, 64, 67],  # Am7
    [50, 53, 57, 60],  # Dm7
    [55, 59, 62, 65],  # G7
    [48, 52, 55, 59],  # Cmaj7
    [48, 52, 55, 62],  # Cadd9
]
ARP = [0, 1, 2, 3, 2, 1, 2, 3]

def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def add(buf, start_s, sig):
    s = int(start_s * SR)
    if s >= len(buf): return
    e = min(s + len(sig), len(buf))
    buf[s:e] += sig[:e - s]

def env_ad(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-np.maximum(t - attack, 0) / decay)

def pad_note(freq, dur):
    n = int((dur + 0.8) * SR); t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * freq * k * (1 + d) * t) / k ** 2 for k in (1, 2, 3) for d in (-0.0025, 0.0025))
    a = np.minimum(t / 0.5, 1.0) * np.minimum(np.maximum(dur + 0.8 - t, 0) / 0.8, 1.0)
    return x * a * 0.06

def pluck(freq):
    n = int(0.9 * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t + 1.6 * np.exp(-t / 0.08) * np.sin(2 * np.pi * freq * 2 * t))   # 軽いFMのベル
    return x * env_ad(n, 0.004, 0.22) * 0.16

def bass(freq, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t)
    return x * env_ad(n, 0.01, dur * 0.6) * 0.22

def kick():
    n = int(0.22 * SR); t = np.arange(n) / SR
    f = 46 + 70 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * 0.30

def hat(rng):
    n = int(0.05 * SR); x = rng.standard_normal(n)
    x = np.diff(x, prepend=0.0)                        # ハイパス代わり
    return x * np.exp(-np.arange(n) / SR / 0.012) * 0.035

def generate(total):
    rng = np.random.default_rng(7)
    n = int(total * SR)
    dry = np.zeros(n + SR * 3, dtype=np.float64)
    arp = np.zeros_like(dry)
    drums = np.zeros_like(dry)
    bars = int(np.ceil(total / BAR)) + 1
    drum_from, drum_to = BAR * 3, total - BAR * 2.5    # 導入と締めはドラムなし
    for b in range(bars):
        t0 = b * BAR
        chord = PROG[b % len(PROG)]
        for nt in chord:
            add(dry, t0, pad_note(midi(nt), BAR))
        root = midi(chord[0] - 12)
        add(dry, t0, bass(root, BEAT * 1.5))
        add(dry, t0 + BEAT * 2.5, bass(root, BEAT * 1.2) * 0.8)
        for i in range(8):
            vel = 1.0 if i % 2 == 0 else 0.7
            add(arp, t0 + i * BEAT / 2, pluck(midi(chord[ARP[i]] + 12)) * vel)
        for i in range(4):
            tb = t0 + i * BEAT
            if drum_from <= tb < drum_to:
                if i % 2 == 0: add(drums, tb, kick())
                add(drums, tb + BEAT / 2, hat(rng))
    # 付点8分のディレイ(アルペジオのみ)
    d = int(BEAT * 0.75 * SR)
    echo = np.zeros_like(arp)
    echo[d:] += arp[:-d] * 0.38
    echo[2 * d:] += arp[:-2 * d] * 0.16
    x = dry + arp + echo + drums
    # 簡易リバーブ(素数長のコムフィルタ)
    wet = np.zeros_like(x)
    for ms, g in ((47, 0.30), (67, 0.24), (89, 0.20), (113, 0.16), (149, 0.12)):
        k = int(ms * SR / 1000); wet[k:] += x[:-k] * g
    x = x + (wet - drums * 0.5) * 0.5
    x = x[:n]
    fi, fo = int(0.6 * SR), int(2.8 * SR)
    x[:fi] *= np.linspace(0, 1, fi); x[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    return (x / np.max(np.abs(x)) * 0.9).astype(np.float32)

if __name__ == '__main__':
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 73.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(total)
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print('wrote', out)
