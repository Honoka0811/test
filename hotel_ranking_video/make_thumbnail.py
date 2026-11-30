"""サムネイル生成: out/thumbnail_9x16.png (1080x1920) と out/thumbnail_16x9.png (1280x720)

背景写真: photos/thumb_urashima_cliff.jpg
  ホテル浦島 (和歌山県那智勝浦町) / 663highland / CC BY 2.5 / Wikimedia Commons
フォント: Noto Sans CJK JP Black (apt: fonts-noto-cjk-extra)
実行: python3 make_thumbnail.py
"""
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "photos", "thumb_urashima_cliff.jpg")
OUT = os.path.join(HERE, "out")
BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
CREDIT = "Photo: 663highland / CC BY 2.5 (Wikimedia Commons)"

YELLOW = (255, 232, 0)
RED = (232, 28, 60)
INK = (20, 20, 28)


def F(size, path=BLACK):
    return ImageFont.truetype(path, size, index=0)  # index 0 = JP


def text_layer(text, size, fill, stroke=0, stroke_fill=INK, pad=40, shadow=True, font_path=BLACK):
    """縁取り+影つきの文字を透明レイヤーに描いて返す。"""
    f = F(size, font_path)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    w, h = r - l + pad * 2, b - t + pad * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - l + 8, pad - t + 12), text, font=f, fill=(0, 0, 0, 170),
                                stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        layer = Image.alpha_composite(layer, sh.filter(ImageFilter.GaussianBlur(8)))
    ImageDraw.Draw(layer).text((pad - l, pad - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return layer


def band_layer(text, size, fill, bg, padx=46, pady=20, radius=26, outline=INK):
    """角丸の帯に文字を載せたレイヤー。"""
    f = F(size)
    l, t, r, b = f.getbbox(text)
    w, h = r - l + padx * 2, b - t + pady * 2
    m = 30
    layer = Image.new("RGBA", (w + m * 2, h + m * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([m + 8, m + 12, m + w + 8, m + h + 12], radius, fill=(0, 0, 0, 160))
    layer = Image.alpha_composite(layer, sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([m, m, m + w, m + h], radius, fill=bg, outline=outline, width=8)
    d.text((m + padx - l, m + pady - t), text, font=f, fill=fill)
    return layer


def paste_center(img, layer, cx, cy, angle=0):
    if angle:
        layer = layer.rotate(angle, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))


def bubble(img, text, size, cx, cy, tip, bg=(255, 255, 255), fill=RED):
    """吹き出し。tip=(x, y) に向かってしっぽを出す。"""
    f = F(size)
    l, t, r, b = f.getbbox(text)
    w, h = r - l + 80, b - t + 48
    d = ImageDraw.Draw(img)
    x0, y0 = cx - w / 2, cy - h / 2
    bx = min(max(tip[0], x0 + 70), x0 + w - 70)
    by = y0 + h - 4 if tip[1] > cy else y0 + 4
    d.polygon([(bx - 34, by), (bx + 34, by), tip], fill=bg, outline=INK, width=7)
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], h / 2, fill=bg, outline=INK, width=7)
    d.polygon([(bx - 27, by - (4 if tip[1] > cy else -4)), (bx + 27, by - (4 if tip[1] > cy else -4)),
               (tip[0] + (bx - tip[0]) * 0.25, tip[1] + (by - tip[1]) * 0.25)], fill=bg)
    d.text((x0 + 40 - l, y0 + 24 - t), text, font=f, fill=fill)


def shade(img, box, a0, a1, vertical=True):
    """box の範囲に黒のグラデーションをかける (a0 -> a1 は不透明度 0-255)。"""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    g = Image.linear_gradient("L")  # 256x256, 上0 -> 下255
    if not vertical:
        g = g.rotate(90)
    g = g.resize((w, h)).point(lambda v: int(a0 + (a1 - a0) * v / 255))
    black = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    black.putalpha(g)
    img.alpha_composite(black, (x0, y0))


def background(size, crop):
    im = Image.open(SRC).convert("RGB")
    W0, H0 = im.size
    x0, y0, x1, y1 = crop
    im = im.crop((int(x0 * W0), int(y0 * H0), int(x1 * W0), int(y1 * H0))).resize(size, Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(1.25)
    im = ImageEnhance.Contrast(im).enhance(1.08)
    return im.convert("RGBA")


def credit(img, x, y, anchor="ls", size=24):
    d = ImageDraw.Draw(img)
    d.text((x, y), CREDIT, font=F(size, BOLD), fill=(255, 255, 255, 235), anchor=anchor,
           stroke_width=3, stroke_fill=(0, 0, 0, 200))


def make_9x16():
    W, H = 1080, 1920
    im0 = Image.open(SRC)
    cw = im0.height * 9 / 16 / im0.width          # 9:16 で切り出す幅(比率)
    img = background((W, H), (0.215, 0.0, 0.215 + cw, 1.0))
    shade(img, (0, 560, W, 1000), 0, 150)
    shade(img, (0, 1000, W, H), 150, 190)
    bubble(img, "崖の上までホテル！？", 64, 600, 120, (600, 250))
    paste_center(img, text_layer("広すぎて", 190, "white", 16), W / 2 - 30, 760, 4)
    paste_center(img, text_layer("迷子!?", 330, YELLOW, 22), W / 2 + 5, 1035, 4)
    paste_center(img, band_layer("巨大温泉ホテル", 118, "white", RED), W / 2, 1335, 4)
    paste_center(img, band_layer("迷子度ランキング TOP5", 72, INK, YELLOW, padx=36, pady=16), W / 2, 1500, 4)
    credit(img, 30, H - 30)
    img.convert("RGB").save(os.path.join(OUT, "thumbnail_9x16.png"))


def make_16x9():
    W, H = 1280, 720
    im0 = Image.open(SRC)
    ch = im0.width * 9 / 16 / im0.height          # 16:9 で切り出す高さ(比率)
    img = background((W, H), (0.0, 0.02, 1.0, 0.02 + ch))
    shade(img, (520, 0, W, H), 0, 175, vertical=False)
    bubble(img, "崖の上までホテル！？", 40, 300, 60, (470, 128))
    paste_center(img, text_layer("広すぎて", 120, "white", 11), 915, 150, 4)
    paste_center(img, text_layer("迷子!?", 220, YELLOW, 16), 915, 335, 4)
    paste_center(img, band_layer("巨大温泉ホテル", 84, "white", RED, padx=32, pady=14), 925, 530, 4)
    paste_center(img, band_layer("迷子度ランキング TOP5", 46, INK, YELLOW, padx=24, pady=10, radius=18), 925, 640, 4)
    credit(img, 20, H - 18, size=18)
    img.convert("RGB").save(os.path.join(OUT, "thumbnail_16x9.png"))


if __name__ == "__main__":
    make_9x16()
    make_16x9()
    print("ok")
