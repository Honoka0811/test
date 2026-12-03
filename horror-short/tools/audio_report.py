# -*- coding: utf-8 -*-
"""音声レポート。wav / mp4 の音を解析し、数値(ラウドネス・ピーク・帯域別エネルギー・ステレオ相関)と
スペクトログラム / 波形の PNG を出す。耳で聴けないレビュー担当が音を「読む」ための道具。

使い方: python3 tools/audio_report.py input.(wav|mp4) outdir [--step 0.5]
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SR = 48000
BANDS = [('sub<120', 0, 120), ('low120-400', 120, 400), ('mid400-2k', 400, 2000), ('hi2k-8k', 2000, 8000), ('air>8k', 8000, 24000)]


def load(path):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-9))


def font(size):
    p = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
    return ImageFont.truetype(p, size) if os.path.exists(p) else ImageFont.load_default()


def loudness(path):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    tail = err[err.rfind('Summary:'):] if 'Summary:' in err else ''
    def g(pat):
        m = re.search(pat, tail)
        return float(m.group(1)) if m else None
    return {'integrated_lufs': g(r'I:\s+(-?[\d.]+) LUFS'), 'lra_lu': g(r'LRA:\s+(-?[\d.]+) LU'), 'true_peak_dbfs': g(r'Peak:\s+(-?[\d.]+) dBFS')}


def spectrogram(x, out, dur):
    """対数周波数スペクトログラム(L+R のモノラル和)に時間目盛りを付けて保存。"""
    mono = x.mean(axis=1)
    n, hop = 4096, 1024
    win = np.hanning(n)
    frames = 1 + max(0, (len(mono) - n) // hop)
    S = np.empty((frames, n // 2 + 1), dtype=np.float32)
    for i in range(frames):
        S[i] = np.abs(np.fft.rfft(mono[i * hop:i * hop + n] * win))
    S = db(S / (n / 4))
    freqs = np.fft.rfftfreq(n, 1 / SR)
    H, W = 560, 1500
    fy = np.geomspace(40, 20000, H)[::-1]
    idx = np.clip(np.searchsorted(freqs, fy), 0, len(freqs) - 1)
    tx = np.clip((np.linspace(0, frames - 1, W)).astype(int), 0, frames - 1)
    img = S[tx][:, idx].T
    v = np.clip((img + 90) / 80, 0, 1)
    rgb = np.stack([np.clip(v * 3 - 1.2, 0, 1), np.clip(v * 2.2 - 0.3, 0, 1) * (0.4 + 0.6 * v), np.clip(0.35 + v * 1.4, 0, 1) * (v > 0.02)], axis=-1)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    canvas = Image.new('RGB', (W + 90, H + 50), (18, 18, 22))
    canvas.paste(im, (80, 10))
    d = ImageDraw.Draw(canvas)
    f = font(16)
    for hz in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000):
        y = 10 + int(np.argmin(np.abs(fy - hz)))
        d.line([(74, y), (80, y)], fill=(200, 200, 200))
        d.text((6, y - 9), f'{hz if hz < 1000 else str(hz // 1000) + "k":>5}', font=f, fill=(210, 210, 210))
    step = 1 if dur <= 20 else 2 if dur <= 60 else 5
    for s in range(0, int(dur) + 1, step):
        xx = 80 + int(s / dur * W)
        d.line([(xx, H + 10), (xx, H + 18)], fill=(200, 200, 200))
        d.text((xx - 8, H + 22), f'{s}', font=f, fill=(210, 210, 210))
    canvas.save(out)


def waveform(x, out, dur):
    W, H = 1500, 300
    canvas = Image.new('RGB', (W + 90, 2 * H + 60), (18, 18, 22))
    d = ImageDraw.Draw(canvas)
    f = font(16)
    for ch, name in ((0, 'L'), (1, 'R')):
        y0 = 10 + ch * (H + 10)
        seg = np.array_split(x[:, ch], W)
        for i, s in enumerate(seg):
            if len(s) == 0:
                continue
            pk = float(np.max(np.abs(s)))
            rms = float(np.sqrt(np.mean(s ** 2)))
            cx = 80 + i
            d.line([(cx, y0 + H / 2 - pk * H / 2), (cx, y0 + H / 2 + pk * H / 2)], fill=(70, 110, 160))
            d.line([(cx, y0 + H / 2 - rms * H / 2), (cx, y0 + H / 2 + rms * H / 2)], fill=(150, 210, 255))
        d.text((30, y0 + H / 2 - 8), name, font=f, fill=(210, 210, 210))
    step = 1 if dur <= 20 else 2 if dur <= 60 else 5
    for s in range(0, int(dur) + 1, step):
        xx = 80 + int(s / dur * W)
        d.line([(xx, 2 * H + 24), (xx, 2 * H + 32)], fill=(200, 200, 200))
        d.text((xx - 8, 2 * H + 36), f'{s}', font=f, fill=(210, 210, 210))
    canvas.save(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('input')
    ap.add_argument('outdir')
    ap.add_argument('--step', type=float, default=0.5)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    x = load(a.input)
    dur = len(x) / SR
    rep = {'duration_s': round(dur, 3)}
    rep.update(loudness(a.input))
    rep['sample_peak_dbfs'] = round(float(db(np.max(np.abs(x)))), 2)
    rep['clipped_samples'] = int(np.sum(np.abs(x) >= 0.999))
    rep['dc_offset'] = [round(float(x[:, 0].mean()), 5), round(float(x[:, 1].mean()), 5)]
    c = np.corrcoef(x[:, 0], x[:, 1])[0, 1] if np.std(x[:, 0]) > 0 and np.std(x[:, 1]) > 0 else 1.0
    rep['stereo_correlation'] = round(float(c), 3)
    mono = x.mean(axis=1)
    rep['mono_fold_loss_db'] = round(float(db(np.sqrt(np.mean(mono ** 2))) - db(np.sqrt(np.mean(x ** 2)))), 2)

    # 帯域別・時間別の RMS(dBFS)
    hop = int(a.step * SR)
    rows = []
    for s in range(0, len(x) - hop + 1, hop):
        seg = x[s:s + hop]
        m = seg.mean(axis=1)
        spec = np.abs(np.fft.rfft(m * np.hanning(len(m)))) ** 2
        fr = np.fft.rfftfreq(len(m), 1 / SR)
        tot = spec.sum() + 1e-20
        rms = float(np.sqrt(np.mean(seg ** 2)))
        lr = float(db(np.sqrt(np.mean(seg[:, 0] ** 2))) - db(np.sqrt(np.mean(seg[:, 1] ** 2))))
        row = {'t': round(s / SR, 2), 'rms_db': round(float(db(rms)), 1), 'peak_db': round(float(db(np.max(np.abs(seg)))), 1), 'L-R_db': round(lr, 1)}
        for name, lo, hi in BANDS:
            frac = spec[(fr >= lo) & (fr < hi)].sum() / tot
            row[name] = round(float(10 * np.log10(max(frac, 1e-9))), 1)
        rows.append(row)
    rep['timeline'] = rows
    # 全体の帯域バランス
    spec = np.abs(np.fft.rfft(mono)) ** 2
    fr = np.fft.rfftfreq(len(mono), 1 / SR)
    tot = spec.sum() + 1e-20
    rep['band_energy_share_db'] = {name: round(float(10 * np.log10(max(spec[(fr >= lo) & (fr < hi)].sum() / tot, 1e-9))), 1) for name, lo, hi in BANDS}
    # 最大のレベル跳ね上がり(スケア候補)。直前 1 秒の平均 RMS との差
    r = np.array([q['rms_db'] for q in rows])
    jumps = []
    k = max(1, int(round(1.0 / a.step)))
    for i in range(k, len(r)):
        jumps.append((float(r[i] - np.mean(r[i - k:i])), rows[i]['t']))
    rep['biggest_level_jumps_db'] = [{'t': t, 'jump_db': round(j, 1)} for j, t in sorted(jumps, reverse=True)[:6]]

    spectrogram(x, os.path.join(a.outdir, 'spectrogram.png'), dur)
    waveform(x, os.path.join(a.outdir, 'waveform.png'), dur)
    with open(os.path.join(a.outdir, 'audio_report.json'), 'w') as fp:
        json.dump(rep, fp, ensure_ascii=False, indent=1)
    brief = {k: v for k, v in rep.items() if k != 'timeline'}
    print(json.dumps(brief, ensure_ascii=False, indent=1))
    print('t      rms    peak   L-R   ' + '  '.join(n for n, _, _ in BANDS))
    for q in rows:
        print(f"{q['t']:5.1f}  {q['rms_db']:6.1f} {q['peak_db']:6.1f} {q['L-R_db']:5.1f}   " + '  '.join(f"{q[n]:>{len(n)}.1f}" for n, _, _ in BANDS))
    print('wrote', os.path.join(a.outdir, 'spectrogram.png'), os.path.join(a.outdir, 'waveform.png'), os.path.join(a.outdir, 'audio_report.json'))
