# -*- coding: utf-8 -*-
"""解説動画用の BGM を numpy だけで合成する(外部音源を使わないので権利表記は不要)。

Am7 → Fmaj7 → Cmaj7 → G の 8 小節ループ、96BPM。
やわらかいパッド + 8 分のプラック・アルペジオ + サブベース + 軽いキックとハット。
使い方: python3 bgm.py [秒数] [出力wav]
"""
import sys, wave
import numpy as np

SR = 48000
BPM = 96
BEAT = 60.0 / BPM
BAR = BEAT * 4


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


# (ベース, パッドの和音, アルペジオの音)  1 コード = 2 小節
CHORDS = [
    (45, [57, 60, 64, 67], [69, 72, 76, 79, 76, 72, 67, 72]),   # Am7
    (41, [57, 60, 65, 64], [69, 72, 77, 76, 72, 69, 65, 72]),   # Fmaj7
    (48, [55, 60, 64, 71], [67, 72, 76, 79, 76, 72, 71, 76]),   # Cmaj7
    (43, [55, 59, 62, 67], [67, 71, 74, 79, 74, 71, 67, 74]),   # G
]


def lowpass(x, cutoff):
    """1 次ローパス(FFT で掛ける簡易版)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (f / cutoff) ** 2), len(x))


def add(buf, start, x, gain=1.0, pan=0.0):
    s = int(start * SR)
    if s >= buf.shape[1]:
        return
    e = min(s + len(x), buf.shape[1])
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[0, s:e] += x[:e - s] * gain * l
    buf[1, s:e] += x[:e - s] * gain * r


def pad_note(freq, dur):
    t = np.arange(int(dur * SR)) / SR
    x = sum(np.sin(2 * np.pi * freq * d * t + ph) for d, ph in [(0.997, 0.0), (1.0, 1.3), (1.004, 2.1)])
    x += 0.35 * np.sin(2 * np.pi * freq * 2 * t) + 0.12 * np.sin(2 * np.pi * freq * 3 * t)
    a, r = 0.9, 1.2
    env = np.minimum(1, t / a) * np.minimum(1, np.maximum(0, (dur - t) / r))
    return x * env / 4


def pluck(freq, dur=0.9):
    t = np.arange(int(dur * SR)) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.4 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 9) \
        + 0.15 * np.sin(2 * np.pi * freq * 3 * t) * np.exp(-t * 14)
    return x * np.exp(-t * 5.5) * np.minimum(1, t / 0.004)


def bass(freq, dur):
    t = np.arange(int(dur * SR)) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * freq * 2 * t)
    return x * np.minimum(1, t / 0.01) * np.exp(-t * 2.2) * np.minimum(1, (dur - t) / 0.05)


def kick():
    t = np.arange(int(0.28 * SR)) / SR
    f = 46 + 90 * np.exp(-t * 32)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 15)


def hat(rng):
    n = int(0.06 * SR)
    x = rng.standard_normal(n)
    x = x - lowpass(x, 7000)
    return x * np.exp(-np.arange(n) / SR * 70)


def generate(total):
    """total 秒のステレオ BGM (2, N) を返す(ピーク 1.0 に正規化)。"""
    rng = np.random.default_rng(7)
    n = int(total * SR)
    buf = np.zeros((2, n + SR * 3))
    bars = int(np.ceil(total / BAR)) + 1
    k, h = kick(), hat(rng)
    for b in range(bars):
        t0 = b * BAR
        root, chord, arp = CHORDS[(b // 2) % 4]
        if b % 2 == 0:
            for i, nn in enumerate(chord):
                add(buf, t0, pad_note(midi(nn), BAR * 2 + 0.8), 0.30, pan=(i - 1.5) * 0.35)
        for i in range(8):  # 8 分音符のアルペジオ
            if b < 1 and i % 2:
                continue
            nn = arp[i] + (12 if (b % 4 == 3 and i == 7) else 0)
            add(buf, t0 + i * BEAT / 2, pluck(midi(nn)), 0.20 * (1.0 if i % 2 == 0 else 0.7), pan=0.5 if i % 2 else -0.5)
            add(buf, t0 + i * BEAT / 2 + BEAT * 0.75, pluck(midi(nn)), 0.06, pan=-0.6 if i % 2 else 0.6)  # エコー
        add(buf, t0, bass(midi(root), BEAT * 1.8), 0.50)
        add(buf, t0 + BEAT * 2.5, bass(midi(root), BEAT * 1.2), 0.38)
        if b >= 4:      # 5 小節目からリズムを入れる
            add(buf, t0, k, 0.55); add(buf, t0 + BEAT * 2, k, 0.48)
            for i in range(4):
                add(buf, t0 + (i + 0.5) * BEAT, h, 0.10, pan=0.25)
    buf = buf[:, :n]
    buf = np.stack([lowpass(buf[0], 5200), lowpass(buf[1], 5200)])
    t = np.arange(n) / SR
    buf *= np.minimum(1, t / 1.2) * np.minimum(1, np.maximum(0, (total - t) / 2.5))
    return (buf / np.max(np.abs(buf))).astype(np.float32)


if __name__ == '__main__':
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    out = sys.argv[2] if len(sys.argv) > 2 else 'bgm.wav'
    x = generate(dur)
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x.T * 0.9 * 32767).astype(np.int16).tobytes())
    print('wrote', out)
