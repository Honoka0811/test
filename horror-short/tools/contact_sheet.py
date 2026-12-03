# -*- coding: utf-8 -*-
"""レビュー用コンタクトシート。動画から一定間隔でフレームを抜き、タイムコード付きで 1 枚の PNG に並べる。

使い方:
  python3 tools/contact_sheet.py video.mp4 outdir [--every 0.5] [--cols 6] [--rows 3] [--from 0] [--to 99] [--gamma 1.0] [--thumb 300]
  python3 tools/contact_sheet.py video.mp4 outdir --stills 1.0,2.5,7.25   (原寸の静止画を書き出す)

--gamma 2.2 などを付けると暗部を持ち上げた「検査用」シートになる(実際の見え方ではない点に注意)。
"""
import argparse
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def font(size):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def grab(path, t, width=None):
    vf = [] if width is None else ['-vf', f'scale={width}:-2:flags=area']
    cmd = ['ffmpeg', '-loglevel', 'error', '-ss', f'{t:.4f}', '-i', path, '-frames:v', '1'] + vf + ['-f', 'image2pipe', '-c:v', 'png', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    import io
    return Image.open(io.BytesIO(raw)).convert('RGB')


def apply_gamma(im, g):
    if g == 1.0:
        return im
    a = np.asarray(im).astype(np.float32) / 255.0
    return Image.fromarray((np.power(a, 1.0 / g) * 255).astype(np.uint8))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('outdir')
    ap.add_argument('--every', type=float, default=0.5)
    ap.add_argument('--cols', type=int, default=6)
    ap.add_argument('--rows', type=int, default=3)
    ap.add_argument('--from', dest='t0', type=float, default=0.0)
    ap.add_argument('--to', dest='t1', type=float, default=None)
    ap.add_argument('--gamma', type=float, default=1.0)
    ap.add_argument('--thumb', type=int, default=300)
    ap.add_argument('--stills', default=None)
    ap.add_argument('--prefix', default='sheet')
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    dur = duration(a.video)

    if a.stills:
        for s in a.stills.split(','):
            t = float(s)
            im = apply_gamma(grab(a.video, t), a.gamma)
            f = os.path.join(a.outdir, f'still_{t:06.2f}' + ('' if a.gamma == 1.0 else f'_g{a.gamma}') + '.png')
            im.save(f)
            print('wrote', f)
        raise SystemExit(0)

    t1 = min(a.t1 if a.t1 is not None else dur, dur - 0.001)
    times = list(np.arange(a.t0, t1, a.every))
    per = a.cols * a.rows
    fnt = font(22)
    for si in range(0, len(times), per):
        chunk = times[si:si + per]
        thumbs = [apply_gamma(grab(a.video, t, a.thumb), a.gamma) for t in chunk]
        tw, th = thumbs[0].size
        pad, lab = 8, 30
        W = a.cols * (tw + pad) + pad
        H = a.rows * (th + lab + pad) + pad
        sheet = Image.new('RGB', (W, H), (40, 40, 46))
        d = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(zip(chunk, thumbs)):
            x = pad + (i % a.cols) * (tw + pad)
            y = pad + (i // a.cols) * (th + lab + pad)
            d.text((x + 2, y + 2), f'{t:6.2f}s', font=fnt, fill=(255, 220, 90))
            sheet.paste(im, (x, y + lab))
        f = os.path.join(a.outdir, f'{a.prefix}_{chunk[0]:06.2f}-{chunk[-1]:06.2f}' + ('' if a.gamma == 1.0 else f'_g{a.gamma}') + '.png')
        sheet.save(f)
        print('wrote', f, sheet.size)
