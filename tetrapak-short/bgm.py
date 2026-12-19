"""Generate an original, light pop BGM loop (stereo 44.1 kHz) with numpy.

Usage: python3 bgm.py <seconds>
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 112
BEAT = 60 / BPM
DUR = float(sys.argv[1])
OUT = Path(__file__).parent / "build" / "bgm.wav"
rng = np.random.default_rng(7)

n = int(DUR * SR)
L = np.zeros(n)
R = np.zeros(n)


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def add(sig, t, pan=0.0, gain=1.0):
    i = int(t * SR)
    if i >= n:
        return
    sig = sig[: n - i] * gain
    L[i : i + len(sig)] += sig * np.cos((pan + 1) * np.pi / 4)
    R[i : i + len(sig)] += sig * np.sin((pan + 1) * np.pi / 4)


def env(length, attack, decay):
    t = np.arange(int(length * SR)) / SR
    return np.minimum(t / attack, 1.0) * np.exp(-t / decay)


def marimba(midi, length=0.6):
    t = np.arange(int(length * SR)) / SR
    f = hz(midi)
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t / 0.03)
    return s * env(length, 0.002, 0.18)


def epiano(midi, length):
    t = np.arange(int(length * SR)) / SR
    f = hz(midi)
    mod = 1.2 * np.exp(-t / 0.4) * np.sin(2 * np.pi * f * t)
    s = np.sin(2 * np.pi * f * t + mod) * (1 + 0.003 * np.sin(2 * np.pi * 5 * t))
    return s * env(length, 0.01, 1.1) * np.minimum(1, (length - t) / 0.05)


def bass(midi, length):
    t = np.arange(int(length * SR)) / SR
    f = hz(midi)
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return np.tanh(1.5 * s) * env(length, 0.005, 0.5) * np.minimum(1, (length - t) / 0.02)


def kick():
    t = np.arange(int(0.3 * SR)) / SR
    f = 50 + 90 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)


def hat(length=0.05):
    noise = rng.standard_normal(int(length * SR))
    noise = np.diff(noise, prepend=0)  # crude high-pass
    return noise * env(length, 0.001, 0.015)


def clap():
    noise = rng.standard_normal(int(0.2 * SR))
    noise = np.diff(noise, prepend=0)
    return noise * env(0.2, 0.002, 0.05)


# F - C/E - Dm - Bb  /  F - C - Bb - C  (one chord per bar)
progression = [
    (41, [65, 69, 72]), (40, [64, 67, 72]), (38, [62, 65, 69]), (46, [62, 65, 70]),
    (41, [65, 69, 72]), (36, [64, 67, 72]), (46, [62, 65, 70]), (36, [64, 67, 70]),
]
arp = [0, 1, 2, 1, 2, 1, 0, 2]
melody = [  # (beat offset in bar, midi, beats) per chord index
    [(0, 77, 1), (1, 76, .5), (1.5, 77, .5), (2, 81, 1.5)],
    [(0, 79, 1), (1, 76, 1), (2, 72, 2)],
    [(0, 74, 1), (1, 77, .5), (1.5, 81, 1.5), (3, 79, 1)],
    [(0, 77, 2), (2, 74, 1), (3, 72, 1)],
    [(0, 77, 1), (1, 76, .5), (1.5, 77, .5), (2, 84, 1.5)],
    [(0, 81, 1), (1, 79, 1), (2, 76, 2)],
    [(0, 77, 1), (1, 79, .5), (1.5, 81, 1.5), (3, 79, 1)],
    [(0, 76, 2), (2, 79, 2)],
]

bar = 4 * BEAT
bars = int(np.ceil(DUR / bar))
for b in range(bars):
    t0 = b * bar
    root, chord = progression[b % len(progression)]
    intro = b < 2
    for c in chord:
        add(epiano(c - 12, bar), t0, pan=-0.2, gain=0.09)
    for k in range(8):
        add(marimba(chord[arp[k]] + 12, 0.5), t0 + k * BEAT / 2, pan=0.35, gain=0.10 if k % 2 == 0 else 0.07)
    if not intro:
        for k, beats in enumerate([1.5, 1.0, 1.5]):
            start = [0, 1.5, 2.5][k]
            add(bass(root, beats * BEAT * 0.9), t0 + start * BEAT, gain=0.22)
        for k in range(4):
            add(kick(), t0 + k * BEAT, gain=0.35 if k % 2 == 0 else 0.22)
        for k in (1, 3):
            add(clap(), t0 + k * BEAT, pan=0.1, gain=0.08)
        if b % 4 in (2, 3) or b >= 8:
            for off, m, beats in melody[b % len(melody)]:
                add(marimba(m, beats * BEAT + 0.3), t0 + off * BEAT, pan=-0.1, gain=0.08)
                add(epiano(m, beats * BEAT), t0 + off * BEAT, pan=-0.1, gain=0.03)
    for k in range(8):
        add(hat(), t0 + k * BEAT / 2 + (0.015 if k % 2 else 0), pan=0.5, gain=0.05 if k % 2 else 0.03)

# simple stereo echo for space
d = int(BEAT * 0.75 * SR)
L[d:] += 0.18 * R[:-d]
R[d:] += 0.18 * L[:-d]

mix = np.stack([L, R], axis=1)
t = np.arange(n) / SR
fade = np.minimum(1, t / 0.8) * np.clip((DUR - t) / 2.5, 0, 1)
mix *= fade[:, None]
mix = np.tanh(mix / np.abs(mix).max() * 1.2) * 0.85
OUT.parent.mkdir(exist_ok=True)
with wave.open(str(OUT), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print(f"wrote {OUT} ({DUR:.1f}s)")
