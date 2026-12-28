"""BGM を numpy だけで合成する（素材を使わないオリジナル、権利フリー）。

入力:  build/timeline.json（長さと、本編が始まる位置を読む）
出力:  build/bgm.wav（48kHz ステレオ）
"""
import json
import pathlib
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000
BPM = 112
BEAT = 60.0 / BPM
BAR = BEAT * 4
rng = np.random.default_rng(7)


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


# 王道進行 IV - V - iii - vi（Cメジャー）: 明るくて少し切ない定番の流れ
CHORDS = [
    {"root": 41, "notes": [65, 69, 72, 76]},   # Fmaj7
    {"root": 43, "notes": [67, 71, 74, 79]},   # G
    {"root": 40, "notes": [64, 67, 71, 74]},   # Em7
    {"root": 45, "notes": [69, 72, 76, 79]},   # Am7
]
ARP = [0, 2, 1, 3, 2, 1, 3, 2]                 # 8分音符のアルペジオ
MOTIF = [                                      # ベルのメロディ（拍, 音, 長さ）
    [(0, 76, 1.5), (1.5, 79, 0.5), (2, 81, 2)],
    [(0, 79, 1.5), (1.5, 74, 0.5), (2, 76, 2)],
    [(0, 76, 1), (1, 74, 1), (2, 71, 2)],
    [(0, 72, 1.5), (1.5, 76, 0.5), (2, 81, 2)],
]


def env_exp(n, decay):
    return np.exp(-np.arange(n) / SR * decay)


def pluck(midi, dur, bright=5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(midi)
    out = np.zeros(n)
    for h in range(1, bright + 1):
        out += np.sin(2 * np.pi * f * h * t) / h ** 1.6 * np.exp(-t * (5 + 2.5 * h))
    out[: 96] *= np.linspace(0, 1, 96)
    return out


def bell(midi, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(midi)
    out = (np.sin(2 * np.pi * f * t) * np.exp(-t * 2.4)
           + 0.35 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 4)
           + 0.18 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 7))
    out[: 144] *= np.linspace(0, 1, 144)
    return out


def pad(midi, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for cents in (-6, 0, 7):
        f = hz(midi) * 2 ** (cents / 1200)
        for h in (1, 2, 3, 4):
            out += np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) / h ** 2.2
    a, r = int(0.35 * SR), int(0.5 * SR)
    e = np.ones(n)
    e[:a] = np.linspace(0, 1, a) ** 2
    e[-r:] *= np.linspace(1, 0, r)
    return out * e / 3


def bass(midi, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(midi)
    out = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    e = np.minimum(1, np.arange(n) / 200) * np.exp(-t * 3.2)
    r = min(n, 600)
    e[-r:] *= np.linspace(1, 0, r)
    return out * e


def kick():
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    f = 46 + 95 * np.exp(-t * 38)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 15)


def hat(decay=75):
    n = int(0.07 * SR)
    x = rng.standard_normal(n)
    x = np.diff(np.diff(x, prepend=0), prepend=0)   # 高域だけ残す
    return x * env_exp(n, decay) * 0.25


def clap():
    n = int(0.2 * SR)
    x = rng.standard_normal(n)
    x = np.diff(x, prepend=0)
    k = np.ones(6) / 6
    x = np.convolve(x, k, mode="same")
    t = np.arange(n) / SR
    e = np.exp(-t * 26) + 0.6 * np.exp(-np.abs(t - 0.012) * 300)
    return x * e * 0.6


def main():
    tl = json.loads((ROOT / "build/timeline.json").read_text())
    total = tl["duration"]
    n_total = int(total * SR)
    L, R = np.zeros(n_total + SR), np.zeros(n_total + SR)

    def add(sig, t, gain=1.0, pan=0.0):
        i = int(t * SR)
        if i >= n_total:
            return
        sig = sig[: n_total + SR - i]
        L[i:i + len(sig)] += sig * gain * np.sqrt((1 - pan) / 2)
        R[i:i + len(sig)] += sig * gain * np.sqrt((1 + pan) / 2)

    n_bars = int(np.ceil(total / BAR))
    # 冒頭のフック（シーン1）はビートなしで静かに入り、本編からリズムを入れる
    beat_from = int(np.ceil(tl["scenes"][1]["start"] / BAR))
    outro_from = int(tl["scenes"][-1]["start"] / BAR) + 1
    K, H, C = kick(), hat(), clap()

    for b in range(n_bars):
        t0 = b * BAR
        ch = CHORDS[b % 4]
        full = beat_from <= b < outro_from
        # パッド
        for m in ch["notes"][:3]:
            add(pad(m - 12, BAR + 0.4), t0, 0.16, pan=0.0)
        # アルペジオ
        for i, idx in enumerate(ARP):
            m = ch["notes"][idx] + (12 if i % 4 == 3 else 0)
            g = 0.30 if full else 0.22
            add(pluck(m, 0.9), t0 + i * BEAT / 2, g * (1.0 if i % 2 == 0 else 0.75),
                pan=0.45 if i % 2 else -0.45)
            add(pluck(m, 0.6), t0 + i * BEAT / 2 + BEAT * 0.75, g * 0.22,
                pan=-0.6 if i % 2 else 0.6)   # かんたんなディレイ
        if full:
            # ベース
            for beat, length in ((0, 1.0), (1.5, 0.5), (2, 1.0), (3.5, 0.5)):
                add(bass(ch["root"] - 12 + 12, BEAT * length), t0 + beat * BEAT, 0.42)
            # ドラム
            for q in range(4):
                add(K, t0 + q * BEAT, 0.75)
                add(H, t0 + q * BEAT + BEAT / 2, 0.55, pan=0.2)
                if q in (1, 3):
                    add(C, t0 + q * BEAT, 0.42, pan=-0.1)
            for s in range(8):
                add(hat(140), t0 + s * BEAT / 2 + BEAT / 4, 0.16, pan=-0.3)
            # ベルのメロディ（後半の8小節ごとに入れて変化をつける）
            if (b - beat_from) % 8 >= 4:
                for beat, m, length in MOTIF[b % 4]:
                    add(bell(m, BEAT * length + 0.6), t0 + beat * BEAT, 0.20, pan=0.15)
        elif b >= outro_from:
            for beat, m, length in MOTIF[b % 4]:
                add(bell(m, BEAT * length + 0.8), t0 + beat * BEAT, 0.20, pan=0.15)
            add(K, t0, 0.5)

    L, R = L[:n_total], R[:n_total]
    fade_in, fade_out = int(0.25 * SR), int(2.2 * SR)
    for ch_ in (L, R):
        ch_[:fade_in] *= np.linspace(0, 1, fade_in)
        ch_[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.5
    st = np.stack([L, R], axis=1)
    st = np.tanh(st * 1.1)                       # やわらかいリミッター
    st = st / np.abs(st).max() * 0.7
    with wave.open(str(ROOT / "build/bgm.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    print(f"bgm {total:.2f}s, {n_bars} bars, beat from bar {beat_from}, outro from bar {outro_from}")


if __name__ == "__main__":
    main()
