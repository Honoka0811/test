"""オリジナルBGMを numpy で合成する（ゆるかわ系ポップ, 120BPM, 王道進行 IV-V-iii-vi）。
usage: python3 bgm.py out.wav seconds
"""
import sys, wave
import numpy as np

SR = 48000
OUT = sys.argv[1]
DUR = float(sys.argv[2])
BPM = 120
BEAT = 60 / BPM
BAR = BEAT * 4
N = int(SR * (DUR + 2))
L = np.zeros(N); R = np.zeros(N)
rng = np.random.default_rng(7)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(sig, t0, pan=0.0, gain=1.0):
    i = int(t0 * SR)
    if i >= N:
        return
    sig = sig[: N - i] * gain
    L[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 - pan))
    R[i:i + len(sig)] += sig * np.sqrt(0.5 * (1 + pan))


def tone(f, dur, harm=(1, .3, .1), attack=.005, decay=.3, release=.05):
    t = np.arange(int(SR * dur)) / SR
    s = sum(a * np.sin(2 * np.pi * f * (k + 1) * t) for k, a in enumerate(harm))
    env = np.minimum(t / attack, 1) * np.exp(-t / decay)
    tail = np.clip((dur - t) / release, 0, 1)
    return s * env * tail


def pad(freqs, dur):
    t = np.arange(int(SR * dur)) / SR
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.12, 0.12):
            ff = f * 2 ** (det / 12)
            s += sum((0.5 / k) * np.sin(2 * np.pi * ff * k * t + k) for k in range(1, 5))
    env = np.minimum(t / 0.4, 1) * np.clip((dur - t) / 0.4, 0, 1)
    return s * env / (len(freqs) * 2)


def kick():
    t = np.arange(int(SR * .35)) / SR
    f = 45 + 90 * np.exp(-t / .04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .12)


def noise_hit(dur, decay, hp=True):
    n = rng.standard_normal(int(SR * dur))
    if hp:
        n = np.diff(n, prepend=0)
    t = np.arange(len(n)) / SR
    return n * np.exp(-t / decay)


def clap():
    n = rng.standard_normal(int(SR * .25))
    # 簡易バンドパス
    n = np.convolve(n, np.ones(6) / 6, mode="same")
    n = np.diff(n, prepend=0)
    t = np.arange(len(n)) / SR
    return n * np.exp(-t / .06) * 3


# 王道進行: Fmaj7 - G6 - Em7 - Am7  (MIDI)
CHORDS = [
    (53, [65, 69, 72, 76]),
    (55, [67, 71, 74, 76]),
    (52, [64, 67, 71, 74]),
    (57, [64, 69, 72, 76]),
]
# かわいいベルのメロディ（1拍=1マス, None=休み）
MELODY = [
    [81, None, 79, 77, 76, None, 77, 79],
    [79, None, 76, 74, 74, None, 72, 74],
    [76, None, 79, None, 83, 81, 79, 76],
    [77, 76, 72, None, 72, 74, 76, None],
]

nbars = int(DUR / BAR) + 1
for b in range(nbars):
    t0 = b * BAR
    root, ch = CHORDS[b % 4]
    intro = b < 2
    add(pad([hz(m) for m in ch], BAR + 0.3), t0, gain=0.10)
    # ベース
    for beat, ln in ((0, 1.4), (1.5, .45), (2, 1.4), (3.5, .45)):
        if intro and beat > 0:
            continue
        add(tone(hz(root - 12), ln * BEAT, harm=(1, .5, .2), decay=.5), t0 + beat * BEAT, gain=.28)
    # アルペジオ（8分）
    arp = ch + [m + 12 for m in ch]
    order = [0, 2, 1, 3, 4, 3, 5, 6]
    for k in range(8):
        f = hz(arp[order[k]])
        add(tone(f, .5, harm=(1, .4, .15, .05), decay=.18), t0 + k * BEAT / 2,
            pan=(-.35 if k % 2 else .35), gain=.09)
        add(tone(f, .5, harm=(1, .4), decay=.18), t0 + k * BEAT / 2 + .375,
            pan=(.5 if k % 2 else -.5), gain=.035)  # ディレイ
    if intro:
        continue
    # ドラム
    for beat in range(4):
        tb = t0 + beat * BEAT
        if beat in (0, 2):
            add(kick(), tb, gain=.5)
        else:
            add(clap(), tb, gain=.06)
        for h in (0, .5):
            add(noise_hit(.06, .015), tb + h * BEAT, pan=.2, gain=.05 if h else .03)
    if b % 4 == 3:  # フィル
        add(kick(), t0 + 3.5 * BEAT, gain=.35)
    # メロディ（4小節目以降、8小節中4小節で鳴らす）
    if b >= 4 and (b // 4) % 2 == 1:
        for k, m in enumerate(MELODY[b % 4]):
            if m is None:
                continue
            add(tone(hz(m), .6, harm=(1, .25, .25, 0, .1), decay=.35, attack=.01), t0 + k * BEAT / 2,
                gain=.09)

mix = np.stack([L, R], 1)[: int(SR * DUR)]
# フェードイン/アウト
fi = int(SR * .5); fo = int(SR * 3)
mix[:fi] *= np.linspace(0, 1, fi)[:, None]
mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
mix = np.tanh(mix / np.abs(mix).max() * 1.2) * 0.85
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("bgm", OUT, DUR)
