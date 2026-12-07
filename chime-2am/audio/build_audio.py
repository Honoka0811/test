#!/usr/bin/env python3
"""深夜2時のチャイム: synthesise the whole soundtrack (48 kHz stereo) from code.

  python3 audio/build_audio.py            writes output/audio.wav and timeline.json
  python3 audio/build_audio.py --stems    also writes output/stems/*.wav (each layer alone)

Nothing is sampled or recorded: chimes, fluorescent hum, relay clicks, breathing, the scream,
the door slam, the fall, the handle rattle and the room tone are all generated here.
Levels follow the plan in README.md (bed about -27 LUFS momentary in the peephole view,
the scare about -7 LUFS momentary and -2.5 dBTP, nothing in the 0.65 s before it may start or change).
"""
import json
import os
import sys

import numpy as np
import scipy.signal as sg
from scipy.ndimage import uniform_filter1d
from scipy.io import wavfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import timeline as T  # noqa: E402

SR = T.SR
N = round(T.DUR * SR)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


# ---------------------------------------------------------------- helpers
def tt(n):
    return np.arange(n) / SR


def db(x):
    return 10 ** (x / 20)


def sos(kind, f, order=2):
    return sg.butter(order, f, btype=kind, fs=SR, output='sos')


def bp(x, lo, hi, order=2):
    return sg.sosfilt(sos('band', [lo, hi], order), x)


def lp(x, f, order=2):
    return sg.sosfilt(sos('low', f, order), x)


def hp(x, f, order=2):
    return sg.sosfilt(sos('high', f, order), x)


def reson(x, f, q, g=1.0):
    b, a = sg.iirpeak(f, q, fs=SR)
    return g * sg.lfilter(b, a, x)


def peaking(x, f0, gain_db, q):
    """Peaking EQ (RBJ biquad): gain_db around f0, unity elsewhere."""
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / SR
    al = np.sin(w0) / (2 * q)
    b = np.array([1 + al * A, -2 * np.cos(w0), 1 - al * A])
    a = np.array([1 + al / A, -2 * np.cos(w0), 1 - al / A])
    return sg.lfilter(b / a[0], a / a[0], x, axis=0)


def rc_ramp(n):
    return 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / max(n, 1))


def env_ar(n, attack, release, curve=1.0):
    """Raised-cosine attack and release (seconds) over n samples."""
    e = np.ones(n)
    a, r = min(int(attack * SR), n), min(int(release * SR), n)
    if a:
        e[:a] = rc_ramp(a) ** curve
    if r:
        e[n - r:] *= rc_ramp(r)[::-1] ** curve
    return e


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-12)


def peak_norm(x, peak_db):
    return x * db(peak_db) / (np.max(np.abs(x)) + 1e-12)


def true_peak(x):
    up = sg.resample_poly(x, 4, 1, axis=0)
    return 20 * np.log10(np.max(np.abs(up)) + 1e-12)


class Mix:
    def __init__(self):
        self.stems = {}

    def add(self, name, x, t0, gain_db=0.0, pan=0.0, width=None):
        """Add mono (n,) or stereo (n, 2) signal x at time t0 to stem `name`. pan -1 (left) .. +1 (right)."""
        buf = self.stems.setdefault(name, np.zeros((N, 2)))
        if x.ndim == 1:
            th = (pan + 1) * np.pi / 4
            x = np.stack([x * np.cos(th), x * np.sin(th)], axis=1) * np.sqrt(2)
        i0 = int(round(t0 * SR))
        if i0 < 0:
            x = x[-i0:]
            i0 = 0
        n = min(len(x), N - i0)
        if n > 0:
            buf[i0:i0 + n] += x[:n] * db(gain_db)

    def total(self):
        return sum(self.stems.values())


def reverb_ir(rt60, seconds=None, seed=0, damp=4000.0, predelay=0.004):
    rng = np.random.default_rng(seed)
    seconds = seconds or rt60 * 1.2
    n = int(seconds * SR)
    t = tt(n)
    decay = np.exp(-6.9 * t / rt60)
    ir = rng.standard_normal((n, 2)) * decay[:, None]
    ir = sg.sosfilt(sos('low', damp, 1), ir, axis=0)
    pd = int(predelay * SR)
    ir = np.concatenate([np.zeros((pd, 2)), ir])
    return ir / np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True))


def add_reverb(x, ir, wet_db):
    """x mono or stereo; returns stereo dry + wet."""
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    wet = np.stack([sg.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], axis=1)
    out = np.zeros_like(wet)
    out[:len(x)] += x
    return out + wet * db(wet_db)


def periodic_noise(n, shape, seed, channels=2):
    """Noise that loops seamlessly: filtered in the frequency domain on the whole (circular) buffer.
    shape(f) gives the amplitude response."""
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((n, channels))
    F = np.fft.rfft(w, axis=0)
    f = np.fft.rfftfreq(n, 1 / SR)
    F *= shape(f)[:, None]
    y = np.fft.irfft(F, n=n, axis=0)
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-12)


# ---------------------------------------------------------------- sound designs
def chime(gain_peak_db, seed):
    """Two struck-bar tones (ピン・ポーン), heard from the small indoor unit in the hallway."""
    dur = 2.6
    n = int(dur * SR)
    t = tt(n)
    out = np.zeros(n)
    rng = np.random.default_rng(seed)
    for f0, start, amp in ((784.0, 0.0, 1.0), (622.25, 0.55, 0.95)):
        i0 = int(start * SR)
        tl = t[:n - i0]
        x = np.zeros(len(tl))
        for ratio, a, tau in ((1.0, 1.0, 1.4), (2.756, 0.30, 0.45), (5.404, 0.10, 0.18), (8.933, 0.04, 0.08)):
            x += a * np.sin(2 * np.pi * f0 * ratio * tl + rng.uniform(0, 6.28)) * np.exp(-tl / tau)
        x *= np.minimum(1.0, tl / 0.0025)                                  # soft mallet
        tick = bp(rng.standard_normal(len(tl)), 2000, 7000) * np.exp(-tl / 0.002) * 0.25
        out[i0:] += amp * (x + tick)
    # small loudspeaker in a plastic box
    out = bp(out, 380, 7000, 2)
    out = out + reson(out, 1900, 2.0, 0.6)
    out = add_reverb(out, reverb_ir(0.55, seed=seed + 1, damp=5000), -11)
    return peak_norm(out, gain_peak_db)


def relay_click(seed=11):
    """A dry relay click and the tube going out; the same sample is used for every light."""
    n = int(0.12 * SR)
    t = tt(n)
    rng = np.random.default_rng(seed)
    burst = bp(rng.standard_normal(n), 1200, 9000) * np.exp(-t / 0.0018)
    body = reson(burst, 1450, 9, 1.0) + reson(burst, 3150, 12, 0.6)
    thunk = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.018) * 0.35
    x = burst * 0.6 + body + thunk
    x = lp(x, 5200, 2)                                                     # through the door
    return peak_norm(x, -16.0)


def button_click(seed=13):
    """The intercom button outside, pressed and let go: two small, hard plastic snaps (higher and drier than the relay
    that kills a light, so that the press at the door is not the sound that later marks the light-outs)."""
    r = np.random.default_rng(seed)
    n = int(0.16 * SR)
    out = np.zeros(n)
    for t0, g in ((0.0, 1.0), (0.07, 0.45)):                               # press, then release
        i0 = int(t0 * SR)
        tl = tt(n - i0)
        exc = bp(r.standard_normal(n - i0), 1500, 8000, 2) * np.exp(-tl / 0.0006)
        shell = reson(exc, 2450, 10, 1.0) + reson(exc, 3900, 14, 0.6) + 0.5 * exc
        body = np.sin(2 * np.pi * 430 * tl) * np.exp(-tl / 0.005) * 0.25
        out[i0:] += g * (shell / np.max(np.abs(shell)) + body)
    return peak_norm(lp(out, 6000, 2), -16.0)


def breath(kind, dur, seed, bright=1.0, attack=None):
    """Close breathing: band-passed noise through a couple of mouth resonances."""
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(n)
    if kind == 'in':
        x = bp(w, 650, 3800 * bright, 2)
        x = x + reson(x, 1750, 3, 0.8)
        e = env_ar(n, dur * 0.55, dur * 0.35, 1.3)
    elif kind == 'gasp':
        x = bp(w, 700, 5000, 2)
        x = x + reson(x, 1500, 4, 1.0) + reson(x, 2600, 5, 0.6)
        e = env_ar(n, 0.04, dur * 0.6, 1.0)
    else:  # exhale
        x = bp(w, 260, 1700 * bright, 2)
        x = x + reson(x, 520, 3, 0.7) + reson(x, 1150, 4, 0.5)
        e = env_ar(n, attack if attack is not None else min(0.15, dur * 0.25), dur * 0.45, 1.0)
    shake = 1.0 + 0.18 * np.sin(2 * np.pi * rng.uniform(5, 8) * tt(n) + rng.uniform(0, 6))
    return x * e * shake / (np.sqrt(np.mean((x * e) ** 2)) + 1e-12)


def wet_crackle(n, seed, rate=16.0, avoid=()):
    """Sparse wet clicks in someone's breathing (a slack, wet mouth): short damped chirps at random moments, never a
    rhythm. It is what makes the breathing on the far side of the door somebody else's (yours is dry and quick).
    No click starts from 0.25 s before to 0.30 s after a time in `avoid` (seconds from the start): the light-out relay
    clicks stay single, clean beats (a wet click right by one makes it sound doubled), whatever the level of the click.
    A skipped click still draws its random numbers, so the other clicks do not move."""
    r = np.random.default_rng(seed)
    out = np.zeros(n)
    tc = r.uniform(0.0, 0.1)
    while True:
        tc += r.exponential(1.0 / rate)
        i = int(tc * SR)
        L = int(r.uniform(0.006, 0.014) * SR)
        if i + L >= n:
            break
        tl = tt(L)
        f0 = r.uniform(550, 1300)
        ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.6 * tl / tl[-1])) / SR        # a bubble's pitch rises as it closes
        amp, decay = r.uniform(0.35, 1.0), r.uniform(0.002, 0.005)
        if any(-0.25 < tc - a < 0.30 for a in avoid):
            continue
        out[i:i + L] += amp * np.sin(ph) * np.exp(-tl / decay) * np.minimum(1.0, tl / 0.0004)
    # scaled by the level expected at this rate (mean square 3.55e-4 per click per second, over 10000 draws), not by the
    # level this draw happened to get: a draw with few clicks must not make each of them louder
    return out / np.sqrt(rate * 3.55e-4)


def hum_voice(k, seed):
    """One fluorescent fixture: 100 Hz buzz with its own harmonic balance (whole-film length, periodic)."""
    rng = np.random.default_rng(seed)
    t = tt(N)
    x = np.zeros(N)
    for h in range(1, 40):
        f = 100.0 * h
        if f > 7000:
            break
        a = (1.0 / h ** 1.15) * rng.uniform(0.5, 1.5) * (1.6 if h % 2 else 1.0)
        x += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
    # slow flicker of the arc (keeps it alive), exactly periodic over the film
    cycles = max(1, round(0.31 * T.DUR + k))
    x *= 1.0 + 0.06 * np.sin(2 * np.pi * cycles / T.DUR * t + k)
    return x / np.sqrt(np.mean(x ** 2))


def scream(dur, seed, mult=1.0, shift=0.0):
    """Rough synthetic scream: jittered harmonic source, a pitch break, subharmonics, breath, formants, 55-85 Hz roughness.
    It is still at full pitch on its last sample (the film cuts on its peak). shift moves this voice's breaks a little,
    so that the three voices do not break on the same sample."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = tt(n)
    k = dur / 0.9
    bt = np.array([0, 0.06, 0.25, 0.42, 0.43, 0.52, 0.53, 0.75, 0.9]) * k + np.array([0, 0, 1, 1, 1, 1, 1, 1, 0]) * shift
    bf = np.array([1100, 1650, 1900, 1800, 1250, 1250, 1850, 1800, 1650]) * mult
    f0 = np.interp(t, bt, bf)
    jn = lp(r.standard_normal(n), 300)
    jn /= jn.std()
    sd = np.where(((t > 0.40 * k) & (t < 0.55 * k)) | (t > 0.70 * k), 1.5, 0.4)
    f = f0 * 2 ** (jn * sd / 12)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.zeros(n)
    K = int(16000 / bf.max())
    for h in range(1, K + 1):
        x += np.sin(h * ph) / h ** 0.75
    sub = np.zeros(n)
    for h in range(1, 2 * K, 2):
        sub += np.sin(h * ph / 2) / h ** 0.75
    w = lp(((t > 0.30 * k) & (t < 0.55 * k)).astype(float), 50)
    x += 0.4 * w * sub
    x += 0.25 * bp(r.standard_normal(n), 2000, 8000) * np.sqrt(np.mean(x ** 2)) / 0.5
    y = sum(reson(x, fc, q, g) for fc, q, g in ((1150, 5, 1.0), (1700, 7, 0.7), (3000, 8, 0.5), (4000, 9, 0.32))) + 0.15 * x
    fm = np.interp(t, [0, dur], [55, 85])
    m = (0.5 * (1 + np.sin(2 * np.pi * np.cumsum(fm) / SR))) ** 2
    y *= 0.15 + 0.85 * m
    y *= np.minimum(1.0, t / 0.001)
    return y / np.max(np.abs(y))


def impact(dur, seed):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = tt(n)
    nz = bp(r.standard_normal(n), 300, 12000, 4)
    nz = nz + reson(nz, 3200, 0.8, 1.0)
    burst = nz * (np.exp(-t / 0.035) + 0.25 * np.exp(-t / 0.25))
    f = 45 + 75 * np.exp(-t / 0.06)
    th = np.tanh(4 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12))
    x = burst / np.max(np.abs(burst)) + 0.3 * th
    x[:24] *= rc_ramp(24)
    return x / np.max(np.abs(x))


def door_slam(dur, seed):
    """A head hitting a steel door: low panel modes plus a short metallic clang and the frame rattling."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = tt(n)
    exc = r.standard_normal(n) * np.exp(-t / 0.004)
    x = np.zeros(n)
    for f, tau, g in ((72, 0.55, 1.0), (118, 0.42, 0.9), (166, 0.35, 0.8), (243, 0.28, 0.6), (351, 0.20, 0.5), (507, 0.14, 0.35), (744, 0.10, 0.25)):
        x += g * np.sin(2 * np.pi * f * t + r.uniform(0, 6.28)) * np.exp(-t / tau)
    x *= np.minimum(1.0, t / 0.0008)
    clang = sum(reson(exc, f, 40, g) for f, g in ((1230, 1.0), (1870, 0.8), (2910, 0.6), (4620, 0.4)))
    rattle = bp(r.standard_normal(n), 2500, 9000) * (np.exp(-((t - 0.06) / 0.03) ** 2) + 0.6 * np.exp(-((t - 0.14) / 0.025) ** 2))
    y = x / np.max(np.abs(x)) + 0.5 * clang / (np.max(np.abs(clang)) + 1e-9) + 0.2 * rattle / (np.max(np.abs(rattle)) + 1e-9)
    return y / np.max(np.abs(y))


def cluster(dur, seed):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = tt(n)
    out = np.zeros(n)
    for f in (1244.5, 1318.5, 1396.9, 1480.0, 1568.0, 2489.0, 2637.0, 2793.8):
        drift = lp(r.standard_normal(n), 3)
        drift = drift / (drift.std() + 1e-12) * 15 / 1200
        ph = 2 * np.pi * np.cumsum(f * 2 ** drift) / SR + r.uniform(0, 6.28)
        # the same rising sawtooth, band-limited below 20 kHz (a naive one aliases into grit)
        out -= (2 / np.pi) * sum(np.sin(h * ph) / h for h in range(1, int(20000 / (f * 1.03)) + 1))
    car = np.interp(t, [0, 0.3, dur], [2300, 3400, 3400])
    jumps = np.zeros(n)
    i = int(0.3 * SR)
    while i < n:
        L = int(r.uniform(0.04, 0.09) * SR)
        jumps[i:i + L] = r.uniform(-600, 600)
        i += L
    car = car + lp(jumps, 200)
    idx = np.interp(t, [0, dur], [3, 8])
    # the FM screech is rendered at 8x and decimated (at 48 kHz its sidebands fold back as inharmonic fizz)
    OS = 8
    car8, idx8 = np.repeat(car, OS), np.repeat(idx, OS)
    t8 = np.arange(n * OS) / (SR * OS)
    mod8 = np.sin(2 * np.pi * np.cumsum(car8 * 1.414) / (SR * OS))
    screech = sg.resample_poly(np.sin(2 * np.pi * np.cumsum(car8) / (SR * OS) + idx8 * mod8)
                               * (0.1 + 0.9 * (0.5 * (1 + np.sin(2 * np.pi * 65 * t8))) ** 2), 1, OS)[:n]
    metal = sum(reson(r.standard_normal(n), f, 60) for f in (1730, 2410, 3170, 4390, 5870))
    y = 0.6 * out / np.max(np.abs(out)) + 0.6 * screech + 0.5 * metal / np.max(np.abs(metal))
    y = hp(y, 250, 2)
    return y / np.max(np.abs(y))


def body_thump(seed):
    """Landing on the genkan floor: a heavy low body, the floorboard knocking and the clothes slapping
    (the last two are what a phone speaker plays)."""
    r = np.random.default_rng(seed)
    n = int(0.6 * SR)
    t = tt(n)
    x = np.sin(2 * np.pi * (55 + 40 * np.exp(-t / 0.03)) * t) * np.exp(-t / 0.09)
    knock = reson(r.standard_normal(n) * np.exp(-t / 0.006), 190, 6, 1.0) + reson(r.standard_normal(n) * np.exp(-t / 0.004), 420, 8, 0.4)
    board = reson(r.standard_normal(n) * np.exp(-t / 0.003), 850, 5, 1.0) + reson(r.standard_normal(n) * np.exp(-t / 0.003), 1600, 6, 0.6)
    cloth = bp(r.standard_normal(n), 800, 4000) * np.exp(-t / 0.06)
    y = x + 0.6 * knock / np.max(np.abs(knock)) + 1.0 * board / np.max(np.abs(board)) + 0.6 * cloth / np.max(np.abs(cloth))
    return y / np.max(np.abs(y))


def rattle_hits(t0, t1, seed):
    """Irregular hit times of the lever handle being yanked from outside."""
    r = np.random.default_rng(seed)
    hits, t = [], t0
    while t < t1 - 0.04:
        hits.append(round(t, 4))
        t += r.uniform(0.075, 0.135)
    return hits


def rattle_hit(seed, strength=1.0):
    r = np.random.default_rng(seed)
    n = int(0.25 * SR)
    t = tt(n)
    exc = r.standard_normal(n) * np.exp(-t / 0.0015)
    metal = sum(reson(exc, f * r.uniform(0.97, 1.03), 45, g) for f, g in ((1120, 1.0), (2330, 0.8), (3710, 0.55), (5230, 0.35)))
    latch = bp(r.standard_normal(n), 3000, 10000) * np.exp(-t / 0.004)
    body = np.sin(2 * np.pi * r.uniform(95, 140) * t) * np.exp(-t / 0.06)
    # mostly metal and latch (what a phone speaker can play); the low thunk only underneath
    y = metal / np.max(np.abs(metal)) + 0.5 * latch / np.max(np.abs(latch)) + 0.35 * body * strength
    return y / np.max(np.abs(y)) * strength


def step_outside(seed):
    """A bare step on the corridor's vinyl, through the door: heel tick, a soft thud and a short scuff.
    The heel and the scuff (1-5 kHz) are what a phone speaker plays; the 80 Hz thud stays underneath."""
    r = np.random.default_rng(seed)
    n = int(0.3 * SR)
    t = tt(n)
    heel = bp(r.standard_normal(n), 1200, 5000, 2) * np.exp(-t / 0.008)
    heel = heel + reson(heel, 2200, 6, 0.8)
    thud = lp(r.standard_normal(n), 350, 2) * np.exp(-t / 0.05) + 0.6 * np.sin(2 * np.pi * 80 * t) * np.exp(-t / 0.05)
    scuff = bp(r.standard_normal(n), 1500, 5000, 2) * np.exp(-((t - 0.07) / 0.04) ** 2) * 0.5
    x = 0.6 * thud / np.max(np.abs(thud)) + 1.0 * heel / np.max(np.abs(heel)) + scuff
    x = lp(x, 5000, 2)
    return x / np.max(np.abs(x))


# ---------------------------------------------------------------- the film
def build():
    mix = Mix()
    t = tt(N)
    events = {}

    # --- room tone: seamless loop, a little brighter in the peephole view (ear at the door)
    room = periodic_noise(N, lambda f: np.where(f > 30, 1.0 / np.maximum(f, 30) ** 0.6, 0) * (1 / (1 + (f / 5000) ** 2)), seed=1)
    mix.add('room', room, 0.0, -52.0)

    # --- corridor hum through the door: six fixtures, quieter from inside the room
    view = ((t >= T.PUSH_END - 0.45) & (t < T.CUT)).astype(float)
    view = uniform_filter1d(view, int(0.35 * SR), mode='nearest')                      # ear comes to the door / leaves it
    view[t >= T.CUT] = 0.0
    voices = [hum_voice(k, 100 + k) for k in range(6)]
    dist = np.array(T.LIGHT_Z) + 0.8
    base = 1.0 / dist                                                # nearer fixtures louder
    on = np.array([[T.lights_on(x)[k] for x in t[::480]] for k in range(6)], float)   # 10 ms grid
    on = np.repeat(on, 480, axis=1)[:, :N]
    e_all = np.sum(base ** 2)
    e_now = np.sum((base[:, None] * on) ** 2, axis=0)
    comp = np.sqrt(e_all / np.maximum(e_now, 1e-9))                 # keep the bed level while tubes die
    comp = comp ** 1.15                                              # fewer tubes, same loudness (a bed that sinks would warn the viewer)
    hum = np.zeros(N)
    for k in range(6):
        g = base[k] * on[k] * comp
        g = uniform_filter1d(g, 96, mode='nearest')                  # 2 ms de-click
        hum += voices[k] * g
    # its buzz (above 1.5 kHz, up to about 2.9 kHz) is what a phone speaker plays; the far-side exhales (low-passed at
    # 1.4 kHz) reach only into its lower edge, the inhales (1.6 kHz) into its lower half. A little buzzier as fewer tubes
    # remain
    n_on = np.sum(on, axis=0)
    hum_bright = hp(hum, 1500, 2)
    hum = hum + hum_bright * (1.0 + np.clip((6 - n_on) / 4, 0, 1) * 0.8)
    hum = lp(hum, 2800, 2)                                          # through the steel door
    hum /= np.sqrt(np.mean(hum[(t > 2) & (t < 5)] ** 2))
    inside = db(-58.0)
    hum_env = inside + (db(-35.0) - inside) * view
    mix.add('hum', np.stack([hum * hum_env * 1.0, hum * hum_env * 0.94], axis=1), 0.0)

    # --- chimes
    mix.add('chime', chime(-12.0, 21), T.CHIME1, pan=-0.25)
    mix.add('chime', chime(-10.0, 22), T.CHIME2, pan=-0.15)
    # ... and the second time, the plastic snap of the button outside, right at the door, just before it rings
    mix.add('other', button_click(13), T.CHIME2 - 0.08, 0.0, pan=0.0)

    # --- light-outs: the same click every time (the safe signal)
    clk = relay_click()
    for c in T.CLICKS:
        mix.add('click', clk, c, pan=0.0)

    # --- your breathing (close, centre)
    B = lambda kind, t0, dur, gdb, seed, bright=1.0: mix.add('breath', breath(kind, dur, seed, bright), t0, gdb, pan=0.02)
    B('in', 0.85, 0.55, -40, 31)             # leaning in to the door; then you hold your breath at the peephole
    B('in', T.CHIME2 + 0.05, 0.35, -37, 33)  # the second chime: a startled intake
    for i, c in enumerate(T.CLICKS[:3]):     # after each harmless click: a small shaky exhale and a quick inhale
        B('out', c + (0.10, 0.16, 0.08)[i], (0.55, 0.48, 0.62)[i], (-38, -37, -39)[i], 40 + i)
        B('in', c + (0.80, 0.74, 0.86)[i], (0.35, 0.30, 0.38)[i], (-40, -43, -38)[i], 50 + i, (1.0, 0.8, 1.15)[i])
    # after the fourth click the exhale starts as usual but is long; the scream cuts it off
    # (its attack is done before the quiet window starts: nothing may begin or swell in there)
    long_out = breath('out', 1.4, 60, attack=0.04) * env_ar(int(1.4 * SR), 0.04, 0.01)
    long_out[int((T.HIT - T.CLICKS[3] - 0.0) * SR):] = 0.0
    mix.add('breath', long_out, T.CLICKS[3], -39, pan=0.02)
    # aftermath: a gasp as you land, held breath during the rattle, then shaky breathing that calms
    B('gasp', T.THUMP + 0.12, 0.30, -31, 70)
    B('out', T.RATTLE[1] + 0.15, 0.95, -36, 71)
    B('in', 13.85, 0.30, -39, 72)            # ... then you hold it while the steps go away
    B('out', 15.00, 0.55, -43, 73)

    # --- the other breathing, on the far side of the door (only audible with the ear at the door)
    t_b = T.PUSH_END + 0.2
    k = 0
    events['far_breath'] = []                        # (start, length, kind): the hump under the lens breathes with it
    # Seeds of the wet clicks, picked by search with a masking model (ERB bands; earphones at 65 dB SPL in silence; a
    # phone speaker, 500 Hz - 8 kHz, in a quiet bedroom (NC-25) at 58 and at 50 dB SPL, and two with less bass, 800 Hz -
    # 8 kHz and 1 - 8 kHz, at 58; four frame alignments). On earphones and on a phone at a normal level, every click that
    # could be heard (from 2 dB under its threshold up) has the breath under it audible too, by 1 dB or more, and in at
    # least half of the 5 ms frames from 50 ms before it to 10 ms after: a click heard alone reads as a digital tick. At
    # 50 dB SPL on the phone the breath is still audible under every click that is heard, but only just on the first
    # exhale: just under that (or at a normal level in a noisier room, or on open earbuds turned well down) its clear
    # clicks come without it, up to about 10 dB over their threshold, and at 45 dB SPL lone clicks come on all four
    # breaths. Also: pitches spread and at least 5 % apart, no even rhythm, none as your own inhales start, the loudest
    # click at about -32 dBFS (2 ms RMS). Exhales 7 and 7 clicks (6 and 4 of them audible on earphones and on a phone),
    # inhales 3 and 4 (all audible). A breath past these (a longer timeline) draws a seed of its own, not checked
    out_seeds, in_seeds = (1028, 61003), (3095, 1481)
    while t_b < T.HIT - 1.0:
        # brighter than it was (0.55, whose band stopped near 0.9 kHz): the band now reaches the door's low-pass at 1.4 kHz,
        # so a phone speaker plays the breath itself and not only the clicks on it; the low-pass keeps it muffled
        o = breath('out', 1.7, 200 + k, 0.85)
        n_o = len(o)
        # wet clicks riding on the exhale (it is not your breath: yours is dry and quick); none near a light-out (see
        # wet_crackle)
        s_o = out_seeds[k] if k < len(out_seeds) else 1141 + k
        o = o + 0.45 * wet_crackle(n_o, s_o, 6.0, [c - t_b for c in T.CLICKS]) * env_ar(n_o, 0.3, 0.9, 1.0)
        o = lp(o, 1400, 2)
        mix.add('other', o, t_b, -41, pan=0.0)
        events['far_breath'].append((round(t_b, 4), 1.7, 'out'))
        t_in = 4.6 if k == 0 else t_b + 2.2          # the first one under 「だれが押した？」, out of the second chime's ring
        i_ = breath('in', 1.2, 300 + k, 0.5)
        # the later inhale's clicks start 0.45 s after the third light-out
        s_i = in_seeds[k] if k < len(in_seeds) else 2525 + k
        i_ = lp(i_ + 0.30 * wet_crackle(len(i_), s_i, 4.0, [c - t_in for c in T.CLICKS]) * env_ar(len(i_), 0.4, 0.5, 1.0), 1600, 2)
        if t_in + 1.2 < T.QUIET[0]:
            # 3 dB up once the lights have started going out: the hum's buzz is brighter then, and it would cover it
            mix.add('other', i_, t_in, -40 if t_in >= T.CLICKS[0] else -43, pan=0.0)
            events['far_breath'].append((round(t_in, 4), 1.2, 'in'))
        t_b += 4.6
        k += 1

    # --- decoy: a slow beating drone that is shaped to peak at "zero" (two clicks after the hit), cut by the scream
    zero = T.CLICKS[3] + 2 * 1.3
    d0, d1 = T.CLICKS[0], T.HIT
    n_d = int((d1 - d0) * SR)
    td = tt(n_d)
    level = np.interp(d0 + td, [d0, zero], [-46.0, -30.0])
    drone = (np.sin(2 * np.pi * 46 * td) + np.sin(2 * np.pi * 49 * td) + 0.5 * np.sin(2 * np.pi * 92 * td) + 0.4 * np.sin(2 * np.pi * 98.2 * td)
             + 0.05 * np.sin(2 * np.pi * 2612 * td) + 0.04 * np.sin(2 * np.pi * 2619.5 * td))
    # dissonant upper partials of 46 Hz, each with a partner 2-5 Hz above: the same pitch, slow beats that never line up
    # (one shared beat read as a synth tremolo), in the range a phone speaker plays (the rest of the drone is below 100 Hz)
    up = sum((np.sin(2 * np.pi * 46 * h * td) + np.sin(2 * np.pi * (46 * h + dh) * td)) / h
             for h, dh in zip((13, 17, 19, 23, 29), (2.3, 2.9, 3.4, 4.1, 4.6)))
    drone = drone + 1.0 * np.sqrt(np.mean(drone ** 2)) * up / np.sqrt(np.mean(up ** 2))
    drone = drone / np.sqrt(np.mean(drone ** 2)) * db(level) * env_ar(n_d, 1.0, 0.0)
    mix.add('drone', np.stack([drone, drone * 0.97], axis=1), d0)

    # --- the scare
    dur = T.CUT - T.HIT
    n_s = int(dur * SR)
    ts = tt(n_s)
    st = impact(dur, 81)
    sl = door_slam(dur, 82)
    sc = scream(dur, 83) + 0.7 * scream(dur, 84, 1.045, shift=0.012) + 0.5 * scream(dur, 85, 0.957, shift=-0.010)
    sc /= np.max(np.abs(sc))
    cl = cluster(dur, 86)
    core = 1.35 * st + 0.45 * sl + 1.0 * sc
    side = 0.6 * cl
    # full force to the last sample: the film cuts on the scream's peak, then dead silence and the thump on the floor
    rough = 1.0 - 0.45 * np.clip((ts - 0.08) / 0.05, 0, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(np.interp(ts, [0, dur], [62, 78])) / SR))
    rough = rough * np.interp(ts, [0, dur - 0.15, dur], [1.0, 1.0, 1.4])
    scare = np.stack([(core + side * 0.9) * rough, (core + side * 1.1) * rough], axis=1)
    # saturation at 8x (at 48 kHz its harmonics fold back)
    scare = sg.resample_poly(np.tanh(1.6 * sg.resample_poly(scare, 8, 1, axis=0)), 1, 8, axis=0)[:n_s]
    fade = int(0.004 * SR)
    scare[-fade:] *= rc_ramp(fade)[::-1, None]
    # -2.5 dBTP of headroom for the platforms' re-encode. Measured with ffmpeg's AAC on the final file: at 48 kHz, 128 and
    # 96 kbps stay under full scale (about -0.5 dBTP at most); at 44.1 kHz, which some platforms convert to, 1 to 3
    # samples of the impact's first milliseconds go over even at 128 and 96 kbps (up to about +1 dBTP); at 64 kbps about
    # 10 to 30 samples go over at either rate. All are inside the impact's own distortion: clipped on playback, the error
    # stays under its masked threshold (masking model: about 28 dB under at 128 / 96 kbps, 14 at 64). These figures are
    # fragile: an inaudible change (white noise at -90 dBFS) put up to about 10 samples over at 48 kHz 128 / 96 kbps too
    # and cut the margins to about 20 and 10 dB. Measure again after any change in the mix
    scare = scare / (10 ** (true_peak(scare) / 20)) * db(-2.5)
    mix.add('scare', scare, T.HIT)

    # --- aftermath
    mix.add('after', body_thump(91), T.THUMP, -13.0, pan=0.0)
    n_r = int(1.6 * SR)
    tr = tt(n_r)
    # an unsteady ring (about +-0.7 %, enough to hear it waver), a weaker partial beating with it, inside a thin hiss
    tone = np.sin(2 * np.pi * 3180 * tr + 5.0 * np.sin(2 * np.pi * 4.7 * tr)) + 0.45 * np.sin(2 * np.pi * 3330 * tr)
    hiss = bp(np.random.default_rng(92).standard_normal(n_r), 2900, 3600, 2)
    ring = (tone / np.sqrt(np.mean(tone ** 2)) + 0.5 * hiss / np.sqrt(np.mean(hiss ** 2))) * 0.707 * np.exp(-tr / 0.5) * env_ar(n_r, 0.01, 0.2)
    mix.add('after', np.stack([ring, ring * 0.9], axis=1), T.CUT, -41.0)
    hits = rattle_hits(T.RATTLE[0], T.RATTLE[1], 95)
    ir_room = reverb_ir(0.42, seed=96, damp=4500)
    rat = np.zeros(int((T.RATTLE[1] - T.RATTLE[0] + 0.5) * SR))
    for i, h in enumerate(hits):
        x = rattle_hit(500 + i, 0.75 + 0.25 * ((i * 7) % 4) / 3)
        j = int((h - T.RATTLE[0]) * SR)
        rat[j:j + len(x)] += x[:len(rat) - j]
    rat = add_reverb(rat, ir_room, -9)
    # brighter (+6 dB around 3 kHz, where a phone speaker is loudest) and gently squashed (tanh at 8x, so its harmonics
    # do not fold back; about 2.4 dB off the peaks), so that at the same peak it is louder than both chimes on a phone too
    rat = peaking(rat, 3000, 6.0, 0.7)
    rat = sg.resample_poly(np.tanh(sg.resample_poly(rat / (np.max(np.abs(rat)) + 1e-12), 8, 1, axis=0)), 1, 8, axis=0)[:len(rat)]
    mix.add('after', peak_norm(rat, -3.0), T.RATTLE[0], pan=0.05)        # a second jolt, still well under the scare
    mix.add('after', step_outside(97), T.STEP_AWAY, -24.0, pan=0.1)       # soft, but a phone speaker has to carry them
    # the second step is further away: duller and quieter (each step is peak-normalised, so the gain alone did not do it)
    mix.add('after', lp(step_outside(98), 3000, 2), T.STEP_AWAY + 0.55, -28.0, pan=0.15)
    events['rattle_hits'] = hits

    out = mix.total()
    return out, mix.stems, events


def main():
    out, stems, events = build()
    os.makedirs(os.path.join(ROOT, 'output'), exist_ok=True)
    tp = true_peak(out)
    if not tp <= -2.0:                                   # (also refuses a NaN)
        raise SystemExit(f'true peak {tp:.2f} dBTP is too hot')
    wavfile.write(os.path.join(ROOT, 'output', 'audio.wav'), SR, (np.clip(out, -1, 1) * 32767).astype(np.int16))
    if '--stems' in sys.argv:
        os.makedirs(os.path.join(ROOT, 'output', 'stems'), exist_ok=True)
        for k, v in stems.items():
            wavfile.write(os.path.join(ROOT, 'output', 'stems', k + '.wav'), SR, (np.clip(v, -1, 1) * 32767).astype(np.int16))
    tl = {k: getattr(T, k) for k in dir(T) if k.isupper()}
    tl.update(events)
    json.dump(tl, open(os.path.join(ROOT, 'timeline.json'), 'w'), indent=1, ensure_ascii=False)
    print(f'wrote output/audio.wav ({len(out) / SR:.2f} s), true peak {tp:.2f} dBTP; {len(events["rattle_hits"])} rattle hits')


if __name__ == '__main__':
    main()
