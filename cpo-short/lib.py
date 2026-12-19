"""斜視図描画の共通ヘルパー（cairo）"""
import math
import cairo

W, H = 1080, 1920
FONT = "Noto Sans CJK JP"
ZUNDA = (0.49, 0.76, 0.26)
CYAN = (0.25, 0.95, 1.0)
ORANGE = (1.0, 0.55, 0.15)


# ---------- 汎用 ----------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def back(x):  # オーバーシュート付き
    x = clamp(x)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def lerp(a, b, k):
    return a + (b - a) * k


def shade(c, k):
    return tuple(clamp(v * k) for v in c)


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Iso:
    def __init__(self, cx, cy, s, wx=0, wy=0):
        self.cx, self.cy, self.s, self.wx, self.wy = cx, cy, s, wx, wy

    def p(self, x, y, z=0):
        x -= self.wx; y -= self.wy
        return (self.cx + (x - y) * 0.8660 * self.s, self.cy + (x + y) * 0.5 * self.s - z * self.s)


def poly(ctx, pts, fill=None, stroke=None, lw=2, alpha=1):
    ctx.move_to(*pts[0])
    for q in pts[1:]:
        ctx.line_to(*q)
    ctx.close_path()
    if fill:
        ctx.set_source_rgba(*fill, alpha)
        ctx.fill_preserve() if stroke else ctx.fill()
    if stroke:
        ctx.set_source_rgba(*stroke, alpha)
        ctx.set_line_width(lw)
        ctx.stroke()


def box(ctx, iso, x, y, z, w, d, h, col, alpha=1, edge=True, top=None):
    P = iso.p
    ec = shade(col, 1.45) if edge else None
    poly(ctx, [P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)],
         shade(col, 0.78), ec, 1.5, alpha)
    poly(ctx, [P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)],
         shade(col, 0.58), ec, 1.5, alpha)
    poly(ctx, [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)],
         top or shade(col, 1.12), ec, 1.5, alpha)


def path(ctx, pts):
    ctx.move_to(*pts[0])
    for q in pts[1:]:
        ctx.line_to(*q)


def glow_line(ctx, pts, col, width=4, alpha=1, glow=True):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if glow:
        for wmul, a in ((5, .08), (3, .15)):
            path(ctx, pts); ctx.set_source_rgba(*col, a * alpha); ctx.set_line_width(width * wmul); ctx.stroke()
    path(ctx, pts); ctx.set_source_rgba(*col, alpha); ctx.set_line_width(width); ctx.stroke()


def dot(ctx, x, y, r, col, alpha=1, glow=True):
    if glow:
        g = cairo.RadialGradient(x, y, 0, x, y, r * 4)
        g.add_color_stop_rgba(0, *col, .55 * alpha)
        g.add_color_stop_rgba(1, *col, 0)
        ctx.set_source(g); ctx.arc(x, y, r * 4, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgba(*shade(col, 1.3), alpha); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()


def along(pts, d):
    """折れ線上の距離 d の点"""
    for a, b in zip(pts, pts[1:]):
        seg = math.dist(a, b)
        if d <= seg:
            k = d / seg if seg else 0
            return (lerp(a[0], b[0], k), lerp(a[1], b[1], k))
        d -= seg
    return pts[-1]


def plen(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def pulses(ctx, pts, t, speed, spacing, col, r=6, atten=False, alpha=1, pattern=None):
    Lp = plen(pts)
    if Lp <= 0:
        return
    n = int(Lp / spacing) + 2
    for k in range(n):
        if pattern and not pattern[k % len(pattern)]:
            continue
        d = (t * speed + k * spacing) % (n * spacing)
        if d > Lp:
            continue
        a = alpha * (1 - 0.85 * d / Lp if atten else 1)
        rr = r * (1 - 0.5 * d / Lp if atten else 1)
        x, y = along(pts, d)
        dot(ctx, x, y, rr, col, a)


def text(ctx, s, x, y, size, col=(1, 1, 1), align="center", bold=True, alpha=1, outline=None, ow=8):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        ext = ctx.text_extents(ln)
        xx = x - ext.x_advance / 2 if align == "center" else (x - ext.x_advance if align == "right" else x)
        yy = y + i * size * 1.32
        ctx.move_to(xx, yy)
        ctx.text_path(ln)
        if outline:
            ctx.set_source_rgba(*outline, alpha); ctx.set_line_width(ow)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve()
        ctx.set_source_rgba(*col, alpha); ctx.fill()


def text_w(ctx, s, size, bold=True):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    return max(ctx.text_extents(l).x_advance for l in s.split("\n"))


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def label(ctx, s, x, y, anchor=None, col=CYAN, size=38, alpha=1, bg=(0.04, 0.08, 0.18)):
    """引き出し線付きラベル（x,y は文字の中心）"""
    if alpha <= 0:
        return
    if anchor:
        ctx.set_source_rgba(*col, .9 * alpha); ctx.set_line_width(3)
        ctx.move_to(*anchor); ctx.line_to(x, y); ctx.stroke()
        dot(ctx, *anchor, 6, col, alpha)
    w = text_w(ctx, s, size) + 36
    nl = s.count("\n") + 1
    h = size * 1.32 * nl + 18
    rrect(ctx, x - w / 2, y - h / 2, w, h, 14)
    ctx.set_source_rgba(*bg, .88 * alpha); ctx.fill_preserve()
    ctx.set_source_rgba(*col, alpha); ctx.set_line_width(3); ctx.stroke()
    text(ctx, s, x, y - h / 2 + 9 + size * 0.95, size, (1, 1, 1), alpha=alpha)


def heat(ctx, x, y, t, alpha=1, n=3, spread=40, hgt=120):
    for k in range(n):
        ph = (t * 0.8 + k / n) % 1
        a = alpha * math.sin(ph * math.pi) * .8
        xx = x + (k - (n - 1) / 2) * spread
        ctx.move_to(xx, y - ph * hgt)
        for j in range(1, 13):
            yy = y - ph * hgt - j * 6
            ctx.line_to(xx + 9 * math.sin(j * 0.9 + t * 6), yy)
        ctx.set_source_rgba(1, 0.35, 0.2, a); ctx.set_line_width(6); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()


def iso_circle(iso, cx, cy, z, r, n=40):
    return [iso.p(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n), z) for i in range(n + 1)]


