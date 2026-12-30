"""縦型ショート動画(1080x1920, 30fps)をレンダリングする。

  python render.py national                 # 1本レンダリング → out/<id>.mp4
  python render.py all
  python render.py national --preview 3,20  # 指定秒の静止画だけ build/<id>/preview_*.png に出す

前提: tts.py(ナレーション), fetch_images.py final(写真), bgm.py(BGM) を実行済み。
"""
import bisect
import json
import math
import os
import re
import subprocess
import sys
import wave
from multiprocessing import Pool

import budoux
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import content
import tts

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
NOTO = "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc"
F_BLACK, F_BOLD, F_MED = NOTO % "Black", NOTO % "Bold", NOTO % "Medium"
F_NUM = os.path.join(ROOT, "fonts", "Anton-Regular.ttf")
F_EN = os.path.join(ROOT, "fonts", "Oswald-SemiBold.ttf")

NAVY, INK = (10, 16, 40), (16, 24, 56)
GOLD, GOLD2, WHITE = (255, 205, 64), (255, 150, 36), (255, 255, 255)
PINK, GRAY = (255, 86, 120), (190, 198, 220)

CARD = (40, 436, 1000, 620)          # 写真カード x, y, w, h
INFO_Y = 1078                        # 要点ラベル / 出身者カードの上端
INFO_H = 346                         # その領域の高さ
SUB_CY = 1548                        # 字幕の中心 y(下端はアプリのUIに隠れるので空けておく)
XF = 0.4                             # 写真のクロスフェード秒

PARSER = budoux.load_default_japanese_parser()
_fonts = {}


def font(path, size):
    key = (path, int(size))
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, int(size))
    return _fonts[key]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(p):
    return 1 - (1 - clamp(p)) ** 3


def ease_back(p):
    p = clamp(p)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2


def text_w(txt, f):
    return f.getlength(txt)


def fit(path, txt, max_w, size, min_size=14):
    while size > min_size and text_w(txt, font(path, size)) > max_w:
        size -= 1
    return font(path, size)


def text_img(txt, f, fill, stroke=0, stroke_fill=None, shadow=0):
    """文字だけを描いた透明画像。"""
    l, t, r, b = f.getbbox(txt, stroke_width=stroke)
    asc, desc = f.getmetrics()
    pad = stroke + shadow * 2 + 2
    img = Image.new("RGBA", (int(r - l) + pad * 2, asc + desc + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - l, pad + shadow), txt, font=f, fill=(0, 0, 0, 170),
                                stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        img = sh.filter(ImageFilter.GaussianBlur(shadow))
        d = ImageDraw.Draw(img)
    d.text((pad - l, pad), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return img


def gradient_text(txt, f, top, bottom, stroke=8, stroke_fill=NAVY):
    """上下グラデーションの数字など。"""
    base = text_img(txt, f, WHITE, stroke=stroke, stroke_fill=stroke_fill, shadow=5)
    mask = text_img(txt, f, WHITE, stroke=0, shadow=0)
    grad = Image.new("RGBA", mask.size)
    gd = ImageDraw.Draw(grad)
    for y in range(mask.size[1]):
        p = y / max(1, mask.size[1] - 1)
        gd.line([(0, y), (mask.size[0], y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * p) for i in range(3)) + (255,))
    grad.putalpha(mask.getchannel("A"))
    off = ((base.size[0] - mask.size[0]) // 2, (base.size[1] - mask.size[1]) // 2 - 2)
    base.alpha_composite(grad, off)
    return base


def rrect(size, radius, fill, outline=None, width=0):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius, fill=fill, outline=outline, width=width)
    return img


def with_shadow(layer, blur=14, dy=8, alpha=130):
    pad = blur * 2
    out = Image.new("RGBA", (layer.size[0] + pad * 2, layer.size[1] + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = layer.getchannel("A").point(lambda v: v * alpha // 255)
    sh.paste((0, 0, 0, 255), (pad, pad + dy), a)
    out = sh.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(layer, (pad, pad))
    out.info["pad"] = pad
    return out


def faded(layer, alpha):
    if alpha >= 0.999:
        return layer
    out = layer.copy()
    out.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    return out


def put(canvas, layer, x, y, alpha=1.0):
    """はみ出しを切り落としつつアルファ合成。"""
    if alpha <= 0.004:
        return
    layer = faded(layer, alpha)
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(layer.size[0], W - x), min(layer.size[1], H - y)
    if ex <= sx or ey <= sy:
        return
    if (sx, sy, ex, ey) != (0, 0) + layer.size:
        layer = layer.crop((sx, sy, ex, ey))
    canvas.alpha_composite(layer, (x + sx, y + sy))


def put_c(canvas, layer, cx, y, alpha=1.0):
    put(canvas, layer, cx - layer.size[0] / 2, y, alpha)


def wrap(txt, f, max_w, max_lines=2):
    """文節単位で折り返す。2行のときは長さが揃う位置で切る。"""
    if text_w(txt, f) <= max_w:
        return [txt]
    parts = PARSER.parse(txt)
    best = None
    for i in range(1, len(parts)):
        a, b = "".join(parts[:i]), "".join(parts[i:])
        wa, wb = text_w(a, f), text_w(b, f)
        if wa <= max_w and wb <= max_w:
            score = abs(wa - wb) + (30 if wa > wb else 0)  # 下の行が長めの方が読みやすい
            if best is None or score < best[0]:
                best = (score, [a, b])
    if best:
        return best[1]
    lines, cur = [], ""
    for p in parts:
        if cur and text_w(cur + p, f) > max_w:
            lines.append(cur)
            cur = p
        else:
            cur += p
    lines.append(cur)
    return lines[:max_lines + 1]


# ---------------------------------------------------------------- クレジット表記

def clean_author(a):
    if not a:
        return "Wikimedia Commons"
    a = re.sub(r"\[\d+\]", "", a)
    a = re.sub(r"The original uploader was (.+?) at English Wikipedia\.?", r"\1", a)
    a = re.sub(r"No machine-readable author provided\.\s*(\S+) assumed.*", r"\1", a)
    a = re.sub(r"\s*\((talk|\d{4}[–-]\d{0,4})\)", "", a)
    a = re.sub(r"\s+Description .*", "", a)
    a = re.sub(r"\s+Parent institution.*", "", a)
    a = re.sub(r"^\(?User:([^)]+)\)?$", r"\1", a)
    a = re.sub(r"^(en:)?User:", "", a)
    a = re.sub(r" at English Wikipedia$", "", a)
    a = re.sub(r" from [A-Z][^,]*, [A-Z]{2}, United States of America$| from Germany$", "", a)
    a = a.replace("Unknown authorUnknown author", "Unknown").replace("Photographer: ", "")
    a = a.replace("Official White House Photo by ", "").replace("U.S. Navy photo by Mass Communication Specialist 1st Class ", "U.S. Navy / ")
    a = a.strip(" .;")
    if a in ("self", ""):
        a = "Wikimedia Commons"
    return a[:60]


def credit_text(rec):
    return f"{clean_author(rec.get('author'))} / {rec.get('license') or 'see Commons'}"


# ---------------------------------------------------------------- 素材の準備

def load_photo_src(path):
    """カード用の元画像。高さを揃え、横長はそのまま残して左右にパンできるようにする。"""
    im = Image.open(path).convert("RGB")
    cw, ch = CARD[2], CARD[3]
    th = int(ch * 1.3)
    asp = im.size[0] / im.size[1]
    if asp < cw / ch:  # 縦に長い → 上寄りで切る
        nh = int(im.size[0] * ch / cw)
        top = int((im.size[1] - nh) * 0.35)
        im = im.crop((0, top, im.size[0], top + nh))
    elif asp > 2.3 * cw / ch:  # 極端なパノラマは中央部だけ使う
        nw = int(im.size[1] * 2.3 * cw / ch)
        left = (im.size[0] - nw) // 2
        im = im.crop((left, 0, left + nw, im.size[1]))
    return im.resize((max(int(th * im.size[0] / im.size[1]), int(th * cw / ch) + 1), th), Image.LANCZOS)


def make_bg(path, dark=0.42):
    """ぼかした写真を全画面の背景にする。"""
    im = Image.open(path).convert("RGB")
    s = max(W / im.size[0], H / im.size[1])
    small = im.resize((max(1, int(im.size[0] * s / 8)), max(1, int(im.size[1] * s / 8))), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(7))
    big = small.resize((int(im.size[0] * s) + 1, int(im.size[1] * s) + 1), Image.BICUBIC)
    l, t = (big.size[0] - W) // 2, (big.size[1] - H) // 2
    big = big.crop((l, t, l + W, t + H))
    arr = np.asarray(big, dtype=np.float32) * dark
    tint = np.array(INK, dtype=np.float32)
    arr = arr * 0.82 + tint * 0.18 * 1.6
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    shade = 1 - 0.45 * np.clip((yy - 0.62) / 0.38, 0, 1) - 0.25 * np.clip((0.16 - yy) / 0.16, 0, 1)
    return Image.fromarray(np.clip(arr * shade, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


_face = None


def face_box(im):
    global _face
    import cv2
    if _face is None:
        _face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    g = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY)
    s = 600 / max(g.shape)
    g = cv2.resize(g, None, fx=s, fy=s)
    faces = _face.detectMultiScale(g, 1.1, 5, minSize=(40, 40))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    return x / s, y / s, w / s, h / s


def portrait_crop(path, size):
    """顔が中央やや上に来るように切り抜く。寄りの写真で幅が足りないときは左右をぼかしで埋める。"""
    im = Image.open(path).convert("RGB")
    tw, th = size
    asp = tw / th
    iw, ih = im.size
    fb = face_box(im)
    if fb:
        fx, fy, fw, fh = fb
        ch = min(ih, fh / 0.46)
        cx, cy = fx + fw / 2, fy + fh * 0.55
        top = clamp(cy - ch * 0.46, 0, ih - ch)
    else:  # 顔が見つからないときは上側を広めに使う
        ch = min(ih, iw * 1.15)
        cx, top = iw / 2, (ih - ch) * 0.1
    cw = ch * asp
    if cw <= iw:
        left = clamp(cx - cw / 2, 0, iw - cw)
        return im.crop((int(left), int(top), int(left + cw), int(top + ch))).resize(size, Image.LANCZOS)
    band = im.crop((0, int(top), iw, int(top + ch)))
    bw = max(1, int(round(th * iw / ch)))
    fg = band.resize((bw, th), Image.LANCZOS)
    bg = band.resize((tw, th), Image.BILINEAR).filter(ImageFilter.GaussianBlur(18))
    bg = Image.eval(bg, lambda v: int(v * 0.8))
    x = int(clamp(tw / 2 - cx * bw / iw, tw - bw, 0)) if bw > tw else (tw - bw) // 2
    bg.paste(fg, (x, 0))
    return bg


# ---------------------------------------------------------------- レイヤー生成

def chip_layer(spec):
    """要点ラベル。'見出し|本文' なら見出し付き。"""
    max_w = 1000
    if "|" in spec:
        label, body = spec.split("|", 1)
        fl = fit(F_BLACK, label, 360, 30, 22)
        fb = fit(F_BLACK, body, max_w - text_w(label, fl) - 130, 44, 28)
        lab = text_img(label, fl, NAVY)
        bod = text_img(body, fb, INK)
        lw = lab.size[0] + 36
        w = 26 + lw + 22 + bod.size[0] + 34
        img = rrect((int(w), 104), 30, (255, 255, 255, 244))
        img.alpha_composite(rrect((int(lw), 60), 20, GOLD + (255,)), (26, 22))
        img.alpha_composite(lab, (26 + 18, 22 + (60 - lab.size[1]) // 2))
        img.alpha_composite(bod, (int(26 + lw + 22), (104 - bod.size[1]) // 2))
    else:
        fb = fit(F_BLACK, spec, max_w - 150, 48, 30)
        bod = text_img(spec, fb, INK)
        w = 96 + bod.size[0] + 40
        img = rrect((int(w), 104), 30, (255, 255, 255, 244))
        d = ImageDraw.Draw(img)
        d.ellipse([26, 28, 74, 76], fill=GOLD2)
        d.line([(38, 53), (47, 62), (63, 43)], fill=WHITE, width=7, joint="curve")
        img.alpha_composite(bod, (96, (104 - bod.size[1]) // 2))
    return with_shadow(img, 12, 6, 120)


def person_card(key, rec, w):
    name, desc, _ = content.P[key]
    ph, h = 244, INFO_H
    img = rrect((w, h), 26, (255, 255, 255, 250))
    pic = portrait_crop(os.path.join(ROOT, rec["file"]), (w, ph)).convert("RGBA")
    mask = Image.new("L", (w, ph), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w - 1, ph + 40], 26, fill=255)
    img.paste(pic, (0, 0), mask)
    ImageDraw.Draw(img).rectangle([0, ph, w, ph + 5], fill=GOLD)
    fn = fit(F_BLACK, name, w - 22, 34, 20)
    nm = text_img(name, fn, INK)
    img.alpha_composite(nm, ((w - nm.size[0]) // 2, ph + 10 + (46 - nm.size[1]) // 2))
    fd = fit(F_BOLD, desc, w - 22, 24, 16)
    ds = text_img(desc, fd, (150, 96, 0))
    img.alpha_composite(ds, ((w - ds.size[0]) // 2, ph + 58 + (34 - ds.size[1]) // 2))
    return with_shadow(img, 12, 6, 130)


def rank_layers(s):
    """順位バッジと大学名ブロック。"""
    num = gradient_text(str(s["rank"]), font(F_NUM, 200 if s["rank"] < 10 else 176), (255, 236, 150), GOLD2)
    kurai = text_img("位", font(F_BLACK, 84), GOLD, stroke=6, stroke_fill=NAVY, shadow=4)
    kx = num.size[0] - 30
    bw = kx + max(kurai.size[0], 124)
    badge = Image.new("RGBA", (bw, 250), (0, 0, 0, 0))
    badge.alpha_composite(num, (0, 250 - num.size[1] + 8))
    badge.alpha_composite(kurai, (kx, 250 - kurai.size[1] - 4))
    if s["tie"]:  # 「位」の上に同率タグ
        tag = rrect((112, 46), 23, PINK + (255,))
        tt = text_img("同率", font(F_BLACK, 28), WHITE)
        tag.alpha_composite(tt, ((112 - tt.size[0]) // 2, (46 - tt.size[1]) // 2))
        badge.alpha_composite(tag, (kx + 8, 250 - kurai.size[1] - 4 - 40))

    nx = 60 + bw + 26
    nw = W - nx - 44
    name = Image.new("RGBA", (nw, 250), (0, 0, 0, 0))
    fj = fit(F_BLACK, s["ja"], nw, 84, 40)
    tj = text_img(s["ja"], fj, WHITE, stroke=5, stroke_fill=NAVY, shadow=4)
    te = text_img(s["en"], fit(F_EN, s["en"], nw, 34, 20), (224, 230, 248), shadow=2)
    meta = f"{s['loc']}|{s['founded']}年創立"
    tm = text_img(meta, fit(F_BOLD, meta, nw - 34, 30, 18), GOLD, shadow=2)
    y = 34 + (96 - tj.size[1]) // 2
    name.alpha_composite(tj, (-9, y))
    name.alpha_composite(te, (-2, 132))
    d = ImageDraw.Draw(name)
    d.ellipse([2, 192, 22, 212], fill=GOLD)
    d.ellipse([8, 198, 16, 206], fill=NAVY)
    name.alpha_composite(tm, (26, 186 + (36 - tm.size[1]) // 2 - 4))
    return badge, name, nx


def title_layer(v):
    img = Image.new("RGBA", (W, 270), (0, 0, 0, 0))
    top = text_img(v["title_top"], font(F_BLACK, 68), WHITE, stroke=6, stroke_fill=NAVY, shadow=5)
    img.alpha_composite(top, ((W - top.size[0]) // 2, 0))
    big = gradient_text(v["title_main"], font(F_NUM, 116), (255, 236, 150), GOLD2)
    fs = fit(F_BLACK, v["title_sub"], W - 110 - big.size[0] - 90, 46, 28)
    st = text_img(v["title_sub"], fs, NAVY)
    pill = rrect((st.size[0] + 52, 80), 40, GOLD + (255,))
    pill.alpha_composite(st, (26, (80 - st.size[1]) // 2))
    total = big.size[0] + 16 + pill.size[0]
    x = (W - total) // 2
    img.alpha_composite(big, (x, 270 - big.size[1]))
    img.alpha_composite(pill, (x + big.size[0] + 16, 270 - big.size[1] + (big.size[1] - 80) // 2 + 6))
    return img


def header_layer(v):
    a = text_img("U.S. News 2027", font(F_EN, 34), WHITE)
    b = text_img(v["header"], font(F_BLACK, 32), GOLD)
    w = 30 + a.size[0] + 34 + b.size[0] + 30
    img = rrect((w, 66), 33, NAVY + (215,), outline=(255, 255, 255, 70), width=2)
    img.alpha_composite(a, (30, (66 - a.size[1]) // 2 - 1))
    ImageDraw.Draw(img).line([(30 + a.size[0] + 16, 16), (30 + a.size[0] + 16, 50)], fill=(255, 255, 255, 120), width=2)
    img.alpha_composite(b, (30 + a.size[0] + 34, (66 - b.size[1]) // 2 - 1))
    return img


def subtitle_layer(txt):
    f = font(F_BLACK, 60)
    if text_w(txt, f) > 2 * 960:
        f = font(F_BLACK, 52)
    lines = wrap(txt, f, 968)
    imgs = [text_img(ln, f, WHITE, stroke=10, stroke_fill=(8, 12, 34), shadow=6) for ln in lines]
    lh = 84
    img = Image.new("RGBA", (max(i.size[0] for i in imgs), lh * len(imgs) + 30), (0, 0, 0, 0))
    for k, im in enumerate(imgs):
        img.alpha_composite(im, ((img.size[0] - im.size[0]) // 2, k * lh))
    return img


def recap_layer(v):
    """最後に出すまとめ表。"""
    schools = sorted(v["schools"], key=lambda s: s["rank"])
    pw, ph = 1000, 1270
    img = rrect((pw, ph), 40, NAVY + (232,), outline=(255, 255, 255, 60), width=2)
    t = gradient_text("TOP10", font(F_NUM, 84), (255, 236, 150), GOLD2, stroke=5)
    lab = f"まとめ|{v['title_sub']}"
    t2 = text_img(lab, fit(F_BLACK, lab, pw - 110 - t.size[0], 40, 26), WHITE)
    img.alpha_composite(t, (44, 18))
    img.alpha_composite(t2, (44 + t.size[0] + 14, 18 + (t.size[1] - t2.size[1]) // 2 + 4))
    d = ImageDraw.Draw(img)
    d.line([(44, 136), (pw - 44, 136)], fill=GOLD + (255,), width=3)
    rows = []
    rh = (ph - 150 - 96) / len(schools)
    for i, s in enumerate(schools):
        row = Image.new("RGBA", (pw - 88, int(rh)), (0, 0, 0, 0))
        n = gradient_text(str(s["rank"]), font(F_NUM, 60), (255, 236, 150), GOLD2, stroke=4)
        row.alpha_composite(n, (62 - n.size[0] // 2, (int(rh) - n.size[1]) // 2 - 2))
        k = text_img("位", font(F_BLACK, 26), GOLD)
        row.alpha_composite(k, (62 + n.size[0] // 2 - 6, int(rh) - k.size[1] - 18))
        nm = text_img(s["ja"], fit(F_BLACK, s["ja"], 560, 46, 30), WHITE)
        row.alpha_composite(nm, (150, (int(rh) - nm.size[1]) // 2 - 15))
        en = s["short"] if s["short"] and s["short"].isascii() else s["en"]
        e = text_img(en, fit(F_EN, en, 700, 24, 16), GRAY)
        row.alpha_composite(e, (152, int(rh) - e.size[1] - 3))
        if s["tie"]:
            tg = rrect((74, 34), 17, PINK + (255,))
            tt = text_img("同率", font(F_BLACK, 20), WHITE)
            tg.alpha_composite(tt, ((74 - tt.size[0]) // 2, (34 - tt.size[1]) // 2))
            row.alpha_composite(tg, (pw - 88 - 86, (int(rh) - 34) // 2))
        if i:
            ImageDraw.Draw(row).line([(0, 0), (pw - 88, 0)], fill=(255, 255, 255, 40), width=1)
        rows.append((44, 150 + int(i * rh), row))
    c1 = text_img("出典 U.S. News Best Colleges 2027 / 音声 VOICEVOX:四国めたん", font(F_BOLD, 24), GRAY)
    c2 = text_img("写真 Wikimedia Commons(各写真に作者・ライセンスを表記)", font(F_BOLD, 24), GRAY)
    img.alpha_composite(c1, ((pw - c1.size[0]) // 2, ph - 88))
    img.alpha_composite(c2, ((pw - c2.size[0]) // 2, ph - 50))
    return img, rows


# ---------------------------------------------------------------- シーン構築

def build_scene(video):
    bdir = os.path.join(ROOT, "build", video["id"])
    narr = {(n["seg"], n["idx"]): n for n in json.load(open(os.path.join(bdir, "narration.json")))}
    photos = json.load(open(os.path.join(ROOT, "assets", "photos.json")))
    t = 0.45
    segs = []
    for key, school, lines in tts.segments(video):
        seg = dict(key=key, school=school, start=t, lines=[])
        t += 0.45 if school else 0.0
        for i, line in enumerate(lines):
            n = narr[(key, i)]
            seg["lines"].append(dict(start=t, end=t + n["dur"], line=line, narr=n))
            t += n["dur"] + 0.10
        t += 0.30
        seg["end"] = t
        segs.append(seg)
    total = t + 2.2
    segs[-1]["end"] = total

    # 写真ショット
    shots = []

    def add_shot(start, end, rec, n):
        path = os.path.join(ROOT, rec["file"])
        cred = text_img("Photo: " + credit_text(rec), font(F_MED, 19), (255, 255, 255, 235))
        lab = rrect((cred.size[0] + 14, 30), 10, (0, 0, 0, 120))
        lab.alpha_composite(cred, (7, (30 - cred.size[1]) // 2))
        shots.append(dict(start=start, end=end, src=load_photo_src(path), bg=make_bg(path), credit=lab, n=n))

    for seg in segs:
        if seg["key"] == "intro":
            recs = [photos["schools"][k][0] for k in video["intro_photos"]]
            step = (seg["end"] - seg["start"]) / len(recs)
            for i, rec in enumerate(recs):
                add_shot(seg["start"] + i * step, seg["start"] + (i + 1) * step, rec, len(shots))
        elif seg["key"] == "outro":
            top = min(video["schools"], key=lambda s: s["rank"])
            add_shot(seg["start"], seg["end"], photos["schools"][top["key"]][0], len(shots))
        else:
            recs = photos["schools"][seg["key"]]
            starts = [seg["start"]] + [ln["start"] - 0.1 for ln in seg["lines"][1:len(recs)]]
            for i, rec in enumerate(recs[:len(starts)]):
                end = starts[i + 1] if i + 1 < len(starts) else seg["end"]
                add_shot(starts[i], end, rec, len(shots))

    # セグメントごとのレイヤー
    for seg in segs:
        chips, people = [], []
        for ln in seg["lines"]:
            n = len(ln["line"]["chips"])
            for i, c in enumerate(ln["line"]["chips"]):
                chips.append(dict(t=ln["start"] + (ln["end"] - ln["start"]) * i / n * 0.9, layer=chip_layer(c)))
            new = [k for k in ln["line"]["people"] if k not in [p["key"] for p in people]]
            for i, k in enumerate(new):
                people.append(dict(key=k, t=ln["start"] + 0.14 * i))
            ln["subs"] = [dict(start=c["start"], end=c["end"], layer=subtitle_layer(c["text"]))
                          for c in ln["narr"]["chunks"]]
        if people:
            # 3枚のときは右端を空ける(アプリの「いいね」等のボタンに重ならないように)
            cw, gap, cx = (290, 19, 500) if len(people) >= 3 else (348, 24, W / 2)
            x0 = cx - (cw * len(people) + gap * (len(people) - 1)) / 2
            for i, p in enumerate(people):
                p["layer"] = person_card(p["key"], photos["people"][p["key"]], cw)
                p["x"] = x0 + i * (cw + gap)
            creds = "Photos: " + " ・ ".join(credit_text(photos["people"][p["key"]]) for p in people)
            seg["people_credit"] = text_img(creds, fit(F_MED, creds, 1010, 19, 11), (225, 230, 245, 230), shadow=2)
        seg["chips"], seg["people"] = chips, people
        if seg["school"]:
            seg["badge"], seg["name"], seg["name_x"] = rank_layers(seg["school"])
    recap, rows = recap_layer(video)

    cw, ch = CARD[2], CARD[3]
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], 38, fill=255)
    frame = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle([0, 0, cw - 1, ch - 1], 38, outline=(255, 255, 255, 235), width=6)
    card_shadow = with_shadow(rrect((cw, ch), 38, (0, 0, 0, 255)), 22, 12, 150)
    return dict(video=video, segs=segs, total=total, shots=shots, seg_starts=[s["start"] for s in segs],
                shot_starts=[s["start"] for s in shots], header=header_layer(video), title=title_layer(video),
                footer=text_img("出典: U.S. News Best Colleges 2027 ・ 音声: VOICEVOX:四国めたん", font(F_BOLD, 24),
                                (220, 226, 245, 170)),
                recap=recap, recap_rows=rows, mask=mask, frame=frame, card_shadow=card_shadow)


# ---------------------------------------------------------------- 1フレーム描画

def shot_view(shot, t):
    """ケン・バーンズ(ゆっくりズーム+パン)した写真カード。"""
    cw, ch = CARD[2], CARD[3]
    src = shot["src"]
    sw, sh = src.size
    p = clamp((t - shot["start"]) / max(0.1, shot["end"] + XF - shot["start"]))
    zin = shot["n"] % 2 == 0
    z = 1.08 + 0.12 * (p if zin else 1 - p)
    vh = sh / z
    vw = vh * cw / ch
    mx, my = sw - vw, sh - vh
    wide = mx > vw * 0.35
    d = 1 if shot["n"] % 4 < 2 else -1
    fx = 0.5 + d * (p - 0.5) * (0.9 if wide else 0.5)
    fy = 0.5 + (0.3 if shot["n"] % 3 == 0 else -0.2) * (p - 0.5)
    x0, y0 = mx * fx, my * fy
    return src.resize((cw, ch), Image.BICUBIC, box=(x0, y0, x0 + vw, y0 + vh))


def draw_frame(sc, t):
    si = max(0, bisect.bisect_right(sc["seg_starts"], t) - 1)
    seg = sc["segs"][si]
    hi = max(0, bisect.bisect_right(sc["shot_starts"], t) - 1)
    shot = sc["shots"][hi]
    xf = clamp((t - shot["start"]) / XF) if hi > 0 else 1.0
    prev = sc["shots"][hi - 1] if hi > 0 else None

    if xf < 1 and prev:
        canvas = Image.blend(prev["bg"], shot["bg"], xf)
    else:
        canvas = shot["bg"].copy()

    st = t - seg["start"]
    is_outro, is_intro = seg["key"] == "outro", seg["key"] == "intro"

    if not is_outro:
        x, y, cw, ch = CARD
        pad = sc["card_shadow"].info["pad"]
        put(canvas, sc["card_shadow"], x - pad, y - pad)
        view = shot_view(shot, t)
        if xf < 1 and prev and prev is not None and sc["segs"][max(0, bisect.bisect_right(sc["seg_starts"], prev["start"]) - 1)]["key"] != "outro":
            view = Image.blend(shot_view(prev, t), view, xf)
        canvas.paste(view, (x, y), sc["mask"])
        put(canvas, sc["frame"], x, y)
        put(canvas, shot["credit"], x + cw - shot["credit"].size[0] - 16, y + ch - 44, xf)

    # 上部: 進行バーとヘッダー
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, W, 9], fill=(255, 255, 255, 60))
    d.rectangle([0, 0, int(W * t / sc["total"]), 9], fill=GOLD + (255,))
    put(canvas, sc["header"], 44, 62)

    if is_intro:
        a = ease_out(st / 0.45)
        put(canvas, sc["title"], 0, 150 + (1 - a) * 40, a)
    elif not is_outro:
        pb = st / 0.38
        badge = seg["badge"]
        if pb < 1:
            s = 0.4 + 0.6 * ease_back(pb)
            b2 = badge.resize((max(1, int(badge.size[0] * s)), max(1, int(badge.size[1] * s))), Image.BICUBIC)
            put(canvas, b2, 60 + (badge.size[0] - b2.size[0]) / 2, 176 + (badge.size[1] - b2.size[1]) / 2, clamp(pb * 3))
        else:
            put(canvas, badge, 60, 176)
        an = ease_out((st - 0.12) / 0.4)
        put(canvas, seg["name"], seg["name_x"] + (1 - an) * 70, 176, an)

    # 要点ラベル / 出身者カード
    if not is_outro:
        li = 0
        for i, ln in enumerate(seg["lines"]):
            if t >= ln["start"]:
                li = i
        cur_people = bool(seg["lines"][li]["line"]["people"]) and t >= seg["lines"][li]["start"]
        prev_people = li > 0 and bool(seg["lines"][li - 1]["line"]["people"])
        sw_p = clamp((t - seg["lines"][li]["start"]) / 0.25)
        if cur_people == prev_people:
            a_people = 1.0 if cur_people else 0.0
        else:
            a_people = sw_p if cur_people else 1 - sw_p
        a_chips = 1 - a_people
        if a_chips > 0:
            nrow = len(seg["chips"])
            y0 = INFO_Y + (INFO_H - (nrow * 104 + (nrow - 1) * 14)) / 2
            for row, c in enumerate(seg["chips"]):
                if t >= c["t"]:
                    a = ease_out((t - c["t"]) / 0.3)
                    pad = c["layer"].info["pad"]
                    put_c(canvas, c["layer"], W / 2, y0 - pad + row * 118 + (1 - a) * 36, a * a_chips)
        if a_people > 0:
            for p in seg["people"]:
                if t >= p["t"]:
                    a = ease_out((t - p["t"]) / 0.32)
                    pad = p["layer"].info["pad"]
                    put(canvas, p["layer"], p["x"] - pad, INFO_Y - pad + (1 - a) * 40, a * a_people)
            put_c(canvas, seg["people_credit"], W / 2, INFO_Y + INFO_H + 4, a_people * clamp((t - seg["people"][0]["t"]) / 0.4))
    else:
        a = ease_out(st / 0.5)
        put(canvas, sc["recap"], 40, 150 + (1 - a) * 50, a)
        for i, (rx, ry, row) in enumerate(sc["recap_rows"]):
            ar = ease_out((st - 0.25 - i * 0.07) / 0.35)
            put(canvas, row, 40 + rx + (1 - ar) * 60, 150 + ry, ar)

    # 字幕
    for ln in seg["lines"]:
        if ln["start"] <= t < ln["end"] + 0.10:
            lt = t - ln["start"]
            sub = ln["subs"][-1]
            for s in ln["subs"]:
                if lt < s["end"]:
                    sub = s
                    break
            lay = sub["layer"]
            put_c(canvas, lay, W / 2, SUB_CY - lay.size[1] / 2 + 15)
            break

    put_c(canvas, sc["footer"], W / 2, 1846)

    # 切り替えのフラッシュ、最初と最後のフェード
    if si > 0 and st < 0.2:
        canvas.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(110 * (1 - st / 0.2)))))
    fade = min(clamp(t / 0.35), clamp((sc["total"] - t) / 0.5))
    out = canvas.convert("RGB")
    if fade < 1:
        out = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), out, fade)
    return out


# ---------------------------------------------------------------- 音声ミックス

def read_wav(path):
    with wave.open(path) as w:
        assert w.getsampwidth() == 2 and w.getframerate() == 48000, path
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            a = a.reshape(-1, 2)
        else:
            a = np.stack([a, a], axis=1)
    return a


def smooth(x, n):
    k = np.ones(n, dtype=np.float32) / n
    return np.convolve(x, k, mode="same")


def mix_audio(sc, out_path):
    sr = 48000
    n = int(sc["total"] * sr)
    voice = np.zeros((n, 2), dtype=np.float32)
    for seg in sc["segs"]:
        for ln in seg["lines"]:
            a = read_wav(os.path.join(ROOT, ln["narr"]["wav"]))
            i = int(ln["start"] * sr)
            voice[i:i + len(a)] += a[:max(0, n - i)]
    voice *= 0.85 / max(1e-6, np.abs(voice).max())
    active = np.abs(voice[:, 0]) > 0.02
    v_rms = float(np.sqrt(np.mean(voice[active] ** 2)))

    bgm = read_wav(os.path.join(ROOT, "assets", "audio", "bgm.wav"))
    lead = np.argmax(np.abs(bgm[:, 0]) > 0.003)
    bgm = bgm[lead:]
    while len(bgm) < n:
        bgm = np.concatenate([bgm, bgm])
    bgm = bgm[:n]
    b_rms = float(np.sqrt(np.mean(bgm ** 2)))
    env = clamp_arr(smooth(np.abs(voice[:, 0]), int(sr * 0.35)) / 0.02)
    env = smooth(env, int(sr * 0.25))
    lo, hi = v_rms * 0.12 / b_rms, v_rms * 0.30 / b_rms   # ナレーション中は控えめ、間は少し上げる
    gain = hi - (hi - lo) * env
    mix = voice + bgm * gain[:, None]

    sfx = read_wav(os.path.join(ROOT, "assets", "audio", "sfx_rank.wav"))
    first = read_wav(os.path.join(ROOT, "assets", "audio", "sfx_first.wav"))
    for seg in sc["segs"]:
        if not seg["school"]:
            continue
        s = first if seg["school"]["rank"] == 1 else sfx
        s = s[np.argmax(np.abs(s[:, 0]) > 0.003):][:int(sr * 2.6)].copy()
        s *= np.linspace(1, 0, len(s), dtype=np.float32)[:, None] ** 1.5
        s *= (0.30 if seg["school"]["rank"] == 1 else 0.22) / max(1e-6, np.abs(s).max())
        i = int((seg["start"] + 0.02) * sr)
        mix[i:i + len(s)] += s[:max(0, n - i)]

    tail = int(sr * 1.4)
    mix[-tail:] *= np.linspace(1, 0, tail, dtype=np.float32)[:, None]
    mix[:int(sr * 0.2)] *= np.linspace(0, 1, int(sr * 0.2), dtype=np.float32)[:, None]
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())


def clamp_arr(a):
    return np.clip(a, 0, 1)


# ---------------------------------------------------------------- 実行

SCENE = None


def _frame_bytes(i):
    return draw_frame(SCENE, i / FPS).tobytes()


def render(video, preview=None):
    global SCENE
    bdir = os.path.join(ROOT, "build", video["id"])
    SCENE = build_scene(video)
    print(video["id"], "duration %.1fs" % SCENE["total"], "shots", len(SCENE["shots"]), flush=True)
    if preview:
        for t in preview:
            p = os.path.join(bdir, f"preview_{t:07.2f}.png")
            draw_frame(SCENE, t).save(p)
            print("  preview", p)
        return
    mix_audio(SCENE, os.path.join(bdir, "mix.wav"))
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    out = os.path.join(ROOT, "out", f"us-college-ranking-2027-{video['id']}.mp4")
    n = int(SCENE["total"] * FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", os.path.join(bdir, "mix.wav"),
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset", "slow", "-crf", "26",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
           "-shortest", out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for i, buf in enumerate(pool.imap(_frame_bytes, range(n), chunksize=8)):
            ff.stdin.write(buf)
            if i % 600 == 0:
                print(f"  frame {i}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    print("wrote", out, "%.1f MB" % (os.path.getsize(out) / 1e6), flush=True)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    pv = None
    if "--preview" in sys.argv:
        pv = [float(x) for x in sys.argv[sys.argv.index("--preview") + 1].split(",")]
    for v in content.VIDEOS:
        if which in ("all", v["id"]):
            render(v, pv)
