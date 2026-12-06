#!/usr/bin/env python3
"""深夜2時のチャイム: composite every frame from the rendered plates, the face sprites and the text, and encode.

  python3 compose.py                         all frames -> output/video.mp4
  python3 compose.py --stills 0.5,5,10.5     only these times -> output/stills/*.png
  python3 compose.py --frames 300-345        only these frames (stills)
  options: --face DIR (24 sprites anim_00..23.png; default face/frames, made by face/make.sh) --workers 3

The picture is built in linear light (plates are linear HDR renders; the face sprites are decoded from sRGB),
tone mapped and encoded to sRGB once, then given grain. The text is laid on in the same linear image.
"""
import argparse
import glob
import json
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import timeline as T  # noqa: E402

W, H = 1080, 1920
LC = (540, 820)            # centre of the peephole circle on screen
LR = 470                   # its radius
EXP_COR = 0.80             # exposure of the corridor plates
EXP_INT = 32.0             # exposure of the genkan plates (a dark room, eyes adapted)
FONT = os.path.join(ROOT, 'assets', 'fonts', 'NotoSansJP-VF.ttf')

A = {}                     # assets, loaded once per worker


# ---------------------------------------------------------------- loading
def load_f32(path):
    meta = json.load(open(path[:-4] + '.json'))
    x = np.fromfile(path, np.float32).reshape(meta['height'], meta['width'], 4)
    return x, meta


def load_sprite(path):
    a = np.asarray(Image.open(path).convert('RGBA')).astype(np.float32) / 255.0
    a[..., :3] *= a[..., 3:4]                         # premultiplied, display-referred
    return a


def mouth_centre(spr):
    """Centre of the dark open mouth (opaque, very dark pixels below the eyes)."""
    lum = spr[..., :3].mean(-1)
    al = spr[..., 3]
    m = (al > 0.9) & (lum < 0.06)
    m[:1000] = False
    ys, xs = np.nonzero(m)
    if len(xs) < 200:
        return (800.0, 1350.0)
    return (float(np.median(xs)), float(np.median(ys)))


def init(face_dir):
    jobs = json.load(open(os.path.join(ROOT, 'output', 'jobs', 'camera.json')))
    A['cam'] = jobs
    A['tl'] = json.load(open(os.path.join(ROOT, 'timeline.json')))
    A['states'] = [load_f32(os.path.join(ROOT, 'output', 'plates', 'corridor', f'S{i}.f32'))[0] for i in range(5)]
    A['head'] = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'output', 'plates', 'head', 'H*.f32'))):
        x, meta = load_f32(p)
        A['head'][int(os.path.basename(p)[1:4])] = (x, meta['rect'])
    A['interior_dir'] = os.path.join(ROOT, 'output', 'plates', 'interior')
    # how lit the peephole is in each genkan frame (1 in the opening; 0 while something outside covers it; 1 again at the end)
    A['peep'] = {int(j['name'][1:]): j['uniforms']['uPeep'] for j in json.load(open(os.path.join(ROOT, 'output', 'jobs', 'interior.json')))}
    A['face'], A['mouth'] = [], []
    for p in sorted(glob.glob(os.path.join(face_dir, 'anim_*.png'))):
        spr = load_sprite(p)
        A['mouth'].append(mouth_centre(spr))
        # kept as 8-bit premultiplied RGBA (24 float sprites would cost 1.2 GB per worker)
        A['face'].append(Image.fromarray((np.clip(spr, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA'))
    A['text'] = build_texts()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # grain at 30 % on the black surround of the peephole (it only costs bitrate there); it drops within 3 px of the circle,
    # as on the push-in (a wider ramp left a ring of grain around the lens from the cut into the peephole on)
    A['grain_lens'] = 1.0 - 0.7 * np.clip((np.sqrt((xx - LC[0]) ** 2 + (yy - LC[1]) ** 2) - LR) / 3.0, 0, 1)
    yy, xx = np.mgrid[0:940, 0:940].astype(np.float32)
    A['lens_r'] = np.sqrt((xx - 469.5) ** 2 + (yy - 469.5) ** 2) / 470.0
    A['dust'] = make_dust()
    # the corridor as the lens shows it at the start (pasted into the peephole during the push-in)
    A['lens0'] = lens_look(A['states'][0][..., :3], 0.0, hump_height(0.0))
    # where the push-in leaves the lens on its last frame: the corridor view settles from there onto LC
    last = round(T.PUSH_END * T.FPS) - 1
    d = find_disc(load_f32(os.path.join(A['interior_dir'], f'I{last:03d}.f32'))[0][..., :3], A['cam']['poses'][str(last)])
    A['settle'] = (d[0] - LC[0], d[1] - LC[1]) if d else (0.0, 0.0)


# ---------------------------------------------------------------- tone and grade
def tonemap(x):
    """ACES-like filmic curve on linear light -> display-linear 0..1."""
    x = np.maximum(x, 0)
    return np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)


def to_srgb(y):
    y = np.clip(y, 0, 1)
    return np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(y, 1 / 2.4) - 0.055)


def from_srgb(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def bloom(lin, thresh, strength, sigma):
    """Soft glow around bright light (computed at quarter size: 4 x 4 means, so thin tube edges do not alias as the view
    sways, and enlarged bilinearly, so the glow has no 4-pixel blocks). Exact only when both sides are multiples of 4, as
    both uses are (the 940 x 940 lens, the 1080 x 1920 frame); any other size is refused rather than given a wrong edge."""
    h, w = lin.shape[:2]
    assert h % 4 == 0 and w % 4 == 0, f'bloom() needs sides that are multiples of 4, got {w} x {h}'
    hi = np.maximum(lin - thresh, 0)
    small = hi.reshape(h // 4, 4, w // 4, 4, -1).mean((1, 3))
    small = np.stack([ndimage.gaussian_filter(small[..., c], sigma / 4) for c in range(3)], -1)
    up = ndimage.zoom(small, (4, 4, 1), order=1, mode='nearest', grid_mode=True)
    return lin + strength * up


def grain(v, f, sigma, size=2, mask=None):
    """Film/sensor grain on a display-encoded (sRGB) image, so that it never swamps the shadows.
    Each frame's grain is the sum of four noise fields, three of them shared with the previous frame, so a pixel does not
    jump at full grain amplitude from frame to frame (single-pixel flicker is what photosensitivity checks count), and the
    cells are soft-edged. Both keep the grain from turning into blocks when the platforms re-encode at 3-6 Mbit/s.
    mask (H x W, 0..1) scales it, e.g. down on the black surround of the peephole, where it only costs bitrate."""
    h, w = v.shape[0] // size + 1, v.shape[1] // size + 1

    def field(n):
        r = np.random.default_rng(1000 + n)
        return r.normal(0, 1, (h, w)).astype(np.float32), r.normal(0, 0.30, (h, w, 3)).astype(np.float32)
    fs = [field((f - i) % T.NFRAMES) for i in range(4)]
    lum = sum(l for l, _ in fs) / 2.0
    chroma = sum(c for _, c in fs) / 2.0
    lum = np.repeat(np.repeat(lum, size, 0), size, 1)[:v.shape[0], :v.shape[1]]
    chroma = np.repeat(np.repeat(chroma, size, 0), size, 1)[:v.shape[0], :v.shape[1]]
    lum = ndimage.gaussian_filter(lum, 0.8)
    lum = (lum / lum.std())[..., None]
    chroma = ndimage.gaussian_filter(chroma, (0.8, 0.8, 0))
    chroma = chroma * (0.30 / chroma.std())
    amp = sigma * (0.7 + 0.3 * (1 - v.mean(-1, keepdims=True)))
    if mask is not None:
        amp = amp * mask[..., None]
    return np.clip(v + amp * (lum + chroma), 0, 1)


def make_dust():
    """A few specks and a hair on the peephole lens (fixed for the whole film)."""
    rng = np.random.default_rng(7)
    d = np.ones((940, 940), np.float32)
    yy, xx = np.mgrid[0:940, 0:940].astype(np.float32)
    for _ in range(9):
        cx, cy, r = rng.uniform(150, 790), rng.uniform(150, 790), rng.uniform(4, 14)
        d *= 1 - 0.22 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))
    t = np.linspace(0, 1, 400)
    hx, hy = 640 + 120 * t + 18 * np.sin(t * 7), 230 + 60 * t + 25 * np.sin(t * 4)
    hair = np.zeros((940, 940), np.float32)
    hair[np.clip(hy.astype(int), 0, 939), np.clip(hx.astype(int), 0, 939)] = 1
    hair = ndimage.gaussian_filter(hair, 1.2)
    d *= 1 - 0.5 * hair / (hair.max() + 1e-6)
    return d


# ---------------------------------------------------------------- text
def text_image(lines, size, weight=850, spacing=1.22, color=(240, 240, 236), shadow=0.85):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_axes([weight])
    widths = [f.getbbox(l)[2] - f.getbbox(l)[0] for l in lines]
    w = max(widths) + 80
    lh = int(size * spacing)
    h = lh * len(lines) + 80
    alpha = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(alpha)
    for i, l in enumerate(lines):
        bb = f.getbbox(l)
        d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], 40 + i * lh - bb[1] + (lh - size) / 2), l, font=f, fill=255)
    a = np.asarray(alpha).astype(np.float32) / 255
    # centre each line by its ink: a trailing 、 or 。 has a full advance but little ink, which pushes a line left of centre
    for i in range(len(lines)):
        r0, r1 = (0 if i == 0 else 40 + i * lh), (h if i == len(lines) - 1 else 40 + (i + 1) * lh)
        cols = np.nonzero(a[r0:r1].max(0) > 0.02)[0]
        if len(cols):
            d_ = int(round(w / 2 - (cols[0] + cols[-1] + 1) / 2))
            band = np.zeros_like(a[r0:r1])
            if d_ > 0:
                band[:, d_:] = a[r0:r1, :-d_]
            elif d_ < 0:
                band[:, :d_] = a[r0:r1, -d_:]
            else:
                band = a[r0:r1]
            a[r0:r1] = band
    sh = ndimage.gaussian_filter(ndimage.maximum_filter(a, size=5), 6) * shadow
    rgb = np.ones((h, w, 3), np.float32) * (np.array(color, np.float32) / 255)
    out_a = a + sh * (1 - a)
    out_rgb = rgb * a[..., None]                       # premultiplied: text colour over a black shadow
    return np.dstack([out_rgb, out_a])


def build_texts():
    return {
        'hook': text_image(['深夜2時、', 'チャイムが鳴った。'], 92),
        'pinpon1': text_image(['ピンポーン'], 54, 700, color=(215, 215, 210)),
        'nobody': text_image(['のぞいた。だれもいない。'], 64),
        'pinpon2': text_image(['ピンポーン'], 62, 750, color=(225, 225, 220)),
        'who': text_image(['……じゃあ今、', 'だれが押した？'], 66),
        'standing': text_image(['奥に、なにか立ってる。'], 68),
        'four': text_image(['明かり、あと4つ。'], 86),
        'three': text_image(['あと、3つ。'], 96),
        'two': text_image(['あと、2つ。'], 96),
        'gacha': text_image(['ガチャガチャガチャ'], 70, 800),
        'lock': text_image(['……カギ、かけたっけ。'], 68),
    }


def over(dst, src, x, y, alpha=1.0):
    """Premultiplied src over dst (display-referred), top-left at (x, y); clipped."""
    h, w = src.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:4] * alpha
    dst[y0:y1, x0:x1] = s[..., :3] * alpha + dst[y0:y1, x0:x1] * (1 - a)


def fade(t, t0, t1, fin=0.12, fout=0.15):
    if t1 is None:
        t1 = 1e9
    if t < t0 or t >= t1:
        return 0.0
    return min(1.0, (t - t0) / fin if fin else 1.0, (t1 - t) / fout if fout else 1.0)


def put_text(img, key, t, t0, t1, cy, shake=0.0, fin=0.12, fout=0.15, seed=0, dx=0, rot=0.0, smear=0.0):
    a = fade(t, t0, t1, fin, fout)
    if a <= 0:
        return
    src = A['text'][key]
    if rot or smear:
        pil = Image.fromarray((np.clip(src, 0, 1) * 255).astype(np.uint8), 'RGBA')
        if rot:
            pil = pil.rotate(rot, resample=Image.BICUBIC, expand=True)
        src = np.asarray(pil).astype(np.float32) / 255
        if smear:
            src = ndimage.uniform_filter1d(src, int(smear), axis=1)
    ox = oy = 0
    if shake:
        r = np.random.default_rng(int(t * 30) * 31 + seed)
        ox, oy = r.uniform(-shake, shake), r.uniform(-shake, shake)
    over(img, src, int(round(W / 2 - src.shape[1] / 2 + ox + dx)), int(round(cy - src.shape[0] / 2 + oy)), a)


# ---------------------------------------------------------------- the corridor through the peephole
def state_index(t):
    return min(4, sum(1 for c in T.CLICKS if t >= c))


def lens_plate(t, f):
    """Linear lens image (940x940x3) for time t, with the far figure's head patch if any."""
    i = state_index(t)
    base = A['states'][i][..., :3]
    if i == 4 and A['head']:
        keys = sorted(A['head'])
        k = min(max(f, keys[0]), keys[-1])
        if f >= keys[0]:
            base = base.copy()
            patch, (x, y, w, h) = A['head'][k]
            base[y:y + h, x:x + w] = patch[..., :3]
    # the tube that has just been switched off keeps a faint phosphor glow for a few frames (the tube only, not its spill or the figure)
    if i > 0:
        dt = t - T.CLICKS[i - 1]
        if 0 <= dt < (0.12 if i < 4 else 0.5 / T.FPS):              # the 4th glows on its own frame only (quiet window)
            prev, cur = A['states'][i - 1][..., :3], A['states'][i][..., :3]
            m = ((prev.mean(-1) > 2.0) & (cur.mean(-1) < 1.0))[..., None]
            base = base + np.where(m, prev - cur, 0.0) * (0.35 * math.exp(-dt / 0.035))
    return base


def lens_look(lin, t, hump_h, sway=(0.0, 0.0), extra_blur=0.0):
    """Peephole optics on a linear lens plate -> display-linear RGB with alpha (circle)."""
    r = A['lens_r']
    x = lin * EXP_COR
    if sway != (0.0, 0.0):
        x = np.stack([ndimage.shift(x[..., c], (sway[1], sway[0]), order=1, mode='nearest') for c in range(3)], -1)
    # softer toward the rim
    soft = np.stack([ndimage.gaussian_filter(x[..., ch], 2.2 + extra_blur) for ch in range(3)], -1)
    wsoft = np.clip((r - 0.55) / 0.45, 0, 1)[..., None]
    x = x * (1 - wsoft) + soft * wsoft
    x = bloom(x, 1.2, 0.35, 18)
    y = tonemap(x)
    # chromatic fringe toward the rim, on display values (on the linear image a tube 10-20x brighter than white turned
    # a sub-pixel offset into a saturated brown-red / blue edge)
    out = np.empty_like(y)
    c = 469.5
    yy, xx = np.mgrid[0:940, 0:940].astype(np.float32)
    for ch, s in ((0, 1.006), (1, 1.0), (2, 0.994)):
        if s == 1.0:
            out[..., ch] = y[..., ch]
        else:
            out[..., ch] = ndimage.map_coordinates(y[..., ch], [c + (yy - c) / s, c + (xx - c) / s], order=1, mode='nearest')
    y = out
    y = y * A['dust'][..., None]
    vign = np.clip(1 - 0.78 * r ** 3.2, 0, 1)
    y = y * vign[..., None]
    y = 0.016 + y * (1 - 0.016)                                     # lifted blacks
    # the black hump at the bottom rim: the top of a head (wet hair, a ragged edge) crouched right under the lens.
    # Easy to take for the lens housing at speed; it rises a little on every light-out while the eye is on the far end.
    if hump_h > 0:
        rag = 1.0 + 0.12 * np.sin(xx * 0.19) + 0.07 * np.sin(xx * 0.47 + 1.3) + 0.04 * np.sin(xx * 1.13 + 2.1)
        yy2 = (yy - 940.0) / (max(hump_h, 1.0) * rag)
        xx2 = (xx - 476.0) / 150.0
        m = np.clip(1.0 - (xx2 ** 2 + yy2 ** 2), 0, 1) ** 0.6
        m = ndimage.gaussian_filter(m, 3)
        y = y * (1 - 0.96 * m[..., None])
    y = y * np.array([0.88, 1.0, 0.84], np.float32)                 # fluorescent green
    alpha = np.clip((1.0 - r) * 470 / 5.0, 0, 1)                    # soft circular edge
    return y, alpha


def breath_level(t):
    """-1..1: how full the lungs of whoever breathes on the far side of the door are (timeline.json 'far_breath', written
    by audio/build_audio.py). Every breath has ended before the quiet window, so this is still there."""
    v = 1.0
    for t0, dur, kind in A['tl'].get('far_breath', []):
        if t <= t0:
            break
        u = min(1.0, (t - t0) / dur)
        u = u * u * (3 - 2 * u)
        target = -1.0 if kind == 'out' else 1.0
        v = v + (target - v) * u
    return v


def hump_height(t):
    steps = [30, 42, 54, 66, 78]
    h = steps[state_index(t)] + 6.0 * breath_level(t)
    if T.HUMP_BOB[0] <= t < T.HUMP_BOB[1]:
        u = (t - T.HUMP_BOB[0]) / (T.HUMP_BOB[1] - T.HUMP_BOB[0])
        h += 50 * math.sin(math.pi * u)                            # reaching up to the button: findable on a second look
    return h


def sway_at(t):
    """Slow breathing sway; its turning points stay out of the quiet window before the hit."""
    if t >= T.QUIET[0]:
        t = T.QUIET[0]                                              # frozen through the quiet window
    ph = 2 * math.pi * (t - 9.0 + 1.0) / 4.0
    return (2.2 * math.sin(ph * 0.5), 2.6 * math.sin(ph))


def corridor_frame(t, f):
    """The corridor through the peephole; also returns the circle on screen (cx, cy, radius) for the grain mask."""
    img = np.zeros((H, W, 3), np.float32) + 0.004
    sx, sy = sway_at(t)
    flinch = T.FLINCH[0] <= t < T.FLINCH[1] + 1e-6
    lin = lens_plate(t, f)
    y, a = lens_look(lin, t, hump_height(t), (sx, sy), extra_blur=1.0 if flinch else 0.0)
    # the push-in has already brought the lens onto LC (render_frame); its last bit of growth lands within three frames
    u = min(1.0, max(0.0, (t - T.PUSH_END) / 0.10))
    cx, cy = LC
    if flinch:
        cy += 16 if t < T.FLINCH[0] + 0.5 / T.FPS else 7                  # the bell again, with nobody there: you jump
    if u < 1.0:
        n = int(round(940 * (1 - 0.03 * (1 - u) ** 2)))
        n += n % 2
        y = np.stack([np.asarray(Image.fromarray(y[..., c]).resize((n, n), Image.BILINEAR)) for c in range(3)], -1)
        a = np.asarray(Image.fromarray(a.astype(np.float32)).resize((n, n), Image.BILINEAR))
    n = y.shape[0]
    x0, y0 = cx - n // 2, cy - n // 2
    img[y0:y0 + n, x0:x0 + n] = y * a[..., None] + img[y0:y0 + n, x0:x0 + n] * (1 - a[..., None])
    return img, (cx, cy, n / 2)


def lens_grain_mask(cx, cy, rad):
    """Grain at 30 % on the black surround of the peephole circle (it only costs bitrate there), from 3 px beyond it."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return 1.0 - 0.7 * np.clip((np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) - rad) / 3.0, 0, 1)


# ---------------------------------------------------------------- the face
def face_layer(k, width, eye_xy, tint, gain=1.0, vblur=0.0):
    """Face sprite k scaled to `width` (nominal cheekbone width) with its eyes at eye_xy; premultiplied display RGBA, full frame.
    Only the part of the sprite that lands on screen is resampled (the push scales it well past the sprite's own size)."""
    spr = A['face'][min(k, len(A['face']) - 1)]
    s = width / 1000.0
    ox, oy = eye_xy[0] - 800 * s, eye_xy[1] - 850 * s                 # sprite's top-left on screen (float)
    x0, y0 = max(0, int(math.floor(ox))), max(0, int(math.floor(oy)))
    x1, y1 = min(W, int(math.ceil(ox + 1600 * s))), min(H, int(math.ceil(oy + 2000 * s)))
    out = np.zeros((H, W, 4), np.float32)
    if x1 <= x0 or y1 <= y0:
        return out
    box = ((x0 - ox) / s, (y0 - oy) / s, (x1 - ox) / s, (y1 - oy) / s)  # the same rectangle in sprite pixels
    pil = spr.resize((x1 - x0, y1 - y0), Image.BILINEAR if s > 1.2 else Image.LANCZOS, box=box)
    sp = np.asarray(pil).astype(np.float32) / 255
    # the sprite is sRGB (display-referred) and premultiplied; the scare is built in linear light and encoded once at the
    # end, so decode it here (otherwise it is encoded twice and the face washes out to a flat white mask)
    al = sp[..., 3:4]
    sp[..., :3] = from_srgb(np.clip(sp[..., :3] / np.maximum(al, 1e-4), 0, 1)) * al
    if vblur > 0:
        sp = ndimage.uniform_filter1d(sp, int(vblur), axis=0)
    out[y0:y1, x0:x1] = sp
    out[..., :3] *= np.array(tint, np.float32) * gain
    return out


def top_light(fl, eye_xy, width):
    """The tube is above the face: light falls off down the face and toward the sides."""
    yy = (np.arange(H, dtype=np.float32)[:, None] - eye_xy[1]) / width
    xx = (np.arange(W, dtype=np.float32)[None, :] - eye_xy[0]) / width
    F = np.clip(1.10 - 0.50 * np.clip(yy, -0.3, 1.3) - 0.70 * xx ** 2, 0.22, 1.15)
    out = fl.copy()
    out[..., :3] *= F[..., None]
    return out


def zoom_blur(img, centre, strength, levels=5):
    """Radial blur: the mean of 2**levels copies scaled about centre from 1 to about 1 + strength, evenly in log scale.
    Each level averages the image with a copy of itself scaled by half the remaining range, so 32 copies (smooth even on
    thin hair far from the centre) cost only 5 resamplings."""
    if strength <= 0.002:
        return img
    cx, cy = centre
    out = img
    span = math.log1p(strength)
    for i in range(1, levels + 1):
        s = math.exp(span / 2 ** i)
        sc = np.stack([ndimage.affine_transform(out[..., c], [1 / s, 1 / s], offset=[cy - cy / s, cx - cx / s], order=1, mode='nearest')
                       for c in range(out.shape[2])], -1)
        out = 0.5 * (out + sc)
    return out


GREEN = (0.86, 1.0, 0.80)
COLD = (0.88, 0.97, 1.10)
# Photosensitivity: after the one dark -> bright hit, nothing in the scare may pulse.
#  - The face keeps one framing from the peephole into the full frame: when it breaks out of the circle, only what lay
#    outside the circle is revealed (one more dark -> bright change, elsewhere on the screen), the face itself does not jump.
#  - It pushes in at a steady rate with zoom blur that matches the motion (no pull-backs, no blur switching on and off),
#    and it wanders slowly (below 3 Hz) instead of shaking in steps.
#  - It grows about its own mouth, which stays put: panning across the face would make every feature sweep over the
#    screen, which counts as many flashes at once. The hard cut on its peak is the one bright -> dark change.
EYE0 = (LC[0], LC[1] - 260)           # the eyes when the face fills the peephole: high in it, so that most of the screaming
                                      # mouth stays above the bottom of the screen, where the apps put their captions (all of
                                      # it would take the forehead out of the peephole frames; the lower lip still dips in)
FACE_W0, FACE_W1 = 1260.0, 1600.0     # face width (cheekbones) filling the peephole, and on the last frame before the cut
KF_END = round((T.CUT - T.HIT) * T.FPS) - T.LENS_FRAMES   # full-frame frames before the cut


def face_width(kf):
    """Width of the face kf frames after it filled the peephole (frame HIT + 1): a steady push to the cut."""
    return FACE_W0 * (FACE_W1 / FACE_W0) ** (max(kf, 0) / KF_END)


def face_drift(kf):
    tt = max(kf, 0) / T.FPS
    return (5.0 * math.sin(2 * math.pi * 2.1 * tt + 0.5) - 5.0 * math.sin(0.5), 4.0 * math.sin(2 * math.pi * 1.6 * tt + 2.2) - 4.0 * math.sin(2.2))


def mouth_sprite():
    """The open mouth in sprite pixels (mean over the screaming sprites)."""
    return float(np.mean([m[0] for m in A['mouth'][4:]])), float(np.mean([m[1] for m in A['mouth'][4:]]))


def face_eye(kf):
    """Screen position of the eyes kf frames after the face filled the peephole: the face grows about its mouth."""
    mx, my = mouth_sprite()
    s0, s = FACE_W0 / 1000.0, face_width(kf) / 1000.0
    m0 = (EYE0[0] + (mx - 800) * s0, EYE0[1] + (my - 850) * s0)
    dx, dy = face_drift(kf)
    return (m0[0] - (mx - 800) * s + dx, m0[1] - (my - 850) * s + dy)


def sprite_index(k):
    """Sprite for frame k after the hit. It arrives already screaming (sprites 0-2 are the jaw opening; a mouth that opens
    on screen makes a large area go dark frame after frame), then the tremor plays and swings back so it never freezes."""
    n = len(A['face'])
    i = k + 3
    period = 2 * (n - 5)
    j = (i - 4) % period
    return 4 + (j if j < n - 4 else period - j) if i >= 4 else i


def to_display_rgba(l):
    """Premultiplied linear RGBA -> premultiplied display (gamma 2.2) RGBA, and back."""
    a = l[..., 3:4]
    return np.concatenate([np.maximum(l[..., :3] / np.maximum(a, 1e-4), 0) ** (1 / 2.2) * a, a], -1)


def from_display_rgba(m):
    a = m[..., 3:4]
    return np.concatenate([np.maximum(m[..., :3] / np.maximum(a, 1e-4), 0) ** 2.2 * a, a], -1)


def face_pair(k, width, eye, tint, gain):
    """The sprite's own tremor jumps a few pixels every frame: a little of the previous sprite frame is mixed in, so it
    trembles, not flickers. Mixed as the eye sees it (display encoded): mixed in linear light, the previous frame's
    catchlight showed at about 40 % as a second highlight in each eye."""
    if k <= 0:
        return face_layer(sprite_index(0), width, eye, tint, gain)
    m = 0.85 * to_display_rgba(face_layer(sprite_index(k), width, eye, tint, gain)) \
        + 0.15 * to_display_rgba(face_layer(sprite_index(k - 1), width, eye, tint, gain))
    return from_display_rgba(m)


def scare_frame(t, f):
    k = f - round(T.HIT * T.FPS)
    kf = k - 1                                           # frames since the face filled the peephole
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt((xx - LC[0]) ** 2 + (yy - LC[1]) ** 2)
    img = np.zeros((H, W, 3), np.float32) + 0.004
    if k < T.LENS_FRAMES:
        # inside the peephole: the corridor (state 4, head lifted), and the face slams up from the bottom rim and fills it
        lin = lens_plate(t, f)
        y, a = lens_look(lin, t, 0)
        x0, y0 = LC[0] - 470, LC[1] - 470
        img[y0:y0 + 940, x0:x0 + 940] = y * a[..., None] + img[y0:y0 + 940, x0:x0 + 940] * (1 - a[..., None])
        if k == 0:
            # it has just shot up from under the lens, where the hump was: still low in the circle, smeared upward
            eye = (EYE0[0] + 4, EYE0[1] + 260)
            fl = face_layer(sprite_index(0), FACE_W0, eye, GREEN, 1.0, vblur=130)
        else:
            eye = EYE0
            fl = face_pair(1, FACE_W0, eye, GREEN, 1.0)
        fl = top_light(fl, eye, FACE_W0)
        # the peephole's own falloff toward the rim, and its circle
        fl[..., :3] *= np.clip(1 - 0.55 * (rr / LR) ** 3.2, 0, 1)[..., None]
        fl = fl * np.clip((LR - rr) / 5.0, 0, 1)[..., None]
        img = fl[..., :3] + img * (1 - fl[..., 3:4])
        img = zoom_blur(img, (EYE0[0], EYE0[1] + 300), 0.07 if k == 0 else 0.025)   # the slam smears; then it is just close
        put_text(img, 'two', t, T.TWO_TEXT[0], None, 1360, fin=0)
        return img, 0.030
    # out of the circle and full frame: it keeps coming, never sharp, never pulsing, until the cut
    w, eye = face_width(kf), face_eye(kf)
    fl = face_pair(k, w, eye, COLD, 1.0)                 # out of the lens: no more fluorescent green
    fl = top_light(fl, eye, w)
    if kf == 1:
        # breaking out: everything beyond a ragged edge near the screen's corners is still dark
        ang = np.arctan2(yy - LC[1], xx - LC[0])
        rng = np.random.default_rng(101)
        ragged = sum(rng.uniform(15, 45) * np.sin(m * ang + rng.uniform(0, 6.28)) for m in (3, 5, 9, 17))
        fl = fl * np.clip((1060 + ragged - rr) / 14.0, 0, 1)[..., None]
    img = fl[..., :3] + img * (1 - fl[..., 3:4])
    growth = face_width(kf) / face_width(kf - 1) - 1.0
    img = zoom_blur(img, (eye[0], eye[1] + 300), 0.008 + 0.4 * growth)   # matches the push; the hair, skin and eyes stay sharp
    # the countdown is knocked crooked by the hair, then smeared away
    if kf == 1:
        put_text(img, 'two', t, T.TWO_TEXT[0], None, 1372, fin=0, rot=-9, dx=34)
    elif kf == 2:
        put_text(img, 'two', t, T.TWO_TEXT[0], None, 1370, fin=0, rot=-16, dx=90, smear=60)
    return img, 0.026


# ---------------------------------------------------------------- the genkan
def find_disc(plate_half, pose, peep=1.0):
    """The lit peephole lens in a half-resolution genkan plate: (cx, cy, rx, ry) in full-resolution pixels, or None.
    The lens glows at about 2.9 x peep (interior.frag: uPeepColor * uPeep * 9); anything darker than 1 x peep is not lens."""
    lum = plate_half.mean(-1)
    r_guess = A['cam']['F_PX'] * A['cam']['LENS_R'] / pose['d'] if 'cam' in A else 10
    cy_half = pose['ypx'] / 2
    m = int(r_guess * 0.75 + 30)
    y0, y1 = max(0, int(cy_half - m)), min(lum.shape[0], int(cy_half + m))
    x0, x1 = max(0, 270 - m), min(lum.shape[1], 270 + m)
    ys, xs = np.nonzero(lum[y0:y1, x0:x1] > 1.0 * peep)
    if len(xs) < 2:
        return None
    ys, xs = ys + y0, xs + x0
    return ((xs.min() + xs.max() + 1), (ys.min() + ys.max() + 1), (xs.max() - xs.min() + 1), (ys.max() - ys.min() + 1))


def paste_lens(y, disc, t, alpha=1.0):
    """Put the corridor (as the lens shows it) into the peephole, over-exposed while it is small and the eye is still dark-adapted.
    alpha < 1 while the lens lights up again at the end. Returns the picture and how far the door around the lens has sunk
    into the black (0..1 per pixel, or None)."""
    cx, cy, rx, ry = disc
    rx, ry = rx + 3.0, ry + 3.0                                       # cover the hole left by the plate's own lens and its rim
    sx, sy = max(2, int(round(2 * rx))), max(2, int(round(2 * ry)))
    rgb, al = A['lens0']
    small = np.stack([np.asarray(Image.fromarray(rgb[..., c]).resize((sx, sy), Image.BILINEAR if sx > 200 else Image.BOX)) for c in range(3)], -1)
    yy, xx = np.mgrid[0:sy, 0:sx].astype(np.float32)
    rr = np.sqrt(((xx - sx / 2 + 0.5) / (sx / 2)) ** 2 + ((yy - sy / 2 + 0.5) / (sy / 2)) ** 2)
    a = np.clip((1 - rr) * min(sx, sy) / 3.0, 0, 1)[..., None] * alpha
    s = min(1.0, max(0.0, (rx - 3) / (LR - 3))) ** 0.5
    gain = 1.0 + 5.0 * (1 - s) ** 2
    small = 1 - (1 - np.clip(small, 0, 1)) ** gain                    # brightens toward white without hard clipping
    x0, y0 = int(round(cx - sx / 2)), int(round(cy - sy / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + sx), min(H, y0 + sy)
    if xb > xa and yb > ya:
        aa = a[ya - y0:yb - y0, xa - x0:xb - x0]
        y[ya:yb, xa:xb] = small[ya - y0:yb - y0, xa - x0:xb - x0] * aa + y[ya:yb, xa:xb] * (1 - aa)
    # as the lens fills the view the door around it sinks into darkness (too close to focus, eye adapting to the light),
    # down to the corridor view's own black, so that the cut into the peephole changes nothing around it. It sinks
    # evenly over the push's last 0.33 s (the door and the lens housing do not drop out on one frame); never at the end
    dark = 0.0
    if t < T.PUSH_END:
        u = min(1.0, max(0.0, (t - (T.PUSH_END - 0.40)) / 0.33))
        dark = u * u * (3 - 2 * u)
    if dark > 0:
        yy2, xx2 = np.mgrid[0:H, 0:W].astype(np.float32)
        # fully sunk from the pasted lens's own edge outward (a ramp beyond it left the bright housing as a thin ring)
        outside = np.clip((np.sqrt(((xx2 - cx) / rx) ** 2 + ((yy2 - cy) / ry) ** 2) - 1.0) * rx / 3.0 + 1.0, 0, 1)[..., None]
        y = y * (1 - dark * outside) + 0.004 * dark * outside
        return y, dark * outside[..., 0]
    return y, None


def interior_frame(t, f):
    half, _ = load_f32(os.path.join(A['interior_dir'], f'I{f:03d}.f32'))
    half = half[..., :3]
    disc = None
    peep = A['peep'].get(f, 0.0)
    if peep > 0.05:
        # the opening, and the end after the lens lights up again: the same treatment, so the loop seam does not change it
        disc = find_disc(half, A['cam']['poses'][str(f)], peep)
        if disc and disc[2] >= 3:
            # take the plate's own (flat) lens out, its anti-aliased rim included (left in, the rim samples tone-map to a
            # dashed white ring); the real corridor goes in after tone mapping
            half = half.copy()
            cx, cy, rx, ry = disc
            yy, xx = np.mgrid[0:half.shape[0], 0:half.shape[1]]
            near = ((xx + 0.5 - cx / 2) / (rx / 2 + 4)) ** 2 + ((yy + 0.5 - cy / 2) / (ry / 2 + 4)) ** 2 <= 1
            half[near & (half.mean(-1) > 0.02)] = 0.0025
        else:
            disc = None
    lin = np.repeat(np.repeat(half, 2, 0), 2, 1)
    lin = ndimage.gaussian_filter(lin, (0.7, 0.7, 0)) * EXP_INT
    lb = np.minimum(lin, 4.0)                                          # glow from the light under the door, without exploding
    lin = lin + (bloom(lb, 0.8, 0.30, 20) - lb)
    y = tonemap(lin)
    y = 0.010 + y * (1 - 0.010)
    y = y * np.array([0.92, 0.98, 1.04], np.float32)                 # cold night
    sunk = None
    if disc:
        y, sunk = paste_lens(y, disc, t, peep)
    return y, sunk


def frame_shake(img, t):
    """The thump when you hit the floor, and the shudder of each rattle carried through the floor."""
    dx = dy = 0.0
    if T.THUMP <= t < T.THUMP + 0.5:
        u = t - T.THUMP
        r = np.random.default_rng(int(t * 30) + 77)
        amp = 26.0 * math.exp(-u / 0.10)
        dx, dy = amp * r.uniform(-0.6, 0.6), amp * (0.8 + 0.4 * r.uniform(-1, 1)) * math.cos(u * 40)
    for h in A['tl'].get('rattle_hits', []):
        u = t - h
        if 0 <= u < 0.15:
            r = np.random.default_rng(int(h * 1000))
            amp = 4.0 * math.exp(-u / 0.04)
            dx += amp * r.uniform(-1, 1)
            dy += amp * r.uniform(-1, 1)
    if abs(dx) < 0.3 and abs(dy) < 0.3:
        return img
    return np.stack([ndimage.shift(img[..., c], (dy, dx), order=1, mode='nearest') for c in range(3)], -1)


# ---------------------------------------------------------------- frame
def render_frame(f):
    t = f / T.FPS
    g = 0.024
    mask = None
    if t < T.PUSH_END:
        img, sunk = interior_frame(t, f)
        # the last 0.2 s of the push also bring the lens onto the corridor view's centre (LC), so the view does not stop
        # and start again at the cut into the peephole
        s = min(1.0, max(0.0, (t - (T.PUSH_END - 0.2)) / 0.2))
        s = s * s * (3 - 2 * s)
        if s > 0:
            dx, dy = -A['settle'][0] * s, -A['settle'][1] * s
            img = np.stack([ndimage.shift(img[..., c], (dy, dx), order=1, mode='nearest') for c in range(3)], -1)
            if sunk is not None:
                sunk = ndimage.shift(sunk, (dy, dx), order=1, mode='nearest')
        if sunk is not None:
            mask = 1.0 - 0.7 * sunk
        put_text(img, 'hook', t, 0.0, T.PUSH_END + 0.01, 400, fin=0, fout=0.12)
        put_text(img, 'pinpon1', t, T.CHIME1, T.CHIME1 + 0.65, 555, shake=3, fin=0.03, seed=1)
    elif t < T.HIT:
        img, circle = corridor_frame(t, f)
        mask = lens_grain_mask(*circle)
        put_text(img, 'nobody', t, *T.NOBODY_TEXT, 1385)
        put_text(img, 'pinpon2', t, *T.PINPON_TEXT, 1385, shake=4, fin=0.03, seed=2)
        put_text(img, 'who', t, *T.WHO_TEXT, 1385)
        put_text(img, 'standing', t, *T.STANDING_TEXT, 1385, fin=0)
        put_text(img, 'four', t, *T.FOUR_TEXT, 1365, fin=0)
        put_text(img, 'three', t, *T.THREE_TEXT, 1360, fin=0)
        put_text(img, 'two', t, T.TWO_TEXT[0], None, 1360, fin=0)
    elif t < T.CUT:
        img, g = scare_frame(t, f)
        if f - round(T.HIT * T.FPS) < T.LENS_FRAMES:
            mask = A['grain_lens']
        lum = img.mean(-1, keepdims=True)
        img = lum + (img - lum) * 0.35                                   # drained of colour (no red in the mouth that could read as blood)
        img = np.clip((img - 0.004) / 0.996, 0, 1) ** 1.1               # crushed, hard
    else:
        img = frame_shake(interior_frame(t, f)[0], t)
        put_text(img, 'gacha', t, *T.RATTLE, 1420, shake=7, fin=0.0, fout=0.05, seed=3)
        put_text(img, 'lock', t, *T.LOCK_TEXT, 420, fin=0.25, fout=0.35)
        put_text(img, 'hook', t, T.DUR - 0.3, T.DUR + 1, 400, fin=0.3, fout=0)   # the loop hands over to frame 0 (after the feet are back)
    out = grain(to_srgb(img), f, g, mask=mask)
    return (out * 255 + 0.5).astype(np.uint8)


def worker_init(face_dir):
    init(face_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--face', default=os.path.join(ROOT, 'face', 'frames'))
    ap.add_argument('--stills', default=None)
    ap.add_argument('--frames', default=None)
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--out', default=os.path.join(ROOT, 'output', 'video.mp4'))
    ap.add_argument('--crf', default='19')
    ap.add_argument('--maxrate', default='24M')
    ap.add_argument('--audio', default=os.path.join(ROOT, 'output', 'audio.wav'))
    ap.add_argument('--final', default=os.path.join(ROOT, 'output', 'chime_2am.mp4'))
    args = ap.parse_args()
    if args.stills or args.frames:
        if args.stills:
            frames = [round(float(s) * T.FPS) for s in args.stills.split(',')]
        else:
            a, b = args.frames.split('-')
            frames = list(range(int(a), int(b) + 1))
        os.makedirs(os.path.join(ROOT, 'output', 'stills'), exist_ok=True)
        with Pool(args.workers, worker_init, (args.face,)) as pool:
            for f, im in zip(frames, pool.imap(render_frame, frames)):
                Image.fromarray(im).save(os.path.join(ROOT, 'output', 'stills', f'f{f:03d}.png'))
                print(f'f{f:03d} ({f / T.FPS:.2f} s)', flush=True)
        return
    cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(T.FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'slow', '-crf', args.crf, '-maxrate', args.maxrate, '-bufsize', str(2 * int(args.maxrate.rstrip('M'))) + 'M',
           '-tune', 'grain', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-level', '4.2',
           '-x264-params', 'keyint=30:scenecut=0:open-gop=0:aq-mode=3', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
           '-vf', 'scale=out_color_matrix=bt709:out_range=tv', args.out]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(args.workers, worker_init, (args.face,)) as pool:
        for i, im in enumerate(pool.imap(render_frame, range(T.NFRAMES), chunksize=2)):
            enc.stdin.write(im.tobytes())
            if i % 30 == 0:
                print(f'frame {i}/{T.NFRAMES}', flush=True)
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit('video encode failed')
    print('wrote', args.out)
    if args.audio and os.path.exists(args.audio):
        subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', args.out, '-i', args.audio, '-map', '0:v', '-map', '1:a',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k', '-ar', str(T.SR), '-t', f'{T.DUR:.3f}', '-movflags', '+faststart', args.final],
                       check=True)
        print('wrote', args.final)


if __name__ == '__main__':
    main()
