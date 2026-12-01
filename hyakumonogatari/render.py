# -*- coding: utf-8 -*-
"""百物語 — 映像レンダラ。全カットを numpy / PIL / OpenCV で手続き的に描く(素材画像なし)。
  python3 render.py [回]                  1 本ぶんを描画して音声と合成(回: full / 98 / 99 / 100。省略時 full)
  python3 render.py [回] --stills 20,75   指定秒の静止画を build/<回>/stills/ に書き出す
  python3 render.py [回] --thumb          サムネイルを書き出す
"""
import os, sys, json, math, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from script import paths, candle_order
W, H, FPS = 1280, 720, 24
EP = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "full"
BUILD, OUTPUT = paths(EP, HERE)
TL = json.load(open(os.path.join(BUILD, "timeline.json")))
SC, LINES, TOTAL, META = TL["scenes"], TL["lines"], TL["total"], TL["meta"]

class Marks(dict):
    """この回に無いきっかけは「まだ来ない(はるか先)」として扱う"""
    def __missing__(s, k): return 1e9
MK = Marks(TL["marks"]); MK.update(META.get("pre", {}))     # pre: 前の回までに消えている蝋燭
SERIF_B = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SERIF_R = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

_fonts = {}
def font(size, path=SERIF_B):
    k = (size, path)
    if k not in _fonts: _fonts[k] = ImageFont.truetype(path, size, index=0)
    return _fonts[k]

def sn(t, seed=0.0):
    """なめらかな擬似ノイズ(-1〜1)"""
    return (math.sin(t * 1.0 + seed * 12.9) + 0.5 * math.sin(t * 2.3 + seed * 7.1) + 0.25 * math.sin(t * 5.1 + seed * 3.3)) / 1.75

def ss(x, a=0.0, b=1.0):
    if b <= a: return 0.0 if x < a else 1.0
    x = min(1.0, max(0.0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

def arr(img):
    return np.asarray(img, np.float32) / 255.0

def blur(a, r):
    return cv2.GaussianBlur(a, (0, 0), r) if r > 0 else a

def zoom(a, z, cx=W / 2, cy=H / 2, dx=0.0, dy=0.0):
    M = np.float32([[z, 0, cx - z * cx + dx], [0, z, cy - z * cy + dy]])
    return cv2.warpAffine(a, M, (a.shape[1], a.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = np.clip(1.15 - (((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2), 0.0, 1.0)[..., None] ** 0.9
_g = np.random.default_rng(5)
GRAIN = [cv2.resize(_g.standard_normal((H // 2, W // 2)).astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
         + _g.standard_normal((H, W, 1)).astype(np.float32) * 0.5 for _ in range(8)]


# ───────── 文字 ─────────
def text_layer(lines, size, color=(232, 226, 214), spacing=1.5, path=SERIF_B, tracking=0, glow=0):
    """横書きの文字列(複数行・中央揃え)を RGBA(float) にして返す"""
    f = font(size, path)
    ws = [sum(f.getlength(c) + tracking for c in ln) for ln in lines]
    w = int(max(ws)) + 60; h = int(size * spacing * len(lines)) + 60
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = (w - ws[i]) / 2; y = 30 + i * size * spacing
        for c in ln:
            d.text((x, y), c, font=f, fill=255); x += f.getlength(c) + tracking
    a = arr(im)
    if glow: a = np.clip(a + blur(a, glow) * 0.6, 0, 1)
    return np.float32(color) / 255.0, a

def vtext_layer(s, size, color=(232, 226, 214), pitch=1.12, glow=0):
    """縦書き(1 行)"""
    f = font(size)
    w = size + 60; h = int(size * pitch * len(s)) + 60
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    for i, c in enumerate(s):
        cw = f.getlength(c)
        d.text((30 + (size - cw) / 2, 30 + i * size * pitch), c, font=f, fill=255)
    a = arr(im)
    if glow: a = np.clip(a + blur(a, glow) * 0.7, 0, 1)
    return np.float32(color) / 255.0, a

def paste(frame, layer, cx, cy, alpha=1.0, shadow=0.0):
    """layer=(色, アルファ) を中心 (cx,cy) に合成"""
    col, a = layer
    h, w = a.shape; x0 = int(cx - w / 2); y0 = int(cy - h / 2)
    xa, ya = max(0, x0), max(0, y0); xb, yb = min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb: return
    aa = a[ya - y0:yb - y0, xa - x0:xb - x0]
    reg = frame[ya:yb, xa:xb]
    if shadow:
        sh = blur(aa, 5) * shadow * alpha
        reg *= (1 - np.clip(sh * 1.6, 0, 1))[..., None]
    aa = (aa * alpha)[..., None]
    reg[:] = reg * (1 - aa) + col * aa


# ───────── 字幕 ─────────
_subs = {}
def wrap(s, n=25):
    if len(s) <= n: return [s]
    best, bi = 99, None
    for i, c in enumerate(s[:-1]):
        if c in "、。" and abs(i + 1 - len(s) / 2) < best: best, bi = abs(i + 1 - len(s) / 2), i + 1
    return [s[:bi], s[bi:]] if bi else [s[:len(s) // 2], s[len(s) // 2:]]

def subtitle(frame, t):
    for i, ln in enumerate(LINES):
        if ln["who"] == "X" or not ln["text"]: continue
        a, b = ln["t"] - 0.12, ln["t"] + ln["dur"] + 0.45
        if i + 1 < len(LINES): b = min(b, LINES[i + 1]["t"] - 0.14)
        if a <= t <= b:
            if i not in _subs:
                who = ln["who"]
                if who == "C": _subs[i] = text_layer(wrap(ln["text"]), 36, (214, 70, 58), tracking=10, glow=3)
                elif who == "M": _subs[i] = text_layer(wrap(ln["text"]), 32, (190, 226, 196), tracking=3)
                elif who == "W": _subs[i] = text_layer(wrap(ln["text"]), 32, (190, 186, 180), tracking=6, path=SERIF_R)
                else: _subs[i] = text_layer(wrap(ln["text"]), 33, (236, 230, 218), tracking=2)
            al = min(1.0, (t - a) / 0.25, (b - t) / 0.25)
            lay = _subs[i]
            paste(frame, lay, W / 2, H - 78 - (lay[1].shape[0] - 110) / 2, al * 0.96, shadow=0.9)
            return


# ───────── 蝋燭の間 ─────────
class Candles:
    POS = [(400, 560, 1.0), (640, 604, 1.14), (880, 560, 1.0)]   # 接地点と大きさ
    OUT = ["out1", "out3", "out2"]                                 # 左→右→中央の順に消える

    def __init__(s):
        im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 446], fill=(198, 184, 156))
        for x in range(0, W + 1, 64): d.line([(x, 66), (x, 372)], fill=(38, 27, 18), width=3)
        for y in range(66, 373, 76): d.line([(0, y), (W, y)], fill=(38, 27, 18), width=3)
        d.rectangle([0, 372, W, 436], fill=(64, 44, 28))
        for x in range(0, W + 1, 320): d.rectangle([x - 10, 60, x + 10, 440], fill=(26, 17, 10))
        d.rectangle([0, 0, W, 66], fill=(24, 16, 10)); d.rectangle([0, 432, W, 448], fill=(20, 13, 8))
        d.rectangle([0, 448, W, H], fill=(112, 106, 66))
        for xb in (-900, -160, 640 - 60, 640 + 60, 1440, 2180):       # 畳の縁
            d.line([(640 + (xb - 640) * 0.42, 448), (xb, H)], fill=(18, 20, 14), width=7)
        al = arr(im)
        r = np.random.default_rng(1)
        al[:446] *= (1 + 0.05 * blur(r.standard_normal((446, W, 1)).astype(np.float32), 3) * 3)[..., None] if False else 1
        al[:446] *= 1 + 0.06 * cv2.resize(r.standard_normal((45, 128)).astype(np.float32), (W, 446))[..., None]
        al[448:] *= (1 + 0.10 * r.standard_normal((H - 448, 1, 1)).astype(np.float32)) * np.linspace(1.0, 0.75, H - 448, dtype=np.float32)[:, None, None]
        s.albedo = np.clip(al, 0, 1)
        s.fl = []; s.L = []
        for (cx, cy, k) in s.POS:
            fx, fy = cx, cy - (70 + 100 + 30) * k
            s.fl.append((fx, fy))
            dw = np.sqrt((XX - fx) ** 2 + (YY - fy) ** 2)
            df = np.sqrt((XX - fx) ** 2 + ((YY - cy) * 2.6) ** 2 + 60 ** 2)
            L = np.where(YY < 447, 1.0 / (1 + (dw / 150) ** 2.2), 1.25 / (1 + (df / 170) ** 2.2))
            s.L.append(L.astype(np.float32))
        s.sprites = [s._candle(k) for (_, _, k) in s.POS]
        g = np.mgrid[-200:201, -200:201].astype(np.float32); rr = np.sqrt(g[0] ** 2 + g[1] ** 2)
        s.halo = (np.exp(-(rr / 26) ** 2) * 0.55 + np.exp(-(rr / 90) ** 2) * 0.16)[..., None] * np.float32([1.0, 0.55, 0.2])
        # 部屋の隅に立つもの(第百話でだけ、うっすら見える)
        fm = Image.new("L", (W, H), 0); d = ImageDraw.Draw(fm)
        x0 = 1010
        d.ellipse([x0 - 30, 150, x0 + 30, 226], fill=255)
        d.polygon([(x0 - 34, 180), (x0 + 34, 180), (x0 + 44, 330), (x0 + 36, 462), (x0 - 36, 462), (x0 - 44, 330)], fill=255)
        s.fig = blur(arr(fm), 5)[..., None]
        ff = Image.new("L", (W, H), 0); d = ImageDraw.Draw(ff)
        d.ellipse([x0 - 9, 172, x0 + 9, 222], fill=255)
        s.figface = blur(arr(ff), 3)[..., None]
        s.tfin = MK["final_start"]

    def _candle(s, k):
        S = 3; w, h = int(120 * k), int(214 * k)
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        u = k * S; cx = w * S / 2; by = h * S - 6 * u
        iron = (30, 26, 22, 255)
        d.ellipse([cx - 34 * u, by - 12 * u, cx + 34 * u, by + 4 * u], fill=iron)
        d.rectangle([cx - 3.5 * u, by - 70 * u, cx + 3.5 * u, by - 4 * u], fill=iron)
        d.ellipse([cx - 9 * u, by - 46 * u, cx + 9 * u, by - 34 * u], fill=iron)
        d.ellipse([cx - 26 * u, by - 78 * u, cx + 26 * u, by - 64 * u], fill=(44, 38, 32, 255))
        ty = by - 172 * u; dy = by - 72 * u
        d.polygon([(cx - 10 * u, dy), (cx + 10 * u, dy), (cx + 16 * u, ty), (cx - 16 * u, ty)], fill=(226, 214, 186, 255))
        d.ellipse([cx - 16 * u, ty - 5 * u, cx + 16 * u, ty + 5 * u], fill=(246, 236, 206, 255))
        d.line([(cx, ty), (cx, ty - 13 * u)], fill=(26, 18, 12, 255), width=int(4 * u))
        im = im.resize((w, h), Image.LANCZOS)
        a = arr(im); rgb, al = a[..., :3].copy(), a[..., 3:]
        xs = np.linspace(-1, 1, w, dtype=np.float32)[None, :, None]
        ys = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        rgb *= (1 - 0.45 * np.abs(xs)) * (0.25 + 0.75 * np.clip(1 - (ys - 0.2) / 0.55, 0.12, 1))
        return rgb, al

    def _flame(s, k, inten, sway, hs):
        w, h = int(84 * k), int(100 * k)
        x = (np.arange(w, dtype=np.float32) - w / 2)[None, :]
        v = ((h - 6 * k - np.arange(h, dtype=np.float32)) / (66 * k * hs))[:, None]
        vc = np.clip(v, 0, 1)
        r = 15.5 * k * np.sqrt(vc) * (1 - vc) ** 0.85 * 1.9 + 1e-3
        cxv = sway * 20 * k * vc ** 1.6
        ins = np.clip(1 - np.abs(x - cxv) / r, 0, 1) * ((v > 0) & (v < 1))
        outer = ins ** 0.7; core = np.clip((ins - 0.35) / 0.4, 0, 1) * np.clip(vc * 6, 0, 1)
        blue = np.clip((0.22 - vc) / 0.22, 0, 1) * ins
        rgb = outer[..., None] * np.float32([1.0, 0.42, 0.06]) * 0.85 + core[..., None] * np.float32([0.9, 0.82, 0.55])
        rgb = rgb * (1 - 0.8 * blue[..., None]) + blue[..., None] * np.float32([0.12, 0.2, 0.75]) * 0.7
        return blur(rgb * inten, 0.8 * k)

    def state(s, i, t):
        """(明るさ, 傾き, 高さ, 消えてからの秒数)"""
        To = MK[s.OUT[i]]
        nerv = 1.0 + 2.2 * ss(t, MK["heart_on"], MK["out3"]) if i == 1 else 1.0
        I = 1 + 0.07 * nerv * sn(t * 7.3, i) + 0.05 * nerv * sn(t * 15.1, i + 5)
        sw = 0.10 * sn(t * 2.1, i + 9) * nerv + 0.06 * sn(t * 6.7, i + 3) * nerv
        hs = 1 + 0.07 * sn(t * 4.3, i + 2) * nerv
        if t > To - 0.22:
            p = (t - (To - 0.22)) / 0.36
            if p >= 1: return 0.0, 0.0, 0.0, t - To
            I *= (1 - p) ** 1.5; sw += 2.6 * math.sin(p * math.pi * 0.5) * (1 if i != 1 else -1); hs *= 1 - 0.7 * p
        return I, sw, hs, -1.0

    def __call__(s, t, lt, dur):
        st = [s.state(i, t) for i in range(3)]
        lum = np.full((H, W), 0.004, np.float32)
        for i in range(3):
            if st[i][0] > 0: lum += s.L[i] * st[i][0]
        f = s.albedo * lum[..., None] * np.float32([1.0, 0.60, 0.29])
        if t > s.tfin:
            g = ss(t, s.tfin + 14, s.tfin + 40) * (0.5 + 0.5 * ss(t, MK["heart_on"], MK["out3"]))
            f *= 1 - 0.93 * g * s.fig
            f += s.figface * lum[..., None] * g * np.float32([0.55, 0.42, 0.3]) * 0.45
        tot = sum(x[0] for x in st)
        for i, (cx, cy, k) in enumerate(s.POS):
            rgb, al = s.sprites[i]; h, w = al.shape[:2]
            x0, y0 = int(cx - w / 2), int(cy - h + 6 * k)
            br = 0.02 + 0.85 * st[i][0] + 0.06 * (tot - st[i][0])
            reg = f[y0:y0 + h, x0:x0 + w]
            reg[:] = reg * (1 - al) + rgb * al * br * np.float32([1.0, 0.72, 0.42])
        for i, (cx, cy, k) in enumerate(s.POS):
            I, sw, hs, off = st[i]; fx, fy = s.fl[i]
            wy = cy - (70 + 100 + 13) * k        # 芯の先
            if I > 0:
                fl = s._flame(k, min(I, 1.3), sw, hs); h, w = fl.shape[:2]
                x0, y0 = int(fx - w / 2), int(wy + 12 * k - h)
                f[y0:y0 + h, x0:x0 + w] += fl
                f[int(fy) - 200:int(fy) + 201, int(fx) - 200:int(fx) + 201] += s.halo * I * 0.8
            elif off >= 0:
                e = math.exp(-off / 0.9)
                cv2.circle(f, (int(cx), int(wy)), max(1, int(2 * k)), (0.9 * e, 0.16 * e, 0.02 * e), -1, cv2.LINE_AA)
                if off < 6 and tot > 0.05:
                    sm = np.zeros((300, 160), np.float32); rise = min(280, off * 110)
                    pts = [(80 + (10 * math.sin(y / 34 + off * 1.6 + i) + 6 * math.sin(y / 13 - off * 2.2)) * (y / 110) + y * 0.05, 298 - y)
                           for y in np.arange(0, rise, 6)]
                    for a, b in zip(pts[:-1], pts[1:]):
                        yy = 298 - a[1]
                        cv2.line(sm, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), float(1 - yy / 290), int(2 + yy / 50), cv2.LINE_AA)
                    sm = blur(sm, 4) * (1 - off / 6) * 0.10 * tot
                    f[int(wy) - 298:int(wy) + 2, int(cx) - 80:int(cx) + 80] += sm[..., None] * np.float32([1.0, 0.75, 0.5])
        if t > s.tfin:
            f = zoom(f, 1 + 0.30 * ss(t, s.tfin, MK["out3"]), 640, 400)
        return f, 0.020, 1.0


# ───────── 百本の蝋燭の間(第一話からのシリーズ) ─────────
class Hall:
    """10 段 × 10 列の蝋燭が座敷に並ぶ。前の回までに消えたぶんは消えたまま、この回の一本は "out" で吹き消される"""
    VP = (640.0, 40.0); YN = 606.0; FFAR = 0.50; WB = 292; NG = 6

    def __init__(s):
        im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im); WB = s.WB
        d.rectangle([0, 0, W, WB], fill=(198, 184, 156))
        for x in range(0, W + 1, 64): d.line([(x, 0), (x, 216)], fill=(38, 27, 18), width=3)
        for y in (64, 140, 216): d.line([(0, y), (W, y)], fill=(38, 27, 18), width=3)
        d.rectangle([0, 216, W, 280], fill=(64, 44, 28))
        for x in range(0, W + 1, 320): d.rectangle([x - 10, 0, x + 10, 284], fill=(26, 17, 10))
        d.rectangle([0, 278, W, WB + 2], fill=(20, 13, 8))
        d.rectangle([0, WB + 2, W, H], fill=(112, 106, 66))
        k0 = (WB - s.VP[1]) / (H - s.VP[1])
        for xb in (-1500, -430, 640 - 110, 640 + 110, 1710, 2780):       # 畳の縁
            d.line([(640 + (xb - 640) * k0, WB + 2), (xb, H)], fill=(18, 20, 14), width=7)
        al = arr(im); r = np.random.default_rng(1)
        al[:WB] *= 1 + 0.06 * cv2.resize(r.standard_normal((30, 128)).astype(np.float32), (W, WB))[..., None]
        al[WB + 2:] *= (1 + 0.10 * r.standard_normal((H - WB - 2, 1, 1)).astype(np.float32))
        s.albedo = np.clip(al, 0, 1)

        n = META["n"]; order = candle_order()
        gone = set(order[:n - 1]); s.target = order[n - 1]
        s.cells = []                                   # 奥から手前へ: (段, 列, x, y, 大きさ, 状態)  状態: 0=消えている 1=灯っている 2=この回に消える
        for rr in range(9, -1, -1):
            f = 1.0 / (1 + rr / 9 * (1 / s.FFAR - 1)); y = s.VP[1] + (s.YN - s.VP[1]) * f
            for c in range(10):
                xn = 120 + c * 115.6 + (28.9 if rr % 2 else -28.9)
                st = 0 if (rr, c) in gone else (2 if (rr, c) == s.target else 1)
                s.cells.append((rr, c, 640 + (xn - 640) * f, y, f, st))
        # 光: 灯っている蝋燭をゆらぎの組ごとにまとめておき、毎フレームは数枚の足し算で済ませる
        s.G = [np.zeros((H, W), np.float32) for _ in range(s.NG)]
        s.Lt = np.zeros((H, W), np.float32); tot = np.zeros((H, W), np.float32)
        hw, hh = W // 2, H // 2; xs = XX[::2, ::2]; ys = YY[::2, ::2]
        for i, (rr, c, x, y, f, st) in enumerate(s.cells):
            fy = y - 104 * f
            wall = (0.45 + 0.55 * rr / 9) / (1 + ((xs - x) / 230) ** 2) * np.exp(-((ys - s.WB) / 420) ** 2)
            dfl = np.sqrt((xs - x) ** 2 + ((ys - y) * 2.3) ** 2 + (26 * f) ** 2)
            L = np.where(ys < s.WB, wall, 2.2 / (1 + (dfl / (95 * f)) ** 2.0)).astype(np.float32)
            L = cv2.resize(L, (W, H), interpolation=cv2.INTER_LINEAR)
            tot += L
            if st == 1: s.G[(rr * 3 + c * 5) % s.NG] += L
            elif st == 2: s.Lt = L
        lit = sum(1 for x in s.cells if x[5])
        s.expo = 2.9 / float(np.percentile(tot, 99.5)) * (100.0 / lit) ** 0.6        # 本数が減るほど部屋は暗くなる
        s.spr = {}; s.halo = {}
        for rr in range(10):
            f = 1.0 / (1 + rr / 9 * (1 / s.FFAR - 1))
            s.spr[rr] = s._candle(f)
            R = int(120 * f); g = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32); d2 = np.sqrt(g[0] ** 2 + g[1] ** 2)
            s.halo[rr] = (np.exp(-(d2 / (13 * f)) ** 2) * 0.50 + np.exp(-(d2 / (44 * f)) ** 2) * 0.10)[..., None] * np.float32([1.0, 0.55, 0.2])
        s.fl = Candles._flame
        tc = [x for x in s.cells if x[5] == 2][0]; s.tx, s.ty, s.tf = tc[2], tc[3], tc[4]

    def _candle(s, k):
        S = 4; w, h = int(64 * k), int(112 * k)
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        u = k * S; cx = w * S / 2; by = h * S - 5 * u
        iron = (30, 26, 22, 255)
        d.ellipse([cx - 19 * u, by - 7 * u, cx + 19 * u, by + 3 * u], fill=iron)
        d.rectangle([cx - 2.5 * u, by - 26 * u, cx + 2.5 * u, by - 2 * u], fill=iron)
        d.ellipse([cx - 15 * u, by - 31 * u, cx + 15 * u, by - 23 * u], fill=(44, 38, 32, 255))
        ty = by - 92 * u; dy = by - 28 * u
        d.polygon([(cx - 6.5 * u, dy), (cx + 6.5 * u, dy), (cx + 10 * u, ty), (cx - 10 * u, ty)], fill=(226, 214, 186, 255))
        d.ellipse([cx - 10 * u, ty - 3 * u, cx + 10 * u, ty + 3 * u], fill=(246, 236, 206, 255))
        d.line([(cx, ty), (cx, ty - 8 * u)], fill=(26, 18, 12, 255), width=max(2, int(2.6 * u)))
        a = arr(im.resize((w, h), Image.LANCZOS)); rgb, al = a[..., :3].copy(), a[..., 3:]
        xs = np.linspace(-1, 1, w, dtype=np.float32)[None, :, None]
        ys = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        rgb *= (1 - 0.45 * np.abs(xs)) * (0.25 + 0.75 * np.clip(1 - (ys - 0.15) / 0.6, 0.12, 1))
        return rgb, al

    def __call__(s, t, lt, dur):
        To = MK["out"]
        gk = [1 + 0.05 * sn(t * 6.1, k) + 0.03 * sn(t * 13.3, k + 7) for k in range(s.NG)]
        # この回に消える一本
        It, swt, hst, off = 1 + 0.07 * sn(t * 7.3, 50) + 0.05 * sn(t * 15.1, 55), 0.10 * sn(t * 2.1, 59), 1 + 0.07 * sn(t * 4.3, 52), -1.0
        if t > To - 0.22:
            p = (t - (To - 0.22)) / 0.36
            if p >= 1: It, swt, hst, off = 0.0, 0.0, 0.0, t - To
            else: It *= (1 - p) ** 1.5; swt += 2.6 * math.sin(p * math.pi * 0.5) * (1 if s.tx < 640 else -1); hst *= 1 - 0.7 * p
        lum = s.Lt * It
        for k in range(s.NG): lum = lum + s.G[k] * gk[k]
        lum = 1 - np.exp(-(lum * s.expo + 0.004))
        f = s.albedo * lum[..., None] * np.float32([1.0, 0.60, 0.29])
        for i, (rr, c, x, y, k, st) in enumerate(s.cells):
            rgb, al = s.spr[rr]; h, w = al.shape[:2]
            x0, y0 = int(x - w / 2), int(y - h + 5 * k)
            I = 0.0 if st == 0 else (It if st == 2 else gk[(rr * 3 + c * 5) % s.NG] * (1 + 0.06 * sn(t * 9.1, i)))
            reg = f[y0:y0 + h, x0:x0 + w]
            reg[:] = reg * (1 - al) + rgb * al * (0.30 + 0.65 * I) * np.float32([1.0, 0.72, 0.42])
            wy = y - 100 * k                                  # 芯の先
            if I > 0:
                sw = swt if st == 2 else 0.10 * sn(t * 2.1, i + 9) + 0.06 * sn(t * 6.7, i + 3)
                hs = hst if st == 2 else 1 + 0.07 * sn(t * 4.3, i + 2)
                fl = s.fl(None, k * 0.62, min(I, 1.3), sw, hs); fh, fw = fl.shape[:2]
                fx0, fy0 = int(x - fw / 2), int(wy + 7 * k - fh)
                if fy0 >= 0: f[fy0:fy0 + fh, fx0:fx0 + fw] += fl
                hl = s.halo[rr]; R = hl.shape[0] // 2; cy = int(wy - 16 * k); cx = int(x)
                ya, yb, xa, xb = max(0, cy - R), min(H, cy + R + 1), max(0, cx - R), min(W, cx + R + 1)
                f[ya:yb, xa:xb] += hl[ya - cy + R:yb - cy + R, xa - cx + R:xb - cx + R] * I * 0.8
            elif st == 2 and off >= 0:
                e = math.exp(-off / 0.9)
                cv2.circle(f, (int(x), int(wy)), max(1, int(2 * k)), (0.9 * e, 0.16 * e, 0.02 * e), -1, cv2.LINE_AA)
                if off < 6:
                    sm = np.zeros((220, 120), np.float32); rise = min(205, off * 80)
                    pts = [(60 + (8 * math.sin(yy / 26 + off * 1.6) + 5 * math.sin(yy / 10 - off * 2.2)) * (yy / 90) + yy * 0.05, 218 - yy)
                           for yy in np.arange(0, rise, 5)]
                    for a, b in zip(pts[:-1], pts[1:]):
                        yy = 218 - a[1]
                        cv2.line(sm, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), float(1 - yy / 215), int(2 + yy / 45), cv2.LINE_AA)
                    sm = blur(sm, 3) * (1 - off / 6) * 0.30
                    ya = int(wy) - 218
                    if ya >= 0: f[ya:ya + 220, int(x) - 60:int(x) + 60] += sm[..., None] * np.float32([1.0, 0.75, 0.5])
        # ふだんはゆっくり漂い、消える前には、その一本へ寄っていく
        z = 1.03 + 0.012 * sn(t * 0.21, 3) + 0.42 * ss(t, To - 2.0, To - 0.25)
        a = ss(t, To - 2.0, To - 0.25)
        cx, cy = 640 + (s.tx - 640) * a, 380 + (s.ty - 70 * s.tf - 380) * a
        dx = sn(t * 0.33, 1) * 4 * (1 - a) + (640 - cx) * 0.55 * a          # 寄りながら、その一本を画面の中ほどへ
        dy = sn(t * 0.27, 2) * 3 * (1 - a) + (390 - cy) * 0.55 * a
        return zoom(f, z, cx, cy, dx, dy), 0.020, 0.9


# ───────── 題字・札 ─────────
class Texts:
    def __init__(s):
        s.warn = text_layer(["※ この動画には、大きな音と恐怖表現が含まれます。", "心臓の弱い方、苦手な方はご注意ください。", "",
                             "部屋を暗くして、ヘッドホンでどうぞ。"], 30, (200, 194, 184), spacing=1.9, path=SERIF_R, tracking=3)
        s.title = vtext_layer("百物語", 150, (226, 218, 202), 1.18, glow=10)
        s.rest = vtext_layer(META.get("rest", "残り三話"), 34, (168, 34, 26), 1.5, glow=3)
        s.jikai = text_layer(["次　回"], 26, (150, 144, 134), tracking=10, path=SERIF_R)
        s.card = {"card98": (vtext_layer("第九十八話", 72, glow=6), vtext_layer("もういいかい", 40, (190, 180, 165), 1.35, glow=3)),
                  "card99": (vtext_layer("第九十九話", 72, glow=6), vtext_layer("押し入れ", 40, (190, 180, 165), 1.35, glow=3)),
                  "card100": (vtext_layer("第百話", 84, (172, 26, 20), glow=8), None)}
        if META.get("hall"):                               # 第一話からのシリーズ: この回と次回の札
            s.card["card"] = (vtext_layer(META["no"], 72, glow=6), vtext_layer(META["title"], 40, (190, 180, 165), 1.35, glow=3) if META["title"] else None)
            s.card["next"] = (vtext_layer(META["next_no"], 72, glow=6),
                              vtext_layer(META["next_title"], 40, (190, 180, 165), 1.35, glow=3) if META["next_title"] else None)
        s.noreply = text_layer(["返事は、しないでください。"], 44, (224, 216, 204), tracking=14, glow=4)
        s.answer = text_layer(["もう、いいよ"], 60, (190, 24, 18), tracking=20, glow=6)
        s.end1 = vtext_layer("百物語", 64, (150, 144, 134), 1.2, glow=4)
        s.end2 = vtext_layer("了", 64, (160, 30, 24), 1.2, glow=4)
        s.end3 = text_layer(["今夜は、どうか、振り向かずに。"], 28, (176, 170, 160), tracking=8, path=SERIF_R)
        s.cred = text_layer(["音声  VOICEVOX：青山龍星 ／ 櫻歌ミコ ／ 玄野武宏"], 17, (110, 106, 100), tracking=2, path=SERIF_R)

    def __call__(s, name, t, lt, dur):
        f = np.zeros((H, W, 3), np.float32)
        if name == "warning":
            paste(f, s.warn, W / 2, H / 2, ss(lt, 0.3, 1.5) * (1 - ss(lt, dur - 1.2, dur - 0.1)))
        elif name == "title":
            a = ss(lt, 0.6, 3.0) * (1 - ss(lt, dur - 1.6, dur - 0.1))
            f += np.clip(1 - np.sqrt(((XX - 640) / 520) ** 2 + ((YY - 380) / 400) ** 2), 0, 1)[..., None] ** 2 * np.float32([0.10, 0.025, 0.012]) * a
            paste(f, s.title, W / 2 + 30, H / 2, a)
            paste(f, s.rest, W / 2 - 130, H / 2 + 70, a * ss(lt, 2.5, 4.0))
            f = zoom(f, 1 + 0.012 * lt)
        elif name.startswith("card"):
            big, small = s.card[name]
            a = ss(lt, 0.4, 1.4) * (1 - ss(lt, dur - 1.2, dur - 0.1))
            if small is None:
                a *= 0.75 + 0.25 * sn(lt * 23, 3)
                paste(f, big, W / 2 + sn(lt * 31, 1) * 1.5, H / 2, a)
            else:
                paste(f, big, W / 2 + 70, H / 2 - 10, a)
                paste(f, small, W / 2 - 60, H / 2 + 40, a * ss(lt, 1.6, 2.8))
            cv2.line(f, (W // 2 + 150, 160), (W // 2 + 150, 560), (0.30 * a, 0.03 * a, 0.02 * a), 1)
            f = zoom(f, 1 + 0.008 * lt)
        elif name.startswith("next"):                    # シリーズ版の次回予告
            big, small = s.card["card" + name.split(":")[1]] if ":" in name else s.card["next"]
            a = ss(lt, 0.4, 1.6) * (1 - ss(lt, dur - 1.6, dur - 0.2))
            paste(f, s.jikai, W / 2, 84, a * ss(lt, 0.4, 1.4))
            if small:
                paste(f, big, W / 2 + 70, H / 2 + 20, a * ss(lt, 1.0, 2.2))
                paste(f, small, W / 2 - 60, H / 2 + 70, a * ss(lt, 2.2, 3.4))
            else:
                paste(f, big, W / 2 + sn(lt * 31, 1) * 1.5, H / 2 + 20, a * ss(lt, 1.0, 2.2) * ((0.75 + 0.25 * sn(lt * 23, 3)) if ":" in name else 1.0))
            paste(f, s.cred, W / 2, H - 46, a * ss(lt, 2.5, 4.0))
        elif name == "noreply":
            ta = MK["answer"]
            if t < ta + 0.25:
                paste(f, s.noreply, W / 2, H / 2 - 10, ss(lt, 0.8, 2.4))
            elif t < ta + 1.9:
                k = int((t - ta) * FPS)
                if k % 5 != 4:
                    paste(f, s.answer, W / 2 + sn(t * 40, 2) * 5, H / 2 - 10 + sn(t * 37, 4) * 3, 0.95)
                    sh = int(8 * sn(t * 90, 6)); y0 = 300 + (k * 37) % 120
                    f[y0:y0 + 14] = np.roll(f[y0:y0 + 14], 30 + sh, axis=1)
        elif name == "end":
            a = ss(lt, 0.5, 2.5) * (1 - ss(lt, dur - 2.0, dur - 0.2))
            paste(f, s.end1, W / 2, H / 2 - 120, a)
            paste(f, s.end2, W / 2, H / 2 + 60, a * ss(lt, 1.6, 3.0))
            paste(f, s.end3, W / 2, H / 2 + 190, a * ss(lt, 3.2, 5.0))
            paste(f, s.cred, W / 2, H - 46, a * ss(lt, 3.5, 5.0))
        return f, 0.012, 0.0


# ───────── 廊下(第九十八話) ─────────
def child(d, cx, feet, h, col, tilt=0.0):
    """おかっぱ頭の子供の影"""
    r = 0.105 * h; sy = feet - 0.72 * h
    d.polygon([(cx - 0.05 * h, sy - 0.03 * h), (cx + 0.05 * h, sy - 0.03 * h), (cx + 0.17 * h, sy + 0.03 * h), (cx + 0.21 * h, feet - 0.36 * h),
               (cx + 0.16 * h, feet - 0.35 * h), (cx + 0.15 * h, feet - 0.04 * h), (cx - 0.15 * h, feet - 0.04 * h), (cx - 0.16 * h, feet - 0.35 * h),
               (cx - 0.21 * h, feet - 0.36 * h), (cx - 0.17 * h, sy + 0.03 * h)], fill=col)
    d.rectangle([cx - 0.10 * h, feet - 0.06 * h, cx - 0.03 * h, feet], fill=col)
    d.rectangle([cx + 0.03 * h, feet - 0.06 * h, cx + 0.10 * h, feet], fill=col)
    hx, hy = cx + tilt * h, feet - 0.85 * h
    d.ellipse([hx - r * 1.12, hy - r * 1.12, hx + r * 1.12, hy + r * 1.0], fill=col)
    d.rounded_rectangle([hx - r * 1.14, hy - r * 0.2, hx + r * 1.14, hy + r * 1.02], radius=r * 0.35, fill=col)


class Corridor:
    VP = (640.0, 330.0); FF = 0.144

    def __init__(s):
        s.img = [s._draw(v) for v in range(3)]
        s.t0 = [c["t"] for c in SC if c["name"] == "corridor:0"][0]

    def P(s, x, y, f, S=2):
        return ((s.VP[0] + (x - s.VP[0]) * f) * S, (s.VP[1] + (y - s.VP[1]) * f) * S)

    def fz(s, z):
        return 1.0 / (1 + z * (1 / s.FF - 1))

    def _draw(s, v):
        S = 2; P = s.P; ff = s.FF
        im = Image.new("RGB", (W * S, H * S), (0, 0, 0)); d = ImageDraw.Draw(im)
        d.polygon([P(0, 0, 1), P(W, 0, 1), P(W, 0, ff), P(0, 0, ff)], fill=(7, 8, 11))                 # 天井
        d.polygon([P(0, H, 1), P(W, H, 1), P(W, H, ff), P(0, H, ff)], fill=(25, 23, 24))               # 床
        for x in range(0, W + 1, 128): d.line([P(x, H, 1), P(x, H, ff)], fill=(9, 8, 9), width=3)
        d.polygon([P(W, 0, 1), P(W, H, 1), P(W, H, ff), P(W, 0, ff)], fill=(15, 16, 20))               # 右の壁
        for k in range(1, 5):
            f = s.fz(k / 4.5); d.line([P(W, 0, f), P(W, H, f)], fill=(5, 5, 7), width=max(2, int(26 * f)))
        d.polygon([P(0, 0, 1), P(0, H, 1), P(0, H, ff), P(0, 0, ff)], fill=(74, 92, 124))              # 左: 月明かりの障子
        for j in range(1, 6): d.line([P(0, 100 + j * 80, 1), P(0, 100 + j * 80, ff)], fill=(10, 11, 14), width=3)
        for k in range(0, 25):
            f = s.fz(k / 24); d.line([P(0, 100, f), P(0, 580, f)], fill=(10, 11, 14), width=max(2, int((22 if k % 4 == 0 else 5) * f)))
        d.polygon([P(0, 0, 1), P(0, 100, 1), P(0, 100, ff), P(0, 0, ff)], fill=(8, 8, 10))
        d.polygon([P(0, 580, 1), P(0, H, 1), P(0, H, ff), P(0, 580, ff)], fill=(13, 12, 13))
        x0, y0 = P(0, 0, ff); x1, y1 = P(W, H, ff)                                                     # 突き当たり
        d.rectangle([x0, y0, x1, y1], fill=(15, 18, 24))
        wx0, wy0 = P(450, 110, ff); wx1, wy1 = P(830, 500, ff)
        d.rectangle([wx0, wy0, wx1, wy1], fill=(120, 142, 176))
        d.line([((wx0 + wx1) / 2, wy0), ((wx0 + wx1) / 2, wy1)], fill=(12, 13, 16), width=4)
        d.line([(wx0, (wy0 + wy1) / 2), (wx1, (wy0 + wy1) / 2)], fill=(12, 13, 16), width=4)
        base = arr(im)
        lt = Image.new("RGB", (W * S, H * S), (0, 0, 0)); dl = ImageDraw.Draw(lt)                      # 床に落ちる光
        for k in range(0, 6):
            za, zb = k / 6 + 0.02, k / 6 + 0.13
            dl.polygon([P(0, H, s.fz(za)), P(0, H, s.fz(zb)), P(560, H, s.fz(zb + 0.07)), P(560, H, s.fz(za + 0.07))], fill=(38, 50, 74))
        dl.polygon([P(520, H, ff), P(760, H, ff), P(900, H, 0.75), P(380, H, 0.75)], fill=(34, 42, 58))
        base = base + blur(arr(lt), 14)
        if v:
            f = (ff * 1.02, 0.34)[v - 1]
            fg = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); df = ImageDraw.Draw(fg)
            cx, fy = P(640 if v == 1 else 600, H, f); h = 330 * f * S
            child(df, cx - 2.5 * S * (1 if v == 2 else 0.5), fy, h, (46, 58, 84, 255))
            child(df, cx, fy, h, (1, 1, 2, 255))
            fa = arr(fg.filter(ImageFilter.GaussianBlur(1.2 * S if v == 2 else 1.0)))
            sh = Image.new("L", (W * S, H * S), 0); ds = ImageDraw.Draw(sh)
            ds.polygon([(cx - 0.17 * h, fy), (cx + 0.17 * h, fy), (cx + 0.5 * h, fy + 1.5 * h), (cx - 0.5 * h, fy + 1.5 * h)], fill=200)
            base *= 1 - 0.8 * blur(arr(sh), 10)[..., None]
            base = base * (1 - fa[..., 3:]) + fa[..., :3] * fa[..., 3:]
        base = cv2.resize(base, (W, H), interpolation=cv2.INTER_AREA)
        dep = np.clip(np.sqrt(((XX - 640) / 640) ** 2 + ((YY - 330) / 390) ** 2), 0, 1)[..., None]
        return (base * (0.38 + 0.62 * (1 - dep) ** 0.8)).astype(np.float32)

    def __call__(s, v, t, lt, dur):
        f = zoom(s.img[v], 1.0 + 0.0045 * (t - s.t0), 640, 335, sn(t * 0.7, 1) * 2, sn(t * 0.9, 2) * 1.5)
        return f * (0.95 + 0.05 * sn(t * 3.1, 4)), 0.028, 0.9


# ───────── 障子(第九十八話) ─────────
class Shoji:
    def __init__(s):
        s.img = [s._draw(0), s._draw(1), s._eye()]

    def _paper(s, S, seed=3):
        r = np.random.default_rng(seed)
        n = cv2.resize(r.standard_normal((9, 16)).astype(np.float32), (W * S, H * S), interpolation=cv2.INTER_CUBIC)
        g = np.linspace(1.0, 0.55, H * S, dtype=np.float32)[:, None]
        return (np.float32([0.26, 0.32, 0.43]) * ((0.8 + 0.16 * n) * g)[..., None]).astype(np.float32)

    def _grid(s, S, panels, x0=0, pw=320, gapx=None):
        im = Image.new("L", (W * S, H * S), 0); d = ImageDraw.Draw(im)
        for p in range(panels):
            a = (x0 + p * pw) * S
            for k in range(1, 4): d.line([(a + k * pw * S / 4, 40 * S), (a + k * pw * S / 4, 560 * S)], fill=255, width=3 * S)
            d.rectangle([a - 8 * S, 0, a + 8 * S, H * S], fill=255)
        for y in range(40, 561, 87): d.line([(0, y * S), (W * S, y * S)], fill=255, width=3 * S)
        d.rectangle([0, 0, W * S, 40 * S], fill=255); d.rectangle([0, 560 * S, W * S, H * S], fill=255)
        return arr(im)[..., None]

    def _draw(s, v):
        S = 2; p = s._paper(S)
        r = np.random.default_rng(8)                      # 庭木の影
        br = Image.new("L", (W * S, H * S), 0); d = ImageDraw.Draw(br)
        for _ in range(26):
            x, y = r.uniform(-100, 500) * S, r.uniform(0, 300) * S; ang = r.uniform(0.2, 1.1); ln = r.uniform(120, 420) * S
            d.line([(x, y), (x + ln * math.cos(ang), y + ln * math.sin(ang))], fill=int(r.uniform(60, 150)), width=int(r.uniform(3, 14) * S))
        p *= 1 - 0.55 * blur(arr(br), 9 * S)[..., None]
        if v == 1:
            sh = Image.new("L", (W * S, H * S), 0); d = ImageDraw.Draw(sh)
            child(d, 820 * S, 770 * S, 560 * S, 255, tilt=0.035)
            p *= 1 - 0.86 * blur(arr(sh), 7 * S)[..., None]
            hd = Image.new("L", (W * S, H * S), 0); d = ImageDraw.Draw(hd)
            hx, hy = 650 * S, 372 * S
            d.ellipse([hx - 26 * S, hy - 24 * S, hx + 26 * S, hy + 34 * S], fill=255)
            for ang, ln in ((-62, 54), (-30, 70), (-4, 76), (20, 70), (50, 52)):
                a = math.radians(ang - 90)
                bx, by = hx + 18 * S * math.sin(math.radians(ang)), hy - 10 * S
                d.line([(bx, by), (bx + ln * S * math.cos(a), by + ln * S * math.sin(a))], fill=255, width=13 * S)
                d.ellipse([bx + ln * S * math.cos(a) - 6.5 * S, by + ln * S * math.sin(a) - 6.5 * S,
                           bx + ln * S * math.cos(a) + 6.5 * S, by + ln * S * math.sin(a) + 6.5 * S], fill=255)
            d.polygon([(hx - 22 * S, hy + 20 * S), (hx + 22 * S, hy + 20 * S), (hx + 80 * S, hy + 200 * S), (hx + 30 * S, hy + 210 * S)], fill=150)
            p *= 1 - 0.93 * blur(arr(hd), 2.2 * S)[..., None]
        g = s._grid(S, 5)
        p = p * (1 - g) + g * np.float32([0.012, 0.013, 0.017])
        return cv2.resize(p, (W, H), interpolation=cv2.INTER_AREA)

    def _eye(s):
        S = 2; p = s._paper(S, 4) * 0.8
        g = s._grid(S, 5, x0=-120, pw=380)
        p = p * (1 - g) + g * np.float32([0.012, 0.013, 0.017])
        im = Image.fromarray((np.clip(p, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        gx0, gx1 = 604 * S, 676 * S
        d.rectangle([gx0, 0, gx1, H * S], fill=(0, 0, 0))
        fc = Image.new("RGB", (W * S, H * S), (0, 0, 0)); df = ImageDraw.Draw(fc)
        ex, ey = 642 * S, 318 * S
        df.ellipse([ex - 150 * S, ey - 190 * S, ex + 110 * S, ey + 230 * S], fill=(118, 120, 116))      # 顔
        df.ellipse([ex - 34 * S, ey - 22 * S, ex + 34 * S, ey + 22 * S], fill=(44, 40, 42))            # 眼窩
        df.ellipse([ex - 25 * S, ey - 14 * S, ex + 25 * S, ey + 14 * S], fill=(206, 200, 190))         # 白目
        df.ellipse([ex - 13 * S, ey - 13 * S, ex + 13 * S, ey + 13 * S], fill=(22, 14, 12))            # 黒目
        df.ellipse([ex - 6 * S, ey - 6 * S, ex + 6 * S, ey + 6 * S], fill=(0, 0, 0))
        df.ellipse([ex + 3 * S, ey - 8 * S, ex + 7 * S, ey - 4 * S], fill=(230, 230, 230))
        rr = np.random.default_rng(2)
        for _ in range(9):
            a = rr.uniform(0, 6.28); r1 = 14 * S; r2 = rr.uniform(18, 25) * S
            df.line([(ex + r1 * math.cos(a), ey + r1 * 0.6 * math.sin(a)), (ex + r2 * math.cos(a), ey + r2 * 0.55 * math.sin(a))], fill=(150, 60, 55), width=1)
        for _ in range(14):                                                                            # 垂れた髪
            x = rr.uniform(596, 684) * S; y1 = rr.uniform(150, 300) * S
            df.line([(x, 0), (x + rr.uniform(-8, 8) * S, y1)], fill=(2, 2, 3), width=int(rr.uniform(2, 9) * S))
        df.rectangle([0, 0, W * S, 215 * S], fill=(2, 2, 3))
        df.ellipse([ex - 20 * S, ey + 190 * S, ex + 36 * S, ey + 210 * S], fill=(26, 18, 18))          # 笑う口の端
        fa = blur(arr(fc), 1.2 * S)
        shade = np.clip(1 - np.abs(YY[::1, ::1] - 318) / 330, 0, 1)
        shade = cv2.resize(shade, (W * S, H * S))[..., None] ** 1.6
        m = np.zeros((H * S, W * S, 1), np.float32); m[:, gx0 + 2 * S:gx1 - 2 * S] = 1
        m = blur(m[..., 0], 2 * S)[..., None]
        out = arr(im) * (1 - m) + fa * shade * 0.62 * m
        im2 = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)); d2 = ImageDraw.Draw(im2)
        for k in range(4):                                                                             # 障子の縁をつかむ指
            y = (452 + k * 21) * S
            d2.rounded_rectangle([gx1 - 4 * S, y, gx1 + (30 - abs(k - 1.5) * 4) * S, y + 16 * S], radius=8 * S, fill=(92, 94, 92))
            d2.rounded_rectangle([gx1 + (19 - abs(k - 1.5) * 4) * S, y + 3 * S, gx1 + (28 - abs(k - 1.5) * 4) * S, y + 13 * S], radius=4 * S, fill=(116, 116, 110))
        return cv2.resize(blur(arr(im2), 0.8 * S), (W, H), interpolation=cv2.INTER_AREA)

    def __call__(s, v, t, lt, dur):
        if v == 2:
            f = zoom(s.img[2], 1.55 + 0.09 * lt, 640, 335, sn(t * 9, 1) * 1.5, sn(t * 11, 2) * 1.5)
            return f * (0.25 + 0.75 * ss(lt, 0.0, 0.5)) * 0.9, 0.035, 1.0
        f = zoom(s.img[v], 1.02 + 0.006 * lt, 700, 360, sn(t * 0.8, 3) * 2, sn(t * 1.1, 5) * 1.5)
        return f * (0.92 + 0.08 * sn(t * 2.3, 6)), 0.028, 1.0


# ───────── 監視カメラ(第九十九話) ─────────
class Cctv:
    def __init__(s):
        s.img = [s._draw(v) for v in range(5)]
        s.rng = np.random.default_rng(99)
        s.lens = np.clip(1.25 - (((XX - 640) / 760) ** 2 + ((YY - 330) / 520) ** 2) * 1.2, 0.12, 1.0)[..., None]

    def _draw(s, v, fingers=4):
        S = 2; w, h = 640 * S, 360 * S
        im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
        q = lambda *p: [(x * S, y * S) for x, y in p]
        d.polygon(q((0, 0), (640, 0), (640, 168), (0, 150)), fill=96)                 # 奥の壁
        d.polygon(q((0, 150), (640, 168), (640, 360), (0, 360)), fill=70)             # 畳
        for k in range(1, 5): d.line(q((k * 150 - 60, 150 + k * 4), (k * 190 - 220, 360)), fill=44, width=3)
        d.line(q((0, 240), (640, 262)), fill=50, width=2)
        fx0, fx1, fy0, fy1 = 330, 580, 22, 163                                         # 押し入れ
        d.rectangle([fx0 * S - 8, fy0 * S - 8, fx1 * S + 8, fy1 * S + 4], fill=30)
        mid = (fx0 + fx1) // 2
        d.rectangle([fx0 * S, fy0 * S, mid * S, fy1 * S], fill=150); d.rectangle([mid * S, fy0 * S, fx1 * S, fy1 * S], fill=142)
        d.ellipse([(mid - 16) * S, 96 * S, (mid - 9) * S, 103 * S], fill=40); d.ellipse([(mid + 9) * S, 96 * S, (mid + 16) * S, 103 * S], fill=40)
        if v in (0, 1): d.line([(mid * S, fy0 * S), (mid * S, fy1 * S)], fill=18, width=3)
        if v in (2, 3): d.rectangle([(mid - 4) * S, fy0 * S, (mid + 4) * S, fy1 * S], fill=0)
        if v == 4:
            d.rectangle([(mid - 62) * S, fy0 * S, mid * S, fy1 * S], fill=0)
            d.rectangle([fx0 * S, fy0 * S, (mid - 62) * S, fy1 * S], fill=160)
            for k in range(fingers):                                                    # 中から縁をつかむ手
                y = (88 + k * 7) * S
                d.rounded_rectangle([(mid - 66) * S, y, (mid - 55) * S, y + 5 * S], radius=5, fill=236)
            d.ellipse([(mid - 34) * S, 62 * S, (mid - 31) * S, 64.5 * S], fill=120); d.ellipse([(mid - 24) * S, 62 * S, (mid - 21) * S, 64.5 * S], fill=120)
        # 布団
        d.polygon(q((60, 208), (250, 196), (300, 338), (70, 352)), fill=176)
        d.rounded_rectangle([96 * S, 204 * S, 196 * S, 232 * S], radius=18, fill=206)   # 枕
        if v == 0:
            d.polygon(q((72, 236), (262, 226), (300, 338), (70, 352)), fill=150)
            d.ellipse([112 * S, 244 * S, 250 * S, 336 * S], fill=160)
            d.ellipse([128 * S, 206 * S, 168 * S, 240 * S], fill=22)                    # 寝ている頭
        elif v == 1:
            d.polygon(q((90, 292), (276, 282), (300, 338), (70, 352)), fill=150)
            d.polygon(q((132, 300), (128, 226), (188, 222), (196, 298)), fill=58)       # 起き上がった上体
            d.ellipse([138 * S, 184 * S, 180 * S, 230 * S], fill=18)
        else:
            d.polygon(q((180, 232), (290, 226), (302, 338), (200, 346)), fill=128)      # めくれた掛け布団
        if v == 2:                                                                      # 押し入れの前に正座
            cx = mid
            d.ellipse([(cx - 34) * S, 222 * S, (cx + 34) * S, 252 * S], fill=40)
            d.polygon(q((cx - 26, 240), (cx - 22, 176), (cx + 22, 176), (cx + 26, 240)), fill=54)
            d.ellipse([(cx - 15) * S, 148 * S, (cx + 15) * S, 182 * S], fill=16)
        if v == 3:                                                                      # 深く頭を下げる
            cx = mid
            d.ellipse([(cx - 38) * S, 226 * S, (cx + 38) * S, 256 * S], fill=40)
            d.ellipse([(cx - 34) * S, 198 * S, (cx + 34) * S, 246 * S], fill=56)
            d.ellipse([(cx - 13) * S, 186 * S, (cx + 13) * S, 206 * S], fill=16)
            d.line(q((cx - 26, 214), (cx - 44, 184)), fill=56, width=16); d.line(q((cx + 26, 214), (cx + 44, 184)), fill=56, width=16)
            d.ellipse([(cx - 50) * S, 178 * S, (cx - 38) * S, 188 * S], fill=120); d.ellipse([(cx + 38) * S, 178 * S, (cx + 50) * S, 188 * S], fill=120)
        a = arr(im.resize((640, 360), Image.LANCZOS))
        return blur(a, 1.1)

    def __call__(s, v, t, lt, dur):
        k = int(t * 8)                                   # コマ落ち
        r = np.random.default_rng(k)
        base = s.img[v]
        if v == 4:
            n = min(4, int(max(0, lt - 1.2) / 0.55))
            if not hasattr(s, "f4"): s.f4 = [s._draw(4, i) for i in range(5)]
            base = s.f4[n]
        if v == 2:
            base = np.roll(base, int(round(sn(k * 0.9, 2))), axis=0)
        g = base + r.standard_normal((360, 640)).astype(np.float32) * 0.055
        if r.random() < 0.10:                            # ノイズの帯
            y = int(r.integers(0, 340)); hh = int(r.integers(3, 16))
            g[y:y + hh] = g[y:y + hh].mean() + r.standard_normal((hh, 640)).astype(np.float32) * 0.2
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
        g[::3] *= 0.80
        f = np.clip(g, 0, 1)[..., None] ** 1.25 * np.float32([0.60, 0.80, 0.66]) * s.lens * 0.72
        if v == 4 and lt > dur - 0.9:                    # 映像が途切れる
            f = (r.random((90, 160, 1)).astype(np.float32).repeat(8, 0).repeat(8, 1)) * np.float32([0.5, 0.6, 0.55]) * (0.7 if lt < dur - 0.12 else 0.0)
        im = Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        fm = font(22, MONO); col = (190, 226, 196)
        sec = int(lt) + (7 if v < 4 else 41)
        ts = "02:00:%02d" % sec if v < 4 else "02:00:%02d" % sec
        day = {0: "08/14", 1: "08/14", 2: "08/14", 3: "08/20", 4: "08/21"}[v]
        d.text((40, 30), "CAM 01", font=fm, fill=col)
        d.text((W - 300, H - 150), "20XX/%s  %s" % (day, ts), font=fm, fill=col)
        if int(lt * 1.2) % 2 == 0: d.ellipse([W - 150, 34, W - 134, 50], fill=(210, 40, 30))
        d.text((W - 124, 30), "REC" if v < 4 else "LIVE", font=fm, fill=col)
        f = arr(im)
        if lt < 0.12: f = f * 0.3 + r.random((H, 1, 1)).astype(np.float32) * 0.25
        return f, 0.0, 0.0


# ───────── 消えた画面に映るもの ─────────
class Mirror:
    def __init__(s):
        r = np.random.default_rng(4)
        bg = np.zeros((H, W, 3), np.float32) + np.float32([0.050, 0.055, 0.070])
        bg *= (0.5 + 0.5 * np.clip(1 - np.abs(XX - 560) / 900, 0, 1))[..., None]
        door = np.zeros((H, W), np.float32); cv2.rectangle(door, (150, 96), (340, 640), 1.0, -1)
        bg += blur(door, 6)[..., None] * np.float32([0.045, 0.05, 0.065])
        s.bg = bg
        v = np.zeros((H, W), np.float32)
        cv2.ellipse(v, (560, 500), (150, 180), 0, 0, 360, 1.0, -1)
        cv2.ellipse(v, (560, 900), (470, 250), 0, 0, 360, 1.0, -1)
        cv2.rectangle(v, (500, 640), (620, 720), 1.0, -1)
        s.viewer = blur(v, 7)[..., None]
        s.ghost = s._ghost()
        cl = [l for l in LINES if l["who"] == "C" and l["t"] > MK["mirror"]]
        s.stage = [(cl[0]["t"] + 0.15, 245, 600, 0.36, 0, 0.55), (cl[0]["t"] + cl[0]["dur"] * 0.55, 830, 700, 0.62, 0, 0.7),
                   (cl[1]["t"] + 0.1, 850, 1010, 1.0, 0, 0.85), (cl[2]["t"] + 0.1, 800, 1240, 1.3, -13, 1.0)]

    def _ghost(s):
        """髪の長い、白い着物の女。顔はほとんど髪に隠れ、片目だけがのぞく"""
        w, h = 520, 1000
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); cx = w // 2
        K = (3, 3, 4, 255); skin = (188, 190, 182, 255)
        d.polygon([(cx - 60, 268), (cx + 60, 268), (cx + 104, 300), (cx + 122, 560), (cx + 100, 1000), (cx - 100, 1000), (cx - 122, 560), (cx - 104, 300)],
                  fill=(140, 142, 150, 255))                                                   # 白い着物
        d.polygon([(cx - 4, 268), (cx - 40, 268), (cx + 26, 500)], fill=(92, 94, 102, 255))
        d.rectangle([cx - 20, 230, cx + 20, 280], fill=skin)
        d.ellipse([cx - 60, 78, cx + 60, 252], fill=skin)                                      # 顔
        d.ellipse([cx - 46, 136, cx - 8, 166], fill=(60, 54, 58, 255))                         # 片目
        d.ellipse([cx - 40, 141, cx - 14, 162], fill=(4, 4, 5, 255))
        d.ellipse([cx - 29, 149, cx - 24, 154], fill=(240, 240, 240, 255))
        d.ellipse([cx - 22, 206, cx + 2, 222], fill=(20, 12, 14, 255))                         # 口
        d.pieslice([cx - 84, 42, cx + 84, 214], 180, 360, fill=K)                              # 髪
        d.polygon([(cx - 84, 122), (cx - 40, 96), (cx - 50, 200), (cx - 58, 380), (cx - 66, 640), (cx - 96, 690), (cx - 126, 600), (cx - 118, 330)], fill=K)
        d.polygon([(cx + 84, 122), (cx - 14, 90), (cx - 2, 190), (cx + 6, 330), (cx + 22, 600), (cx + 60, 700), (cx + 124, 610), (cx + 116, 330)], fill=K)
        r = np.random.default_rng(3)
        for _ in range(16):
            x = cx + r.uniform(-52, 30); y2 = r.uniform(200, 520)
            d.line([(x, 100), (x + r.uniform(-8, 8), y2 * 0.6), (x + r.uniform(-16, 16), y2)], fill=K, width=int(r.uniform(2, 6)), joint="curve")
        return arr(im.filter(ImageFilter.GaussianBlur(3.0)))

    def __call__(s, t, lt, dur):
        f = s.bg.copy()
        st = [x for x in s.stage if t >= x[0]]
        if st:
            t0, gx, feet, sc, rot, br = st[-1]
            g = s.ghost; gh, gw = g.shape[:2]
            sc2 = sc * (1 + 0.012 * (t - t0))
            M = cv2.getRotationMatrix2D((gw / 2, gh * 0.2), rot, sc2)
            M[0, 2] += gx - gw / 2 + sn(t * 1.3, 3) * 2; M[1, 2] += feet - gh * sc2 - (1 - sc2) * gh * 0.2 * 0 - gh * 0.2 * (1 - sc2) + gh * 0.2 * (1 - sc2)
            gg = cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_LINEAR)
            a = gg[..., 3:]
            f = f * (1 - a) + gg[..., :3] * a * 0.36 * br * np.float32([0.85, 0.92, 1.0])
            if t - t0 < 0.09: f *= 0.2
        f *= 1 - s.viewer
        f = blur(f, 2.6)
        f += (np.clip(1 - np.abs((XX - YY * 0.6) - 300 - lt * 4) / 260, 0, 1) ** 2)[..., None] * 0.012
        return f * ss(lt, 0.0, 3.2) * (0.94 + 0.06 * sn(t * 5, 2)), 0.016, 0.6


# ───────── 顔 ─────────
class Face:
    def __init__(s):
        S = 2; cx, cy = 640 * S, 360 * S
        r = np.random.default_rng(6)
        L = lambda: Image.new("L", (W * S, H * S), 0)
        def soft(im, b): return arr(im.filter(ImageFilter.GaussianBlur(b * S)))[..., None]
        m = L(); d = ImageDraw.Draw(m)
        d.ellipse([cx - 245 * S, cy - 330 * S, cx + 245 * S, cy + 400 * S], fill=255)
        skin = soft(m, 7)
        yy, xx = np.mgrid[0:H * S, 0:W * S].astype(np.float32)
        shade = np.clip(1.12 - ((xx - cx) / (330 * S)) ** 2 - ((yy - cy + 70 * S) / (470 * S)) ** 2, 0.12, 1.0)[..., None]
        blot = cv2.resize(r.standard_normal((12, 20)).astype(np.float32), (W * S, H * S), interpolation=cv2.INTER_CUBIC)[..., None]
        img = skin * shade * (0.9 + 0.08 * blot) * np.float32([0.66, 0.70, 0.70])
        dark = L(); d = ImageDraw.Draw(dark)                         # 眼窩と口のまわりの翳り
        hard = L(); dh = ImageDraw.Draw(hard)
        for ex in (cx - 106 * S, cx + 106 * S):
            d.ellipse([ex - 92 * S, cy - 150 * S, ex + 92 * S, cy - 2 * S], fill=235)
            dh.ellipse([ex - 62 * S, cy - 120 * S, ex + 62 * S, cy - 30 * S], fill=255)
            for _ in range(5):                                        # 目から垂れる黒い筋
                x = ex + r.uniform(-48, 48) * S; y2 = cy + r.uniform(40, 300) * S
                d.line([(x, cy - 50 * S), (x + r.uniform(-8, 8) * S, y2)], fill=215, width=int(r.uniform(4, 13) * S))
        d.ellipse([cx - 108 * S, cy + 96 * S, cx + 108 * S, cy + 372 * S], fill=225)
        dh.ellipse([cx - 76 * S, cy + 122 * S, cx + 76 * S, cy + 356 * S], fill=255)
        d.ellipse([cx - 20 * S, cy + 38 * S, cx - 4 * S, cy + 56 * S], fill=160); d.ellipse([cx + 4 * S, cy + 38 * S, cx + 20 * S, cy + 56 * S], fill=160)
        img = img * (1 - 0.86 * soft(dark, 9)) * (1 - soft(hard, 3))
        rim = L(); d = ImageDraw.Draw(rim)
        d.ellipse([cx - 88 * S, cy + 110 * S, cx + 88 * S, cy + 366 * S], outline=255, width=10 * S)
        img += soft(rim, 5) * np.float32([0.22, 0.01, 0.01]) * skin
        gl = L(); d = ImageDraw.Draw(gl)                              # 瞳の光
        for ex in (cx - 100 * S, cx + 112 * S): d.ellipse([ex - 5 * S, cy - 82 * S, ex + 5 * S, cy - 72 * S], fill=255)
        img += soft(gl, 1.2) * 0.95
        hair = L(); d = ImageDraw.Draw(hair)
        def edge(x0, x1, sgn):
            pts = [(cx + sgn * 2000, 0), (cx + sgn * x0 * S, 0)]
            for k in range(1, 13):
                pts.append((cx + sgn * (x0 + (x1 - x0) * (k / 12) ** 0.7 + r.uniform(-14, 14)) * S, k * H * S / 12))
            return pts + [(cx + sgn * 2000, H * S)]
        d.polygon(edge(60, 215, -1), fill=255); d.polygon(edge(40, 200, 1), fill=255)
        for _ in range(26):
            x = cx + r.uniform(-230, 230) * S; x2 = x + r.uniform(-50, 50) * S; y2 = r.uniform(140, 720) * S
            d.line([(x, 0), ((x + x2) / 2 + r.uniform(-14, 14) * S, y2 / 2), (x2, y2)], fill=255, width=int(r.uniform(2, 10) * S), joint="curve")
        img = img * (1 - soft(hair, 1.6))
        s.img = cv2.resize(blur(img, 1.2 * S), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)

    def __call__(s, t, lt, dur):
        k = int(lt * FPS); r = np.random.default_rng(1000 + k)
        z = 0.95 + 0.9 * (lt / dur) ** 0.55
        f = zoom(s.img, z, 640, 330, r.uniform(-20, 20), r.uniform(-14, 14))
        f[..., 0] = np.roll(f[..., 0], 4, axis=1); f[..., 2] = np.roll(f[..., 2], -4, axis=1)
        for _ in range(0 if k < 4 else 1 + k // 4):
            y = r.integers(0, H - 50); hh = r.integers(6, 40)
            f[y:y + hh] = np.roll(f[y:y + hh], r.integers(-70, 70), axis=1)
        f = np.clip((f - 0.03) * 1.25, 0, 1)
        if lt > dur - 0.09: f *= 0.0
        return f, 0.05, 0.3


# ───────── 合成 ─────────
_sc = {}
def get(name):
    if name not in _sc:
        _sc[name] = {"candles": Candles, "hall": Hall, "texts": Texts, "corridor": Corridor, "shoji": Shoji, "cctv": Cctv, "mirror": Mirror, "face": Face}[name]()
    return _sc[name]

FADE = {"candles": (0.7, 0.5), "corridor:0": (1.2, 0), "shoji:0": (0.5, 0), "shoji:1": (0, 0.5)}

def frame_at(t, n=0, subs=True):
    i = max(k for k, c in enumerate(SC) if c["t"] <= t + 1e-6)
    name = SC[i]["name"]; t0 = SC[i]["t"]; t1 = SC[i + 1]["t"] if i + 1 < len(SC) else TOTAL
    lt, dur = t - t0, t1 - t0
    base, _, var = name.partition(":")
    if base == "candles": f, gr, vg = get("hall" if META.get("hall") else "candles")(t, lt, dur)
    elif base in ("corridor", "shoji", "cctv"): f, gr, vg = get(base)(int(var), t, lt, dur)
    elif base == "mirror": f, gr, vg = get("mirror")(t, lt, dur)
    elif base == "face": f, gr, vg = get("face")(t, lt, dur)
    elif base.startswith("black"): f, gr, vg = np.zeros((H, W, 3), np.float32), 0.008, 0.0
    else: f, gr, vg = get("texts")(name, t, lt, dur)
    fi, fo = FADE.get(name, (0, 0))
    if name == "candles" and i > 0 and SC[i - 1]["name"] in ("shoji:2", "cctv:4"): fi = 0.25
    if name == "candles" and i + 1 < len(SC) and SC[i + 1]["name"].startswith(("cctv", "shoji:2", "black")): fo = 0
    k = 1.0
    if fi: k *= ss(lt, 0, fi)
    if fo: k *= 1 - ss(lt, dur - fo, dur)
    f = f * k
    if vg: f = f * (1 - vg + vg * VIG)
    if gr: f = f + GRAIN[n % 8] * gr * (0.35 + np.sqrt(np.clip(f.mean(axis=2, keepdims=True), 0, 1)))
    f = np.clip(f, 0, 1)
    if subs: subtitle(f, t)
    return (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)


def render_part(args):
    k, a, b = args
    out = os.path.join(BUILD, f"part_{k}.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for n in range(a, b):
        p.stdin.write(frame_at(n / FPS, n).tobytes())
        if k == 0 and (n - a) % 240 == 0: print(f"  [{EP}] {n - a}/{b - a}", flush=True)
    p.stdin.close(); p.wait()
    return out


def thumbnail():
    """その回の見せ場のコマに題字を載せる"""
    st = {c["name"]: c["t"] for c in SC}
    if "shoji:1" in st: t, tag = st["shoji:1"] + 2.3, "返事を、してはいけない。"
    elif "cctv:4" in st and EP != "full": t, tag = st["cctv:4"] + 4.2, "午前二時、押し入れの前で。"
    else: t, tag = MK["heart_on"] + 9.0, "語ってはならない、百話目。"
    f = arr(Image.fromarray(frame_at(t, 0, subs=False)))
    f = np.clip(f * (1.9 if "cctv:4" in st and EP == "99" else 1.35), 0, 1) * (0.45 + 0.55 * VIG)
    f = f.copy()
    paste(f, vtext_layer("百物語", 170, (236, 228, 212), 1.14, glow=10), 250, 350, 1.0, shadow=0.8)
    paste(f, vtext_layer(META["no"] or META["rest"], 46, (206, 40, 30), 1.3, glow=3), 96, 400, 1.0, shadow=0.8)
    paste(f, text_layer([tag], 44, (236, 230, 218), tracking=8, glow=3), 800, 640, 1.0, shadow=0.9)
    out = OUTPUT.replace(".mp4", "_thumb.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8)).save(out, quality=92)
    print("wrote", out)


if __name__ == "__main__":
    if "--stills" in sys.argv:
        os.makedirs(os.path.join(BUILD, "stills"), exist_ok=True)
        for x in sys.argv[sys.argv.index("--stills") + 1].split(","):
            t = float(x)
            Image.fromarray(frame_at(t, int(t * FPS))).save(os.path.join(BUILD, "stills", f"{t:07.2f}.png"))
        sys.exit()
    if "--thumb" in sys.argv:
        thumbnail(); sys.exit()
    from multiprocessing import Pool
    NF = int(TOTAL * FPS); P = 4
    cuts = [NF * i // P for i in range(P + 1)]
    with Pool(P) as pool:
        parts = pool.map(render_part, [(i, cuts[i], cuts[i + 1]) for i in range(P)])
    lst = os.path.join(BUILD, "parts.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", os.path.join(BUILD, "mix.wav"),
                           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUTPUT])
    print("wrote", OUTPUT)
