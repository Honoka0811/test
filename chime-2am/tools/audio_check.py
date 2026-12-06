#!/usr/bin/env python3
"""Measure the soundtrack against the plan (we cannot listen, so we measure).

  python3 tools/audio_check.py output/audio.wav        (or the final .mp4)

Prints: integrated loudness, momentary (400 ms) levels per section, the step into the scare,
the rise time, flatness of the quiet window before the hit, the scare's spectrum and roughness, true peak.
"""
import json, os, subprocess, sys
import numpy as np
import scipy.signal as sg

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import timeline as T  # noqa: E402

SR = 48000


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def k_weight(x):
    # BS.1770 pre-filter (high shelf) + RLB high-pass, coefficients for 48 kHz
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return sg.lfilter(b2, a2, sg.lfilter(b1, a1, x, axis=0), axis=0)


def loud_series(xk, win, hop):
    p = np.sum(xk ** 2, axis=1)
    c = np.concatenate([[0], np.cumsum(p)])
    n = int(win * SR); h = int(hop * SR)
    starts = np.arange(0, len(p) - n + 1, h)
    e = (c[starts + n] - c[starts]) / n
    return starts / SR, -0.691 + 10 * np.log10(e + 1e-15)


def lufs(xk, t0, t1):
    seg = xk[int(t0 * SR):int(t1 * SR)]
    return -0.691 + 10 * np.log10(np.mean(np.sum(seg ** 2, axis=1)) + 1e-15)


def main():
    x = load(sys.argv[1])
    xk = k_weight(x)
    out = {}
    ts, m = loud_series(xk, 0.4, 0.01)
    def mmax(a, b):
        sel = (ts >= a) & (ts + 0.4 <= b)
        return float(np.max(m[sel])) if sel.any() else float('nan')
    def mmed(a, b):
        sel = (ts >= a) & (ts + 0.4 <= b)
        return float(np.median(m[sel])) if sel.any() else float('nan')
    out['momentary_max_by_section'] = {
        'opening (chime 1)': round(mmax(0.0, 1.3), 1),
        'peephole bed before chime 2': round(mmed(1.4, 3.5), 1),
        'chime 2': round(mmax(3.5, 5.0), 1),            # both notes (the second rings from 4.15 s)
        'bed during the light-outs (median)': round(mmed(5.9, 9.8), 1),
        'quiet window': round(mmed(T.HIT - 0.65, T.HIT), 1),
        'scare': round(mmax(T.HIT - 0.05, T.CUT + 0.05), 1),
        'rattle': round(mmax(T.RATTLE[0], T.RATTLE[1] + 0.2), 1),
        'ending': round(mmed(13.0, T.DUR), 1),
    }
    hit = int(T.HIT * SR)
    out['step_db (first 50 ms of the hit vs the 500 ms before)'] = round(lufs(xk, T.HIT, T.HIT + 0.05) - lufs(xk, T.HIT - 0.5, T.HIT), 1)
    env = np.sqrt(np.convolve(np.sum(x ** 2, axis=1), np.ones(48) / 48, mode='same'))
    seg = env[hit - 480: hit + 480]
    pk = seg.max()
    i10 = np.argmax(seg > 0.1 * pk); i90 = np.argmax(seg > 0.9 * pk)
    out['rise_10_90_ms'] = round((i90 - i10) / SR * 1000, 2)
    onset = np.argmax(env[hit - 4800: hit + 4800] > 10 ** (-20 / 20)) - 4800
    out['onset_vs_hit_ms (negative = sound leads picture)'] = round(onset / SR * 1000, 2)
    w = env[int((T.HIT - 0.5) * SR): int((T.HIT - 0.03) * SR)]
    # 10 ms blocks: the fluorescent hum repeats every 10 ms, so shorter blocks only measure its phase
    blocks = 20 * np.log10(np.array([np.sqrt(np.mean(w[i:i + 480] ** 2)) for i in range(0, len(w) - 480, 480)]) + 1e-12)
    med = np.median(blocks)
    out['quiet_window_10ms_blocks_dB_vs_median (max up, max down)'] = [round(float(blocks.max() - med), 1), round(float(med - blocks.min()), 1)]
    sc = x[hit: hit + int(0.4 * SR)].mean(axis=1)
    f, P = sg.welch(sc, SR, nperseg=4096)
    out['scare_centroid_hz'] = int(np.sum(f * P) / np.sum(P))
    out['scare_share_1_6khz'] = round(float(np.sum(P[(f >= 1000) & (f <= 6000)]) / np.sum(P)), 2)
    hpk = k_weight(sg.sosfilt(sg.butter(4, 400, 'high', fs=SR, output='sos'), x[hit: hit + int(0.4 * SR)], axis=0))
    out['scare_loss_after_400hz_highpass_db'] = round(lufs(xk[hit:], 0, 0.4) - (-0.691 + 10 * np.log10(np.mean(np.sum(hpk ** 2, axis=1)))), 1)
    e = np.abs(sg.hilbert(x[hit + int(0.1 * SR): int(T.CUT * SR)].mean(axis=1)))   # the scream, up to the cut
    e = sg.resample_poly(e, 1, 48)
    fe, Pe = sg.periodogram(e - e.mean(), 1000)
    out['scare_roughness_share_30_150hz'] = round(float(np.sum(Pe[(fe >= 30) & (fe <= 150)]) / np.sum(Pe[(fe >= 1) & (fe <= 300)])), 2)
    up = sg.resample_poly(x, 4, 1, axis=0)
    out['true_peak_dbtp'] = round(20 * np.log10(np.max(np.abs(up))), 2)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', sys.argv[1], '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    lines = [l.strip() for l in r.splitlines() if l.strip().startswith(('I:', 'LRA:'))]
    out['ebur128'] = lines[-2:]
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
