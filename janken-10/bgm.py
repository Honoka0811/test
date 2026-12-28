# -*- coding: utf-8 -*-
"""軽いポップ調の BGM を numpy だけで合成する(外部音源なし・権利フリー)。
C メジャー / 116 BPM。マリンバ風のアルペジオ + 丸いベース + 小さなキックとシェイカー。
単体実行: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 116
BEAT = 60.0 / BPM
BAR = BEAT * 4

# 4 小節ループ: C – Am – F – G (MIDI ノート)
PROG = [
    dict(root=36, tones=[60, 64, 67, 72]),   # C
    dict(root=33, tones=[57, 60, 64, 69]),   # Am
    dict(root=29, tones=[57, 60, 65, 69]),   # F
    dict(root=31, tones=[59, 62, 67, 71]),   # G
]
ARP = [0, 2, 1, 3, 2, 1, 3, 2]               # 8 分音符のアルペジオ(コードトーンの番号)
MELODY = [                                    # 8 小節ぶんの控えめなメロディ (小節内の拍, MIDI, 長さ拍)
    [(0, 76, 1), (1.5, 74, .5), (2, 72, 1.5)],
    [(0, 72, 1), (1, 69, 1), (2.5, 72, 1)],
    [(0, 77, 1), (1.5, 76, .5), (2, 72, 1.5)],
    [(0, 74, 1.5), (2, 79, 1.5)],
    [(0, 79, 1), (1.5, 76, .5), (2, 72, 1.5)],
    [(0, 76, 1), (1, 72, 1), (2.5, 69, 1)],
    [(0, 72, 1), (1.5, 77, .5), (2, 81, 1.5)],
    [(0, 79, 1.5), (2, 74, 1.5)],
]


def hz(n): return 440.0 * 2 ** ((n - 69) / 12)


def add(buf, start, sig, pan=0.0):
    """pan: -1(左)〜+1(右)"""
    s = int(start * SR)
    e = min(s + len(sig), len(buf))
    if e <= s: return
    buf[s:e, 0] += sig[:e - s] * np.sqrt((1 - pan) / 2)
    buf[s:e, 1] += sig[:e - s] * np.sqrt((1 + pan) / 2)


def marimba(f, dur=0.9):
    t = np.arange(int(dur * SR)) / SR
    sig = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.22)
    sig += 0.35 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t / 0.05)      # 木琴らしい 4 倍音のアタック
    sig += 0.12 * np.sin(2 * np.pi * 10 * f * t) * np.exp(-t / 0.015)
    sig[:48] *= np.linspace(0, 1, 48)
    return sig.astype(np.float32)


def bell(f, dur):
    t = np.arange(int((dur + 0.6) * SR)) / SR
    sig = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t + 0.3)) * np.exp(-t / (0.25 + dur * 0.35))
    sig[:96] *= np.linspace(0, 1, 96)
    return sig.astype(np.float32)


def bass(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.tanh(1.6 * np.sin(2 * np.pi * f * t)) * np.exp(-t / (dur * 0.9))
    sig[:96] *= np.linspace(0, 1, 96); sig[-240:] *= np.linspace(1, 0, 240)
    return sig.astype(np.float32)


def kick():
    t = np.arange(int(0.22 * SR)) / SR
    f = 48 + 90 * np.exp(-t / 0.03)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.07)).astype(np.float32)


def shaker(rng, dur=0.07):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n).astype(np.float32)
    x = np.diff(x, prepend=0)                                              # 高域だけ残す
    return x * np.exp(-t / 0.018) * np.minimum(t / 0.004, 1)


def render(seconds, seed=10):
    """seconds 秒ぶんのステレオ BGM (N, 2) float32 を返す。末尾はフェードアウト。"""
    rng = np.random.default_rng(seed)
    n = int(round(seconds * SR))
    buf = np.zeros((n + SR, 2), dtype=np.float32)
    K, S = kick(), None
    bars = int(np.ceil(seconds / BAR)) + 1
    for b in range(bars):
        t0 = b * BAR
        ch = PROG[b % 4]
        full = b >= 2                                   # 最初の 2 小節はアルペジオだけで静かに入る
        for i, k in enumerate(ARP):
            vel = 0.55 if i % 2 == 0 else 0.4
            add(buf, t0 + i * BEAT / 2, marimba(hz(ch['tones'][k])) * vel * rng.uniform(0.9, 1.05), pan=-0.25 + 0.5 * (i % 2))
        if full:
            for beat, mul, dur in ((0, 1, 1.4), (1.5, 1, 0.45), (2, 1, 1.0), (3.5, 1.5, 0.45)):
                add(buf, t0 + beat * BEAT, bass(hz(ch['root']) * mul, dur * BEAT) * 0.5)
            for beat in (0, 2, 2.75):
                add(buf, t0 + beat * BEAT, K * (0.55 if beat != 2.75 else 0.3))
            for i in range(8):
                add(buf, t0 + i * BEAT / 2, shaker(rng) * (0.10 if i % 2 else 0.05), pan=0.35)
            for beat, note, dur in MELODY[b % 8]:
                add(buf, t0 + beat * BEAT, bell(hz(note), dur * BEAT) * 0.16, pan=0.15)
    buf = buf[:n]
    fade_in, fade_out = int(0.15 * SR), int(min(1.5, seconds / 4) * SR)
    buf[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
    buf[-fade_out:] *= (np.linspace(1, 0, fade_out) ** 1.5)[:, None]
    return buf / np.abs(buf).max() * 0.8


if __name__ == '__main__':
    sec = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = render(sec)
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype('<i2').tobytes())
    print('wrote', out, f'{sec:.1f}s')
