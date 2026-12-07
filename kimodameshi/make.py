"""肝試しホラーショート v2 — VHSファウンドフッテージ風 / 1080x1920 / 30fps
使い方: python3 make.py [作業用ディレクトリ]
"""
import numpy as np, subprocess, wave, math, random, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from multiprocessing import Pool
import scipy.signal as ss

OW, OH = 1080, 1920          # 出力解像度
SW, SH = 720, 1280           # シーン描画解像度(VHS感を出すため低めで描いて拡大)
FPS, T = 30, 29.5
NF = int(T * FPS)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "kimodameshi.mp4")
WORK = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
SERIF = "/usr/share/fonts/opentype/ipafont-mincho/ipam.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

# ================= タイムライン =================
TAPE_START = 2.8
SCARE = (21.2, 22.4)
STATIC2 = (22.4, 23.4)
END_BLACK = 23.4
LOOP_STATIC = 29.2
BLACK = [(12.0, 12.08), (13.45, 13.6), (15.05, 15.2), (15.95, 16.1), (16.6, 16.7),
         (17.35, 17.5), (17.75, 17.9), (18.75, 18.9), (19.3, 19.85), (20.5, 21.2)]
# (開始, 終了, カメラからの距離, 横位置)
GHOST = [(8.0, 8.1, 14, 3.4), (11.15, 11.75, 10, -2.85),
         (13.6, 14.45, 26, 0.0), (15.2, 15.95, 19, 0.1), (16.1, 16.6, 13, -0.1),
         (17.5, 17.75, 9, 0.0), (17.9, 18.75, 6.5, 0.0), (18.9, 19.3, 4.2, 0.0), (19.85, 20.5, 2.3, 0.0)]
SUBS = [(3.4, 6.5, "深夜2時、廃神社で肝試し。\nお札を取って戻るだけ。", (238, 238, 238)),
        (6.9, 9.6, "先に行った友達の\n懐中電灯が、見えない。", (238, 238, 238)),
        (10.0, 12.3, "…虫の声が、止んだ。", (238, 238, 238)),
        (12.6, 15.0, "足音が、\nひとつ多い。", (238, 238, 238)),
        (15.4, 18.4, "前にいるのは…\n友達、だよね？", (255, 95, 95))]
HOOK = (0.45, 2.6, "この映像に映っている人数を\n数えてください。")
ENDING = [(24.6, 29.2, "行ったのは、3人。", (235, 235, 235), 0.40),
          (25.9, 29.2, "戻ってきたのは——4人。", (225, 25, 25), 0.46),
          (27.3, 29.2, "あなたは、何人数えましたか？", (200, 200, 200), 0.56)]

def inr(t, lst):
    return any(a <= t < b for a, b, *_ in lst)

# ================= カメラ =================
_tt = np.arange(0, T + 1, 1 / 240)
_sp = np.interp(_tt, [0, TAPE_START, TAPE_START + 0.01, 12.5, 17, 19.5, 99], [0, 0, 1.15, 1.15, 0.35, 0, 0])
_zc = np.cumsum(_sp) / 240
def zc(t): return float(np.interp(t, _tt, _zc))
def speed(t): return float(np.interp(t, _tt, _sp))

F, CAMH = 620.0, 1.5
FOG = np.array([44, 54, 66], np.float32)

# ================= ワールド =================
rnd = random.Random(3)
OBJS = []
for _ in range(430):
    side = rnd.choice([-1, 1])
    OBJS.append(dict(k='tree', z=rnd.uniform(0.5, 95), x=side * rnd.uniform(2.2, 10), w=rnd.uniform(0.25, 0.6),
                     s=rnd.random(), lines=[rnd.uniform(-0.35, 0.35) for _ in range(3)],
                     br=[(rnd.uniform(2.2, 6), rnd.choice([-1, 1]) * rnd.uniform(0.6, 1.8)) for _ in range(2)]))
OBJS.append(dict(k='tree', z=zc(11.3) + 8.7, x=-2.3, w=0.5, s=0.3, lines=[-0.2, 0.1, 0.3], br=[(3.5, -1.2)]))
for z in range(6, 95, 8):
    OBJS.append(dict(k='torii', z=float(z), x=0.0, s=rnd.random()))
for z in np.arange(3.5, 95, 9):
    for s in (-1, 1):
        OBJS.append(dict(k='lantern', z=float(z), x=s * 2.5, s=rnd.random()))
for _ in range(520):
    OBJS.append(dict(k='stone', z=rnd.uniform(0.4, 45), x=rnd.uniform(-1.2, 1.2), r=rnd.uniform(0.1, 0.28), s=rnd.random()))

def fogc(c, dz):
    f = 1 - math.exp(-dz / 16)
    c = np.array(c, np.float32)
    return tuple(int(v) for v in c * (1 - f) + FOG * f)

# フォグ用ノイズテクスチャ
_r = np.random.default_rng(11)
FOGTEX = np.zeros((SH * 2, SW * 2), np.float32)
for s, a in ((10, 0.5), (24, 0.3), (60, 0.2)):
    small = (_r.random((SH * 2 // s + 2, SW * 2 // s + 2)) * 255).astype(np.uint8)
    FOGTEX += np.asarray(Image.fromarray(small).resize((SW * 2, SH * 2), Image.BICUBIC), np.float32) / 255 * a
FOGTEX = np.clip((FOGTEX - 0.3) * 1.8, 0, 1)
DUST = _r.random((80, 4)).astype(np.float32)

# ================= 幽霊 =================
def ghost_img(h, tilt):
    w = int(h * 0.7); im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    cx = w // 2; hr = h * 0.09; hy = h * 0.14
    g.polygon([(cx - hr * 1.1, hy + hr), (cx + hr * 1.1, hy + hr), (cx + hr * 2.3, h), (cx - hr * 2.3, h)], fill=(178, 180, 184, 255))
    g.ellipse([cx - hr * 1.7, hy - hr * 1.3, cx + hr * 1.7, hy + hr * 1.6], fill=(4, 4, 5, 255))
    g.polygon([(cx - hr * 1.7, hy), (cx + hr * 1.7, hy), (cx + hr * 2.3, h * 0.82), (cx + hr * 0.9, h * 0.62),
               (cx - hr * 0.9, h * 0.62), (cx - hr * 2.3, h * 0.82)], fill=(4, 4, 5, 255))
    g.ellipse([cx - hr * 0.55, hy - hr * 0.7, cx + hr * 0.55, hy + hr * 1.1], fill=(200, 202, 200, 255))
    g.polygon([(cx, hy - hr), (cx - hr * 0.9, hy - hr * 0.4), (cx - hr * 0.15, hy + hr * 0.5)], fill=(4, 4, 5, 255))
    g.polygon([(cx, hy - hr), (cx + hr * 0.9, hy - hr * 0.4), (cx + hr * 0.2, hy + hr * 0.6)], fill=(4, 4, 5, 255))
    for s in (-1, 1):
        g.ellipse([cx + s * hr * 0.28 - hr * 0.13, hy + hr * 0.05, cx + s * hr * 0.28 + hr * 0.13, hy + hr * 0.5], fill=(0, 0, 0, 255))
        g.line([(cx + s * hr * 0.75, h * 0.5), (cx + s * hr * 1.15, h * 0.8)], fill=(165, 167, 170, 255), width=max(1, int(h * 0.02)))
    im = im.rotate(tilt, expand=True, resample=Image.BICUBIC)
    return im.filter(ImageFilter.GaussianBlur(max(0.8, h * 0.012)))

def scare_face():
    r = random.Random(5)
    im = Image.new("RGB", (SW, SH), (0, 0, 0)); g = ImageDraw.Draw(im)
    for _ in range(160):
        x = r.uniform(-100, SW + 100)
        g.line([(x, -20), (x + r.uniform(-90, 90), SH + 20)], fill=(r.randint(0, 18),) * 3, width=r.randint(6, 26))
    cx, cy = SW * 0.5, SH * 0.47
    g.ellipse([cx - 185, cy - 330, cx + 185, cy + 360], fill=(176, 182, 176))
    g.polygon([(cx - 60, cy - 345), (cx - 300, cy - 300), (cx - 330, SH), (cx - 120, SH), (cx - 120, cy + 150), (cx - 70, cy - 60), (cx - 30, cy - 200)], fill=(3, 3, 3))
    g.polygon([(cx + 60, cy - 345), (cx + 300, cy - 300), (cx + 330, SH), (cx + 120, SH), (cx + 135, cy + 60), (cx + 60, cy - 80), (cx + 20, cy - 210)], fill=(3, 3, 3))
    for s_ in (-1, 1):
        ex = cx + s_ * 78
        for rr_, c in ((78, (40, 42, 40)), (62, (12, 12, 12)), (46, (0, 0, 0))):
            g.ellipse([ex - rr_ * 0.62, cy - 60 - rr_ * 0.9, ex + rr_ * 0.62, cy - 60 + rr_ * 1.6], fill=c)
        g.ellipse([ex - 4, cy - 18, ex + 4, cy - 10], fill=(215, 215, 215))
    g.polygon([(cx - 6, cy + 10), (cx + 8, cy + 10), (cx + 14, cy + 90), (cx - 14, cy + 92)], fill=(120, 125, 120))
    g.polygon([(cx - 105, cy + 205), (cx - 40, cy + 190), (cx, cy + 200), (cx + 45, cy + 188), (cx + 110, cy + 206), (cx + 70, cy + 330), (cx, cy + 372), (cx - 60, cy + 335)], fill=(0, 0, 0))
    for i in range(-5, 6):
        g.polygon([(cx + i * 17 - 6, cy + 200), (cx + i * 17 + 6, cy + 200), (cx + i * 17, cy + 225 + r.randint(0, 18))], fill=(190, 185, 165))
    for _ in range(30):
        x = r.uniform(cx - 150, cx + 150); y = r.uniform(cy - 250, cy + 150)
        g.line([(x, y), (x + r.uniform(-20, 20), y + r.uniform(30, 90))], fill=(70, 80, 70), width=2)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255
    # 下から懐中電灯で照らしたような陰影
    ys = np.arange(SH)[:, None]; xs = np.arange(SW)[None, :]
    lm = np.exp(-(((xs - cx) / 300) ** 2 + ((ys - (cy + 260)) / 520) ** 2))
    return a * (0.25 + 0.95 * lm[..., None])
FACE = scare_face()

# ================= シーン描画 =================
_xs = np.arange(SW, dtype=np.float32); _ys = np.arange(SH, dtype=np.float32)

def scene(t, R, rr):
    z0 = zc(t); sp = speed(t)
    fear = min(1, max(0, (t - 12) / 8))
    phase = z0 / 0.62 * math.pi
    by = -abs(math.sin(phase)) * 12 * min(1, sp)
    shx = (math.sin(t * 1.7) * 6 + math.sin(t * 4.1) * 3) * (1 + 2.5 * fear) + (math.sin(t * 31) * 3 * fear)
    shy = (math.sin(t * 2.3) * 4 + math.sin(t * 5.3) * 2) * (1 + 2.5 * fear)
    xc = 0.08 * math.sin(t * 0.5)
    vpx = SW / 2 + 25 * math.sin(t * 0.37) + shx
    vpy = SH * 0.47 + by + shy

    def P(x, y, dz):
        return vpx + F * (x - xc) / dz, vpy + F * (CAMH - y) / dz

    # 背景グラデーション
    yy = _ys[:, None]
    up = np.clip(yy / max(vpy, 1), 0, 1) ** 2.2
    dn = np.clip((yy - vpy) / (SH * 0.18), 0, 1)
    top = np.array([4, 6, 12], np.float32); gnd = np.array([8, 10, 9], np.float32)
    col = np.where(yy < vpy, top * (1 - up) + FOG * up, FOG * (1 - dn) + gnd * dn)
    img = Image.fromarray(np.ascontiguousarray(np.broadcast_to(col[:, None, :], (SH, SW, 3))).astype(np.uint8))
    d = ImageDraw.Draw(img)

    # 参道
    zs = np.geomspace(70, 0.35, 32)
    for a, b in zip(zs[:-1], zs[1:]):
        c = fogc((50, 48, 44), (a + b) / 2)
        d.polygon([P(-1.3, 0, a), P(1.3, 0, a), P(1.3, 0, b), P(-1.3, 0, b)], fill=c)

    items = []
    for o in OBJS:
        dz = o['z'] - z0
        if 0.35 < dz < 75:
            items.append((dz, o))
    for a, b, dist, gx in GHOST:
        if a <= t < b and not inr(t, BLACK):
            items.append((zc(a) + dist - z0, dict(k='ghost', x=gx, a=a, b=b)))
    items.sort(key=lambda it: -it[0])

    for dz, o in items:
        k = o['k']
        if k == 'tree':
            X, Yg = P(o['x'], 0, dz); wp = F * o['w'] / dz
            if X + wp < -10 or X - wp > SW + 10: continue
            base = 10 + o['s'] * 10
            c = fogc((base, base, base + 2), dz)
            d.polygon([(X - wp / 2, -10), (X + wp / 2, -10), (X + wp * 0.7, Yg), (X - wp * 0.7, Yg)], fill=c)
            if wp > 8:
                dc = tuple(max(0, v - 8) for v in c)
                for l in o['lines']:
                    d.line([(X + l * wp, -10), (X + l * wp * 1.2, Yg)], fill=dc, width=max(1, int(wp * 0.06)))
            if wp > 3:
                for hgt, bl in o['br']:
                    bx, byy = P(o['x'], hgt, dz)
                    d.line([(X, byy), (X + bl * F / dz, byy - F * 0.8 / dz)], fill=c, width=max(1, int(wp * 0.25)))
        elif k == 'torii':
            pc = fogc((118 + o['s'] * 20, 20, 16), dz)
            for s in (-1, 1):
                x0, y0 = P(s * 1.8 - 0.14, 3.6, dz); x1, y1 = P(s * 1.8 + 0.14, 0, dz)
                d.rectangle([x0, y0, x1, y1], fill=pc)
            a0 = P(-2.6, 3.95, dz); a1 = P(2.6, 3.95, dz); b0 = P(-2.3, 3.6, dz); b1 = P(2.3, 3.6, dz)
            d.polygon([a0, (a0[0] + F * 0.4 / dz, a0[1] + F * 0.12 / dz), (a1[0] - F * 0.4 / dz, a1[1] + F * 0.12 / dz), a1, b1, b0], fill=pc)
            n0 = P(-2.1, 3.1, dz); n1 = P(2.1, 2.95, dz)
            d.rectangle([n0, n1], fill=pc)
        elif k == 'lantern':
            lc = fogc((62 + o['s'] * 14,) * 3, dz)
            X, Yg = P(o['x'], 0, dz); u = F / dz
            d.rectangle([X - 0.12 * u, Yg - 1.3 * u, X + 0.12 * u, Yg], fill=lc)
            d.rectangle([X - 0.28 * u, Yg - 1.7 * u, X + 0.28 * u, Yg - 1.3 * u], fill=lc)
            d.rectangle([X - 0.14 * u, Yg - 1.62 * u, X + 0.14 * u, Yg - 1.42 * u], fill=fogc((14, 14, 14), dz))
            d.polygon([(X - 0.42 * u, Yg - 1.7 * u), (X + 0.42 * u, Yg - 1.7 * u), (X, Yg - 2.0 * u)], fill=lc)
        elif k == 'stone':
            X, Yg = P(o['x'], 0, dz); rx = F * o['r'] / dz; ry = rx * min(0.6, 1.2 / dz)
            if rx < 0.8: continue
            v = 30 + o['s'] * 40
            d.ellipse([X - rx, Yg - ry, X + rx, Yg + ry], fill=fogc((v, v - 1, v - 3), dz))
        elif k == 'ghost':
            hp = int(F * 1.65 / dz)
            if hp < 6: continue
            twitch = rr.uniform(-2, 2) + (rr.choice([0, 0, 0, 14, -10]) if dz < 10 else 0)
            tilt = 9 + 10 * (t - o['a']) / (o['b'] - o['a']) * (dz < 3) + twitch
            gi = ghost_img(hp, tilt)
            arr = np.asarray(gi, np.float32)
            f = 1 - math.exp(-dz / 16)
            arr[..., :3] = arr[..., :3] * (1 - f) + FOG * f
            gi = Image.fromarray(arr.astype(np.uint8), "RGBA")
            X, Yg = P(o['x'] + rr.uniform(-0.01, 0.01), 0, dz)
            img.paste(gi, (int(X - gi.width / 2), int(Yg - gi.height * 0.97)), gi)

    f = np.asarray(img, np.float32) / 255

    # 懐中電灯
    lcx = SW / 2 + 40 * math.sin(t * 0.8) + shx * 1.5
    lcy = SH * 0.56 + shy * 1.5
    gx = np.exp(-((_xs - lcx) / (SW * 0.36)) ** 2); gy = np.exp(-((_ys - lcy) / (SH * 0.30)) ** 2)
    mask = gy[:, None] * gx[None, :]
    gx2 = np.exp(-((_xs - lcx) / (SW * 0.16)) ** 2); gy2 = np.exp(-((_ys - lcy) / (SH * 0.13)) ** 2)
    mask2 = gy2[:, None] * gx2[None, :]
    flick = 1.0
    if t > 9: flick *= 0.8 + 0.2 * (math.sin(t * 23) * math.sin(t * 7.3) > -0.55)
    if t > 13: flick *= 0.55 + 0.45 * rr.random() ** 0.5
    black = inr(t, BLACK)
    if black: flick = 0.0
    amb = 0.02 if black else 0.13
    light = amb + 1.0 * mask * flick + 0.35 * mask2 * flick
    f = f * light[..., None] * np.array([1.0, 0.94, 0.80], np.float32)

    # 漂う霧
    ox = int(t * 16) % SW; oy = int(t * 5) % SH
    tex = FOGTEX[oy:oy + SH, ox:ox + SW]
    hw = np.exp(-((_ys - vpy) / (SH * 0.25)) ** 2)[:, None] * 0.7 + 0.3
    haze = tex * (0.04 + 0.20 * mask * flick) * hw
    f += haze[..., None] * np.array([0.78, 0.80, 0.84], np.float32)

    # 光に舞うホコリ
    if flick > 0:
        dl = Image.new("L", (SW, SH), 0); dd = ImageDraw.Draw(dl)
        for u, v, dep, ph in DUST:
            x = ((u + 0.03 * math.sin(t * 0.7 + ph * 9) - shx / SW * (1 + dep)) % 1) * SW
            y = ((v + t * 0.012 * (0.5 + ph)) % 1) * SH
            m = mask[min(SH - 1, max(0, int(y))), min(SW - 1, max(0, int(x)))] * flick
            if m < 0.05: continue
            rad = 1 + dep * 3
            dd.ellipse([x - rad, y - rad, x + rad, y + rad], fill=int(255 * m * (0.35 + 0.5 * dep)))
        dl = np.asarray(dl.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
        f += dl[..., None] * 0.5
    return np.clip(f, 0, 1)

# ================= VHS後処理 =================
_oys = np.arange(OH)
SL = np.where((_oys // 2) % 2 == 1, 0.86, 1.0).astype(np.float32)[:, None, None]
_ox = np.arange(OW, dtype=np.float32)
VIG = np.exp(-(((_ox[None, :] - OW / 2) / (OW * 0.78)) ** 2 + ((_oys[:, None] - OH / 2) / (OH * 0.72)) ** 2)).astype(np.float32)[..., None]

def vhs(a, t, R, rr, g=0.0):
    lum = (a * np.array([0.299, 0.587, 0.114], np.float32)).sum(2, keepdims=True)
    a = lum + (a - lum) * 0.7
    a = a * np.array([0.95, 1.02, 1.05], np.float32)
    a = 0.045 + a * 0.95
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((OW, OH), Image.BILINEAR)
    y, cb, cr = img.convert("YCbCr").split()
    y = y.resize((OW // 2, OH), Image.BILINEAR).resize((OW, OH), Image.BILINEAR)
    cb = ImageChops.offset(cb.resize((OW // 6, OH), Image.BILINEAR).resize((OW, OH), Image.BILINEAR), 5 + int(g * 14), 0)
    cr = ImageChops.offset(cr.resize((OW // 6, OH), Image.BILINEAR).resize((OW, OH), Image.BILINEAR), -3 - int(g * 8), 0)
    out = np.asarray(Image.merge("YCbCr", (y, cb, cr)).convert("RGB"), np.float32) / 255
    # トラッキングの揺れ
    off = (np.sin(_oys * 0.004 + t * 2.7) * 2.0).astype(np.int32)
    if g > 0.05:
        off = off + (np.sin(_oys * 0.006 + rr.random() * 9) * 28 * g + (R.random(OH) < 0.02 * g) * R.integers(-60, 60, OH)).astype(np.int32)
    off[-36:] += R.integers(-25, 25, 36)
    idx = (np.arange(OW)[None, :] - off[:, None]) % OW
    out = out[_oys[:, None], idx]
    if rr.random() < 0.04 + g * 0.5:
        y0 = rr.randint(0, OH - 60); hh = rr.randint(3, 40)
        out[y0:y0 + hh] = np.clip(np.roll(out[y0:y0 + hh], rr.randint(-80, 80), 1) + 0.25, 0, 1)
    out = out * SL
    n = R.normal(0, 0.035, (OH // 3, OW // 3)).astype(np.float32)
    out = out + np.repeat(np.repeat(n, 3, 0), 3, 1)[..., None]
    return np.clip(out * VIG, 0, 1)

def snow(R, bright):
    s = (R.random((OH // 3, OW // 6)) * 255).astype(np.uint8)
    a = np.asarray(Image.fromarray(s).resize((OW, OH), Image.BILINEAR), np.float32) / 255
    a = (a ** 1.6) * bright
    return np.clip(np.repeat(a[..., None], 3, 2) * SL * VIG, 0, 1)

def dark(R):
    n = R.normal(0, 0.012, (OH // 3, OW // 3)).astype(np.float32)
    a = 0.04 + np.repeat(np.repeat(n, 3, 0), 3, 1)[..., None]
    return np.clip(np.repeat(a, 3, 2) * SL * VIG, 0, 1)

# ================= 文字 =================
_tcache = {}
def text_img(txt, size, color, font=SERIF):
    key = (txt, size, color, font)
    if key in _tcache: return _tcache[key]
    fnt = ImageFont.truetype(font, size)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    bb = tmp.multiline_textbbox((0, 0), txt, font=fnt, align="center", spacing=int(size * 0.35))
    pad = 40; w = int(bb[2] - bb[0]) + pad * 2; h = int(bb[3] - bb[1]) + pad * 2
    sh = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sh).multiline_text((pad - bb[0], pad - bb[1]), txt, font=fnt, fill=255, align="center", spacing=int(size * 0.35))
    glow = sh.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(9))
    a = np.clip(np.asarray(glow, np.float32) * 1.6, 0, 235)
    im = np.zeros((h, w, 4), np.float32); im[..., 3] = a
    m = np.asarray(sh, np.float32) / 255
    im[..., :3] = np.array(color, np.float32)[None, None, :] * m[..., None]
    im[..., 3] = np.maximum(im[..., 3], m * 255)
    _tcache[key] = im
    return im

def paste_text(base, txt, size, color, cy, alpha, jitter=(0, 0)):
    ti = text_img(txt, size, color)
    h, w = ti.shape[:2]
    x0 = (OW - w) // 2 + jitter[0]; y0 = int(cy - h / 2) + jitter[1]
    region = base[y0:y0 + h, x0:x0 + w]
    al = ti[..., 3:4] / 255 * alpha
    region[:] = region * (1 - al) + ti[..., :3] / 255 * al

def fade(t, a, b, fi=0.4, fo=0.4):
    return max(0.0, min(1.0, (t - a) / fi, (b - t) / fo))

def osd(base, t):
    im = Image.fromarray((base * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(MONO, 46); f2 = ImageFont.truetype(MONO, 36)
    def tx(xy, s, f, c=(235, 235, 235)):
        d.text((xy[0] + 3, xy[1] + 3), s, font=f, fill=(0, 0, 0)); d.text(xy, s, font=f, fill=c)
    if int(t * 1.6) % 2 == 0:
        d.ellipse([84, 188, 116, 220], fill=(0, 0, 0)); d.ellipse([80, 184, 112, 216], fill=(230, 30, 30))
    tx((130, 175), "REC", f1)
    tx((OW - 250, 175), "SP", f1)
    d.rectangle([OW - 150, 186, OW - 76, 214], outline=(235, 235, 235), width=4)
    d.rectangle([OW - 76, 194, OW - 68, 206], fill=(235, 235, 235))
    d.rectangle([OW - 144, 192, OW - 128, 208], fill=(235, 235, 235))   # 電池残りわずか
    secs = 31 + int(t - TAPE_START)
    tx((80, 245), "AUG.13.2026", f2)
    tx((80, 290), f"AM 2:{7 + secs // 60:02d}:{secs % 60:02d}", f2)
    tx((OW - 290, 245), "NIGHTSHOT", f2)
    return np.asarray(im, np.float32) / 255

# ================= フレーム =================
def render(i):
    t = i / FPS
    R = np.random.default_rng(1000 + i); rr = random.Random(i)
    if t < 0.45:                                     # 冒頭フラッシュ
        a = FACE * (rr.random() > 0.35)
        out = vhs(a, t, R, rr, g=0.35) * 0.75 + snow(R, 0.5) * 0.4
    elif t < 2.6:                                    # フック
        out = snow(R, 0.18)
        paste_text(out, HOOK[2], 66, (238, 238, 238), OH * 0.45, fade(t, HOOK[0], HOOK[1], 0.3, 0.3))
    elif t < TAPE_START:
        out = snow(R, 0.85)
    elif t < SCARE[0]:                               # 本編
        g = 0.0
        if t > 13 and rr.random() < 0.06: g = 0.3
        for a, b, *_ in GHOST:
            if abs(t - a) < 0.07 or abs(t - b) < 0.07: g = max(g, 0.35)
        if t < TAPE_START + 0.3: g = 0.8 * (1 - (t - TAPE_START) / 0.3)
        out = vhs(scene(t, R, rr), t, R, rr, g)
        out = osd(out, t)
        for a, b, txt, c in SUBS:
            if a <= t < b:
                jit = (rr.randint(-4, 4), rr.randint(-2, 2)) if (c[1] < 100 and rr.random() < 0.2) else (0, 0)
                paste_text(out, txt, 64, c, OH * 0.62, fade(t, a, b), jit)
    elif t < SCARE[1]:                               # ジャンプスケア
        k = t - SCARE[0]
        if k < 0.25 and i % 3 == 2:
            a = np.zeros_like(FACE)
        else:
            z = 1 + 0.32 * min(1, k / 0.22)
            sh = int(16 * (1 - k / 1.2))
            im = Image.fromarray((FACE * 255).astype(np.uint8)).resize((int(SW * z), int(SH * z)), Image.BILINEAR)
            l = (im.width - SW) // 2 + rr.randint(-sh, sh); tp = (im.height - SH) // 2 + rr.randint(-sh, sh)
            a = np.asarray(im.crop((l, tp, l + SW, tp + SH)), np.float32) / 255
            a = a * np.array([1.12, 0.92, 0.92], np.float32)
            if rr.random() < 0.1: a = 1 - a
        out = vhs(np.clip(a, 0, 1), t, R, rr, g=0.3)
    elif t < STATIC2[1]:
        out = snow(R, 0.9 * (1 - 0.5 * (t - STATIC2[0])))
    elif t < LOOP_STATIC:                            # エンディング
        out = dark(R)
        for a, b, txt, c, y in ENDING:
            if a <= t < b:
                sz = 48 if y > 0.5 else 70
                jit = (rr.randint(-3, 3), 0) if (c[1] < 100 and rr.random() < 0.12) else (0, 0)
                paste_text(out, txt, sz, c, OH * y, fade(t, a, b, 0.8, 0.3), jit)
    else:
        out = snow(R, 0.7)
    return (np.clip(out, 0, 1) * 255).astype(np.uint8).tobytes()

# ================= 音 =================
def audio(path):
    SR = 44100; N = int(T * SR); ta = np.arange(N) / SR
    R = np.random.default_rng(42)
    L = np.zeros(N); Rr = np.zeros(N)
    def place(sig, t0, gain=1.0, pan=0.0):
        i = int(t0 * SR); n = min(len(sig), N - i)
        if n <= 0 or i < 0: return
        gl = math.cos((pan + 1) * math.pi / 4) * 1.414; gr = math.sin((pan + 1) * math.pi / 4) * 1.414
        L[i:i + n] += sig[:n] * gain * gl; Rr[i:i + n] += sig[:n] * gain * gr
    def band(x, lo, hi, order=2):
        return ss.sosfilt(ss.butter(order, [lo, hi], btype='band', fs=SR, output='sos'), x)
    def lowp(x, fc): return ss.sosfilt(ss.butter(2, fc, fs=SR, output='sos'), x)
    def highp(x, fc): return ss.sosfilt(ss.butter(2, fc, btype='high', fs=SR, output='sos'), x)
    def env(a, b, fi=0.05, fo=0.05):
        return np.clip(np.minimum((ta - a) / fi, (b - ta) / fo), 0, 1)

    tape = env(TAPE_START, SCARE[0], 0.02, 0.02)
    # テープのヒスノイズとハム
    hiss = highp(R.normal(0, 1, N), 3000) * 0.025 + np.sin(2 * np.pi * 60 * ta) * 0.008 + np.sin(2 * np.pi * 120 * ta) * 0.004
    L += hiss * tape; Rr += hiss * tape
    st = highp(R.normal(0, 1, N), 800)
    stat = st * (0.45 * env(0, 0.45, 0.005, 0.02) + 0.10 * env(0.45, 2.6, 0.02, 0.02) + 0.35 * env(2.6, TAPE_START, 0.02, 0.01)
                 + 0.45 * env(*STATIC2, 0.005, 0.3) * np.exp(-np.maximum(ta - STATIC2[0], 0) * 1.2) + 0.3 * env(LOOP_STATIC, T, 0.01, 0.01))
    L += stat; Rr += stat * 0.95
    # 低いうなり(テープのよれで揺れる)
    wow = 1 + 0.003 * np.sin(2 * np.pi * 0.5 * ta)
    ph = np.cumsum(2 * np.pi * 55 * wow / SR)
    drone = 0.5 * np.sin(ph) + 0.4 * np.sin(ph * 1.06) + 0.2 * np.sin(ph * 2.013)
    dr = drone * (0.05 + 0.08 * np.clip((ta - 12) / 8, 0, 1)) * tape + drone * 0.05 * env(END_BLACK, LOOP_STATIC, 1.0, 0.2)
    L += dr; Rr += dr
    # 風
    w1 = lowp(R.normal(0, 1, N), 400) * (0.5 + 0.5 * np.sin(ta * 0.7) ** 2) * 0.35 * tape
    w2 = lowp(R.normal(0, 1, N), 400) * (0.5 + 0.5 * np.cos(ta * 0.53) ** 2) * 0.35 * tape
    L += w1; Rr += w2
    # 虫の声(9.6秒で止む)
    for fq, pan, per, off in ((4300, -0.6, 0.85, 0.0), (4700, 0.5, 1.1, 0.3), (3900, 0.1, 0.7, 0.5)):
        t0 = TAPE_START + off
        while t0 < 9.6:
            n = int(0.28 * SR); tt = np.arange(n) / SR
            ch = np.sin(2 * np.pi * fq * tt) * (np.sin(2 * np.pi * 28 * tt) > 0.2) * np.sin(np.pi * tt / 0.28)
            place(ch * 0.035, t0, 1, pan); t0 += per * (0.9 + 0.2 * R.random())
    # 砂利の足音
    def gravel(g, muffle=False):
        n = int(0.22 * SR); s = np.zeros(n)
        for _ in range(60):
            p = int(min(n - 300, abs(R.normal(0.035, 0.03)) * SR)); ln = R.integers(60, 260)
            s[p:p + ln] += R.normal(0, 1, ln) * np.exp(-np.arange(ln) / (ln / 4)) * R.uniform(0.2, 1)
        s = highp(s, 900) * 0.6
        tt = np.arange(n) / SR
        s += (lowp(R.normal(0, 1, n), 300) * 2.5 + np.sin(2 * np.pi * 62 * tt)) * np.exp(-tt * 30) * 0.5
        if muffle: s = lowp(s, 2200)
        return s * g
    steps = np.where(np.diff(np.floor(_zc / 0.62)) > 0)[0]
    for k, idx in enumerate(steps):
        t0 = _tt[idx]
        if t0 < T: place(gravel(0.8), t0, 1, 0.15 * (1 if k % 2 else -1))
    t0 = 9.05
    while t0 < 20.45:   # もうひとつの足音: 自分が止まっても近づいてくる
        g = 0.35 + 0.65 * (t0 - 9) / 11.5
        place(gravel(g, muffle=t0 < 17), t0, 1, 0.55 - 0.5 * (t0 - 9) / 11.5); t0 += 0.55
    # 息づかい
    t0 = 3.2
    while t0 < 20.4:
        per = 3.2 if t0 < 13 else (1.8 if t0 < 18 else 1.0)
        gn = 0.05 if t0 < 13 else (0.09 if t0 < 18 else 0.14)
        for part, ln, gg in ((0, 0.4, 0.8), (0.45, 0.5, 1.0)):
            n = int(ln * per * SR); tt = np.arange(n) / SR
            b = band(R.normal(0, 1, n), 400, 2200) * np.sin(np.pi * tt / (ln * per)) ** 2
            place(b * gn * gg, t0 + part * per, 1, 0)
        t0 += per
    n = int(0.35 * SR); tt = np.arange(n) / SR
    place(band(R.normal(0, 1, n), 500, 3000) * np.exp(-tt * 6) * 0.3, 19.86, 1, 0)   # 息をのむ
    # 不協和音のライザー
    rise = sum(np.sin(2 * np.pi * f * ta) for f in (1180, 1251, 1327, 1405)) * 0.025 * np.clip((ta - 15.5) / 5, 0, 1) ** 2 * (ta < 20.5)
    L += rise; Rr += rise
    # 懐中電灯のちらつき
    for a, b in BLACK:
        n = int(min(0.12, b - a) * SR)
        place(highp(R.normal(0, 1, n), 2000) * (R.random(n) < 0.05) * 0.5, a, 1, 0)
    # 一瞬の影
    n = int(0.6 * SR); tt = np.arange(n) / SR
    place(np.sin(2 * np.pi * 45 * tt) * np.exp(-tt * 5) * 0.4, 8.0, 1, 0.4)
    # ささやき「ねぇ」
    def whisper(dur=1.1):
        n = int(dur * SR); tt = np.arange(n) / SR
        nz = R.normal(0, 1, n)
        nasal = band(nz, 200, 350) * np.clip(1 - np.abs(tt - 0.08) / 0.08, 0, 1) * 1.5
        e = band(nz, 430, 550) * 1.0 + band(nz, 1750, 2050) * 0.7 + band(nz, 2450, 2750) * 0.4 + highp(nz, 4000) * 0.08
        e *= np.clip((tt - 0.1) / 0.06, 0, 1) * np.clip((dur - tt) / 0.5, 0, 1)
        v = (nasal + e) * 3
        ir = R.normal(0, 1, int(0.9 * SR)) * np.exp(-np.arange(int(0.9 * SR)) / SR / 0.22)
        wet = ss.fftconvolve(v, ir)[:n + int(0.9 * SR)] * 0.02
        out = np.zeros(len(wet)); out[:n] += v; out += wet
        return out
    place(whisper(), 15.7, 0.5, -0.85)
    place(whisper(), 18.4, 0.8, 0.75)
    place(whisper(1.4), 28.0, 0.9, 0.0)
    # 直前の無音
    sil = 1 - env(20.5, SCARE[0], 0.02, 0.005)
    L *= sil; Rr *= sil
    # ジャンプスケア
    def screech(dur):
        n = int(dur * SR); tt = np.arange(n) / SR
        s = np.sin(2 * np.pi * (900 * tt + 700 * tt ** 2 + 220 * np.sin(2 * np.pi * 31 * tt) / 31)) * 0.5
        s += np.sin(2 * np.pi * (1330 * tt + 1050 * tt ** 2 + 300 * np.sin(2 * np.pi * 47 * tt) / 47)) * 0.35
        s += np.clip(R.normal(0, 1, n), -2, 2) * 0.4 + np.sign(np.sin(2 * np.pi * 70 * tt)) * 0.3
        s *= np.exp(-np.maximum(tt - dur * 0.7, 0) * 10) * np.minimum(1, tt * 200)
        s += np.sin(2 * np.pi * 40 * tt) * np.exp(-tt * 3) * 1.2
        return s
    place(screech(1.3), SCARE[0], 0.9, 0)
    place(screech(0.45), 0.0, 0.6, 0)
    ring = np.sin(2 * np.pi * 4200 * ta) * 0.02 * np.exp(-np.maximum(ta - STATIC2[1], 0) * 0.7) * (ta > STATIC2[1]) * (ta < LOOP_STATIC)
    L += ring; Rr += ring
    st = np.stack([L, Rr], 1)
    st = np.tanh(st * 1.1)
    st *= 0.95 / np.abs(st).max()
    pcm = (st * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

if __name__ == "__main__":
    wav = os.path.join(WORK, "kimodameshi_audio.wav")
    audio(wav)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
                          "-preset", "medium", "-maxrate", "6M", "-bufsize", "12M", "-c:a", "aac", "-b:a", "192k",
                          "-movflags", "+faststart", "-shortest", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for k, fr in enumerate(pool.imap(render, range(NF), chunksize=6)):
            p.stdin.write(fr)
            if k % 150 == 0: print(k, "/", NF, flush=True)
    p.stdin.close(); p.wait(); print("done", OUT)
