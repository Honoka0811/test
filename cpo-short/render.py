"""斜視図（アイソメトリック）アニメーションを cairo で描画し、ffmpeg へ流して動画にする。
usage: python3 render.py BUILD_DIR [--preview t1,t2,...]
"""
import json, math, os, subprocess, sys
import cairo

W, H, FPS = 1080, 1920, 30
BUILD = sys.argv[1]
LEAD, GAP, TAIL = 0.5, 0.35, 1.8
FONT = "Noto Sans CJK JP"
ZUNDA = (0.49, 0.76, 0.26)
CYAN = (0.25, 0.95, 1.0)
ORANGE = (1.0, 0.55, 0.15)

# ---------- タイムライン ----------
meta = json.load(open(os.path.join(BUILD, "lines.json")))
t = LEAD
for m in meta:
    m["start"] = t
    t += m["dur"] + GAP
TOTAL = t - GAP + TAIL
scenes = []
for i, m in enumerate(meta):
    if not scenes or scenes[-1]["name"] != m["scene"]:
        scenes.append({"name": m["scene"], "start": 0 if not scenes else m["start"] - GAP / 2, "lines": []})
    scenes[-1]["lines"].append(m["start"] - scenes[-1]["start"])
for a, b in zip(scenes, scenes[1:]):
    a["end"] = b["start"]
scenes[-1]["end"] = TOTAL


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


# ---------- 背景・共通UI ----------
def background(ctx, T):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *hexc("#0a1330"))
    g.add_color_stop_rgb(1, *hexc("#16305a"))
    ctx.set_source(g); ctx.paint()
    iso = Iso(W / 2, 900 + (T * 12) % 60, 60)
    ctx.set_line_width(1)
    ctx.set_source_rgba(0.4, 0.7, 1, 0.07)
    for k in range(-30, 31):
        a, b = iso.p(k, -30), iso.p(k, 30); ctx.move_to(*a); ctx.line_to(*b)
        a, b = iso.p(-30, k), iso.p(30, k); ctx.move_to(*a); ctx.line_to(*b)
    ctx.stroke()


def header(ctx, s, lt, step=None):
    k = back(lt / 0.5)
    if k <= 0:
        return
    w = text_w(ctx, s, 64) + 90
    x = W / 2 - w / 2
    y = 150 - (1 - k) * 60
    rrect(ctx, x, y, w, 110, 55)
    ctx.set_source_rgba(*ZUNDA, ease(lt / 0.3)); ctx.fill()
    text(ctx, s, W / 2, y + 78, 64, (1, 1, 1), alpha=ease(lt / 0.3), outline=shade(ZUNDA, 0.55), ow=10)
    if step:
        text(ctx, step, W / 2, y - 22, 34, (0.75, 0.9, 1), alpha=ease(lt / 0.3))


def subtitle(ctx, T):
    for i, m in enumerate(meta):
        st, en = m["start"], m["start"] + m["dur"] + GAP * 0.9
        if st - 0.1 <= T < en:
            k = back((T - st + 0.1) / 0.25)
            s = m["sub"]
            size = 54
            while text_w(ctx, s, size) > 930:
                size -= 2
            nl = s.count("\n") + 1
            bh = nl * size * 1.32 + 70
            by = 1440
            ctx.save()
            ctx.translate(W / 2, by + bh / 2)
            ctx.scale(lerp(0.9, 1, k), lerp(0.9, 1, k))
            ctx.translate(-W / 2, -(by + bh / 2))
            rrect(ctx, 50, by, W - 100, bh, 36)
            ctx.set_source_rgba(1, 1, 1, 0.96); ctx.fill_preserve()
            ctx.set_source_rgb(*ZUNDA); ctx.set_line_width(8); ctx.stroke()
            # 名札
            rrect(ctx, 80, by - 42, 250, 70, 35)
            ctx.set_source_rgb(*ZUNDA); ctx.fill()
            text(ctx, "ずんだもん", 205, by + 7, 38, (1, 1, 1))
            text(ctx, s, W / 2, by + 50 + size * 0.95, size, hexc("#1d2a3a"))
            ctx.restore()
            break
    text(ctx, "VOICEVOX:ずんだもん", W - 40, H - 50, 30, (1, 1, 1), align="right", alpha=0.75, bold=False)


# ---------- シーン ----------
def package_chip(ctx, iso, T, glow=1.0):
    """タイトル用：ASIC＋光エンジン4基のCPOパッケージ"""
    sub = hexc("#2d6a4f")
    box(ctx, iso, 0, 0, 0, 10, 10, 0.5, sub)
    eng = hexc("#8fa3c0")
    die = hexc("#3a4256")
    # 奥側のファイバ（-x, -y 方向）
    back_fibers = [[iso.p(0.6, 5, 0.8), iso.p(-4, 5, 0.8)], [iso.p(5, 0.6, 0.8), iso.p(5, -4, 0.8)]]
    front_fibers = [[iso.p(9.4, 5, 0.8), iso.p(14, 5, 0.8)], [iso.p(5, 9.4, 0.8), iso.p(5, 14, 0.8)]]
    for f in back_fibers:
        glow_line(ctx, f, CYAN, 5, .8 * glow); pulses(ctx, f[::-1], T, 260, 90, CYAN, 7, alpha=glow)
    box(ctx, iso, 0.6, 3.8, 0.5, 1.6, 2.4, 0.5, eng)
    box(ctx, iso, 3.8, 0.6, 0.5, 2.4, 1.6, 0.5, eng)
    box(ctx, iso, 3.5, 3.5, 0.5, 3, 3, 0.7, die, top=hexc("#4c5672"))
    # ダイ上の配線パターン
    for k in range(5):
        a = iso.p(3.8, 3.8 + k * 0.6, 1.2); b = iso.p(6.2, 3.8 + k * 0.6, 1.2)
        glow_line(ctx, [a, b], CYAN, 2, .35 + .25 * math.sin(T * 4 + k), glow=False)
    box(ctx, iso, 7.8, 3.8, 0.5, 1.6, 2.4, 0.5, eng)
    box(ctx, iso, 3.8, 7.8, 0.5, 2.4, 1.6, 0.5, eng)
    for f in front_fibers:
        glow_line(ctx, f, CYAN, 5, .8 * glow); pulses(ctx, f, T, 260, 90, CYAN, 7, alpha=glow)


def sc_title(ctx, lt, ls, T):
    header(ctx, "光電融合デバイス", lt)
    k = back(lt / 0.8)
    iso = Iso(W / 2, 860 + (1 - k) * 300 + 12 * math.sin(T * 2), 46 * lerp(0.6, 1, k), 5, 5)
    package_chip(ctx, iso, T)
    a = ease((lt - 0.6) / 0.5)
    text(ctx, "CPO", W / 2, 470, 150, CYAN, alpha=a, outline=hexc("#0a1330"), ow=14)
    text(ctx, "Co-Packaged Optics", W / 2, 540, 46, (0.85, 0.95, 1), alpha=a)
    label(ctx, "光エンジン", 830, 1260, iso.p(8.6, 6.2, 1.0), alpha=ease((lt - 1.5) / .4), size=36)
    label(ctx, "演算チップ", 260, 1260, iso.p(5, 6.5, 1.2), col=ZUNDA, alpha=ease((lt - 1.8) / .4), size=36)


BOARD = hexc("#1e5e42")
MOD_Y = [0.8, 3.2, 5.6, 8.0]


def board_scene(ctx, iso, T, cpo_k=0.0, lt=0.0, ls=None, problem=True):
    box(ctx, iso, 0, 0, -0.4, 18, 11, 0.4, BOARD)
    # 基板の端（前面パネル）
    box(ctx, iso, 17.6, 0, 0, 0.4, 11, 1.6, hexc("#5b6577"), alpha=.9)
    # パッケージ
    pk = (lerp(2.5, 4.0, cpo_k), lerp(3.5, 2.5, cpo_k))
    pw = lerp(4, 7, cpo_k)
    box(ctx, iso, pk[0], pk[1], 0, pw, lerp(4, 6, cpo_k), 0.3, hexc("#3f7d5c"))
    # モジュール位置（プラガブル→CPO）
    eng_pos = [(4.4, 2.9), (4.4, 6.6), (9.4, 2.9), (9.4, 6.6)]
    mods = []
    for i, my in enumerate(MOD_Y):
        kk = ease((cpo_k - i * 0.12) / 0.64) if cpo_k > 0 else 0
        x = lerp(14.8, eng_pos[i][0], kk); y = lerp(my, eng_pos[i][1], kk)
        w = lerp(2.8, 1.2, kk); d = lerp(1.6, 1.4, kk); h = lerp(1.1, 0.45, kk)
        z = lerp(0, 0.3, kk) + math.sin(kk * math.pi) * 2.5
        mods.append((x, y, z, w, d, h, kk))
    # 電気配線
    die_c = (pk[0] + pw / 2, pk[1] + lerp(2, 3, cpo_k))
    for i, (x, y, z, w, d, h, kk) in enumerate(mods):
        if kk > 0.95:
            continue
        a = 1 - kk
        src = (die_c[0] + 1.0, die_c[1] - 0.6 + i * 0.4)
        pts = [iso.p(src[0], src[1], 0.02), iso.p(10.5, src[1], 0.02), iso.p(12.5, y + d / 2, 0.02),
               iso.p(x, y + d / 2, 0.02)]
        hl = ease((lt - ls[1]) / .5) if (problem and ls and len(ls) > 1) else 0
        glow_line(ctx, pts, hexc("#d9a441"), 4 + 3 * hl, a * (.7 + .3 * hl), glow=hl > 0)
        pulses(ctx, pts, T, 120, 70, ORANGE, 7, atten=True, alpha=a)
    # 前面パネルから出るファイバ（プラガブル時）
    for (x, y, z, w, d, h, kk) in mods:
        if kk < 0.05:
            f = [iso.p(18, y + d / 2, 0.6), iso.p(21, y + d / 2, 0.6)]
            glow_line(ctx, f, CYAN, 4, .8); pulses(ctx, f, T, 200, 60, CYAN, 5)
    # ダイ
    box(ctx, iso, die_c[0] - 1, die_c[1] - 1, 0.3, 2, 2, 0.6, hexc("#3a4256"), top=hexc("#4c5672"))
    # CPO: ファイバ（光）とミリ配線
    if cpo_k > 0.7:
        a = ease((cpo_k - 0.7) / 0.3)
        for (x, y, z, w, d, h, kk) in mods:
            f = [iso.p(x + w, y + d / 2, z + 0.25), iso.p(15.5, y + d / 2, 0.3), iso.p(21, y + d / 2 + (y - 5) * 0.3, 0.6)]
            glow_line(ctx, f, CYAN, 4, a)
            pulses(ctx, f, T, 380, 70, CYAN, 6, alpha=a)
    mods_sorted = sorted(mods, key=lambda m: m[0] + m[1])
    for (x, y, z, w, d, h, kk) in mods_sorted:
        box(ctx, iso, x, y, z, w, d, h, hexc("#a9b6c9") if kk < .5 else hexc("#8fa3c0"))
        if kk < 0.5:
            box(ctx, iso, x + w - 0.3, y + 0.2, z + h, 0.3, d - 0.4, 0.05, CYAN)
    return die_c, mods


def sc_problem(ctx, lt, ls, T):
    header(ctx, "なぜ光電融合が必要？", lt, "STEP 1")
    k = ease(lt / 0.8)
    iso = Iso(W / 2, 860 + (1 - k) * 200, 40, 9, 5.5)
    ctx.save()
    die_c, mods = board_scene(ctx, iso, T, 0, lt, ls)
    ctx.restore()
    # 1行目: 通信量が爆増
    a1 = ease((lt - 0.8) / .4) * (1 - ease((lt - ls[1]) / .3))
    if a1 > 0:
        label(ctx, "AI時代 → 通信量 爆増！", W / 2, 470, size=46, col=ORANGE, alpha=a1)
        for j in range(3):
            y = 600 - ((T * 120 + j * 50) % 150)
            ctx.set_source_rgba(*ORANGE, a1 * .8)
            ctx.move_to(300 + j * 240, y); ctx.line_to(330 + j * 240, y + 40); ctx.line_to(270 + j * 240, y + 40)
            ctx.close_path(); ctx.fill()
    # 2行目: 長い電気配線
    a2 = ease((lt - ls[1] - .3) / .4)
    if a2 > 0:
        a, b = iso.p(die_c[0] + 1, -1.2, 0), iso.p(14.8, -1.2, 0)
        ctx.set_source_rgba(1, .8, .3, a2); ctx.set_line_width(4)
        ctx.move_to(*a); ctx.line_to(*b); ctx.stroke()
        for q in (a, b):
            dot(ctx, *q, 7, ORANGE, a2)
        label(ctx, "電気配線 数十cm", (a[0] + b[0]) / 2 - 30, (a[1] + b[1]) / 2 - 70, col=ORANGE, alpha=a2, size=42)
        label(ctx, "光モジュール\n（プラガブル）", 880, 1270, iso.p(16.2, 9.6, 1.1), alpha=a2, size=34)
    # 3行目: 損失→電力・熱
    a3 = ease((lt - ls[2]) / .4)
    if a3 > 0:
        dx, dy = iso.p(die_c[0], die_c[1], 1)
        heat(ctx, dx, dy, T, a3)
        for (x, y, z, w, d, h, kk) in mods:
            px, py = iso.p(x + w / 2, y + d / 2, h)
            heat(ctx, px, py, T + x + y, a3 * .8, n=2, spread=30, hgt=90)
        label(ctx, "信号が弱る → 補正回路で\n電力・発熱 UP！", W / 2, 480, col=(1, .4, .3), alpha=a3, size=40)


def sc_cpo(ctx, lt, ls, T):
    header(ctx, "CPO ＝ 光をチップのすぐ隣へ", lt, "STEP 2")
    k = ease((lt - 0.3) / 2.2)
    iso = Iso(W / 2, 860, lerp(40, 48, k), lerp(9, 8, k), lerp(5.5, 5, k))
    die_c, mods = board_scene(ctx, iso, T, k, lt, ls, problem=False)
    a = ease((lt - 2.4) / .5)
    if a > 0:
        label(ctx, "光エンジン", 250, 1265, iso.p(4.4 + 0.6, 6.6 + 1.4, 0.75), alpha=a * (1 - ease((lt - ls[1]) / .3)), size=38)
        label(ctx, "同じパッケージ", 280, 480, iso.p(4.6, 2.6, 0.3), col=ZUNDA, alpha=a, size=40)
    a2 = ease((lt - ls[1]) / .4)
    if a2 > 0:
        label(ctx, "電気：数十cm → 数mm", W / 2, 1265, col=ORANGE, alpha=a2, size=42)
        label(ctx, "すぐ光で送り出す！", 790, 480, iso.p(15.5, 4.0, 0.3), alpha=a2, size=38)


def sc_engine(ctx, lt, ls, T):
    header(ctx, "光エンジンの中身", lt, "STEP 3")
    iso = Iso(W / 2 + 40, 940, 72, 4, 3)
    k0 = ease(lt / .6)
    box(ctx, iso, 0, 0, 0, 8, 6, 0.4, hexc("#2d6a4f"), alpha=k0)
    # PIC
    kp = back((lt - 0.4) / .7)
    zp = lerp(-2, 1.4, kp) if kp > 0 else None
    k3 = ease((lt - ls[2]) / .6)
    # レーザー（外部光源）と入力ファイバ（奥側なので先に描く）
    if k3 > 0:
        lz = lerp(4, 0, back((lt - ls[2]) / .7))
        box(ctx, iso, -4.5, 1.2, lz, 2.2, 1.6, 1.4, hexc("#c0504d"), alpha=k3)
        text_pos = iso.p(-3.4, 2.0, lz + 1.6)
    if zp is not None:
        box(ctx, iso, 0.8, 0.8, zp, 6.4, 4.4, 0.45, hexc("#5a5f9e"), top=hexc("#6e74b8"))
        zt = zp + 0.45
        # 導波路とマイクロリング
        wg = [[(0.8, 2.0), (3.0, 2.0), (3.6, 1.4), (7.2, 1.4)], [(0.8, 2.0), (3.0, 2.0), (3.6, 2.8), (7.2, 2.8)],
              [(0.8, 4.2), (7.2, 4.2)]]
        for wpts in wg:
            pts = [iso.p(x, y, zt) for x, y in wpts]
            glow_line(ctx, pts, CYAN, 3, .9)
        for cx in (4.6, 5.8):
            for cy in (1.4, 2.8):
                ring = iso_circle(iso, cx, cy - 0.45, zt, 0.35)
                glow_line(ctx, ring, (1, .5, 1), 3, .9)
        # Ge 受光器
        box(ctx, iso, 6.4, 3.9, zt, 0.6, 0.6, 0.15, hexc("#d4b04c"))
        if k3 > 0:
            fin = [iso.p(-2.3, 2.0, lz + 0.7), iso.p(-0.6, 2.0, zt), iso.p(0.8, 2.0, zt)]
            glow_line(ctx, fin, CYAN, 5, k3)
            pulses(ctx, fin, T, 300, 40, CYAN, 6, alpha=k3)
            out = [iso.p(7.2, 1.4, zt), iso.p(10.5, 1.4, zt - 0.3)]
            glow_line(ctx, out, CYAN, 5, k3)
            pulses(ctx, out, T, 300, 34, CYAN, 7, alpha=k3, pattern=[1, 0, 1, 1, 0, 1, 0, 0])
            out2 = [iso.p(7.2, 2.8, zt), iso.p(10.5, 2.8, zt - 0.3)]
            glow_line(ctx, out2, CYAN, 5, k3)
            pulses(ctx, out2, T + .3, 300, 34, CYAN, 7, alpha=k3, pattern=[1, 1, 0, 1, 0, 0, 1, 0])
    # EIC
    ke = ease((lt - ls[1]) / 1.0)
    if ke > 0 and zp is not None:
        ze = lerp(6.5, zt + 0.35, ke)
        for bx in range(4):
            for by in range(3):
                q = iso.p(2.2 + bx * 1.1, 1.0 + by * 1.0 + 0.5, zt + 0.15)
                dot(ctx, *q, 6, (1, .8, .3), ke, glow=False)
        box(ctx, iso, 1.8, 1.0, ze, 4.4, 3.0, 0.55, hexc("#30323d"), alpha=ease((lt - ls[1]) / .3), top=hexc("#3d4050"))
        for j in range(4):
            a = iso.p(2.1, 1.3 + j * 0.7, ze + 0.55); b = iso.p(5.9, 1.3 + j * 0.7, ze + 0.55)
            glow_line(ctx, [a, b], ORANGE, 2, .6 + .3 * math.sin(T * 5 + j), glow=False)
    # ラベル
    if zp is not None:
        la = ease((lt - 0.9) / .4)
        label(ctx, "PIC：シリコン光回路\n（導波路・変調器・受光器）", 370, 1290, iso.p(3.0, 5.2, zp + 0.3), alpha=la, size=34)
        label(ctx, "マイクロリング変調器", 790, 1160, iso.p(5.8, 2.35, zp + 0.45), col=(1, .5, 1), alpha=la * (1 - ke), size=32)
    if ke > 0:
        label(ctx, "EIC：電子回路\n（ドライバ・TIA）", 800, 520, iso.p(4.5, 1.5, lerp(6.5, 2.6, ke) + 0.55), col=ORANGE,
              alpha=ease((lt - ls[1] - .5) / .4), size=36)
        label(ctx, "3D積層でつなぐ", 300, 560, col=ZUNDA, alpha=ease((lt - ls[1] - 1.5) / .4) * (1 - k3), size=38)
    if k3 > 0:
        label(ctx, "外部レーザー光源", 250, 560, text_pos, col=(1, .45, .4), alpha=ease((lt - ls[2] - .4) / .4), size=36)
        label(ctx, "光ファイバへ", 880, 1160, iso.p(9.5, 2.1, 1.3), alpha=ease((lt - ls[2] - .9) / .4), size=34)


def sc_benefit(ctx, lt, ls, T):
    header(ctx, "うれしいこと", lt, "STEP 4")
    iso = Iso(W / 2, 1060, 62, 4, 1.5)
    box(ctx, iso, -1.5, -1, -0.3, 11, 5, 0.3, hexc("#22385e"))
    h1 = 7 * back((lt - .3) / .9)
    h2 = 2.4 * back((lt - 1.2) / .9)
    if h1 > 0:
        box(ctx, iso, 0, 0.5, 0, 2.2, 2.2, h1, hexc("#e0605a"))
    if h2 > 0:
        box(ctx, iso, 5.5, 0.5, 0, 2.2, 2.2, h2, ZUNDA)
    a = ease((lt - .6) / .4)
    text(ctx, "通信の消費電力（1bitあたり・イメージ）", W / 2, 420, 38, (.85, .93, 1), alpha=a)
    tp = iso.p(1.1, 1.6, 0); text(ctx, "プラガブル", tp[0] - 20, tp[1] + 110, 40, alpha=a, outline=hexc("#0a1330"))
    tp2 = iso.p(6.6, 1.6, 0); text(ctx, "CPO", tp2[0] + 10, tp2[1] + 110, 48, ZUNDA, alpha=ease((lt - 1.3) / .4), outline=hexc("#0a1330"))
    a2 = ease((lt - 2.0) / .4)
    if a2 > 0:
        q = iso.p(6.6, 1.6, 2.6 + 1.2)
        label(ctx, "数分の一！", q[0] + 40, q[1] - 60, col=ZUNDA, alpha=a2, size=56)
    a3 = ease((lt - ls[0] - 3.8) / .4)
    if a3 > 0:
        label(ctx, "帯域の密度 UP ↑", W / 2, 1350, col=CYAN, alpha=a3, size=46)


def sc_roadmap(ctx, lt, ls, T):
    header(ctx, "これからの進化", lt, "STEP 5")
    # 右上がりの階段：ステップごとに (+1.6, -3.6) ずらす
    iso = Iso(W / 2, 1020, 50, 2.4 + 1.4, -5.4 + 1.2)
    steps = [("プラガブル\n〜現在", (.75, .8, .9), "#5b6577"), ("CPO\n2025年〜", CYAN, "#3aa0c8"),
             ("OIO\nチップ間も光\n2028年頃〜", (.65, .6, 1), "#7a6be0"),
             ("チップ内も光\n2030年代〜", (.95, .55, 1), "#c35ad6")]
    times = [0.2, 0.9, 2.3, 4.6]
    geo = []
    for i in range(4):
        k = back((lt - times[i]) / .6)
        geo.append((i * 1.6, -i * 3.6, (1 + i * 1.3) * k, k))
    for i in reversed(range(4)):
        x, y, hgt, k = geo[i]
        if k > 0:
            box(ctx, iso, x, y, 0, 2.8, 2.4, hgt, hexc(steps[i][2]))
    tops = [iso.p(x + 1.4, y + 1.2, hgt) for x, y, hgt, k in geo if k > 0]
    if lt > 5 and len(tops) == 4:
        glow_line(ctx, tops, CYAN, 3, .6)
        pulses(ctx, tops, T, 250, 120, CYAN, 7)
    for i, (name, lc, col) in enumerate(steps):
        x, y, hgt, k = geo[i]
        if k <= 0:
            continue
        q = iso.p(x + 1.4, y + 1.2, hgt)
        a = ease((lt - times[i] - .2) / .4)
        label(ctx, name, q[0], q[1] - 130, q, col=lc, alpha=a, size=30)
        if i == 1:
            b = iso.p(x + 1.4, y + 2.4, 0)
            bob = 8 * math.sin(T * 5)
            text(ctx, "▲ いまココ！", b[0] + 40, b[1] + 70 + bob, 38, ZUNDA, alpha=ease((lt - 1.1) / .4),
                 outline=hexc("#0a1330"))


def sc_challenge(ctx, lt, ls, T):
    header(ctx, "まだある課題", lt, "STEP 6")
    items = [("壊れたときの交換", "パッケージごと交換に", 0.4), ("熱の管理", "光は温度に敏感", 1.8),
             ("ファイバーの接続", "精密・大量につなぐ", 3.0)]
    for i, (title, sub, t0) in enumerate(items):
        k = back((lt - t0) / .5)
        if k <= 0:
            continue
        y = 420 + i * 320
        x = lerp(-900, 60, k)
        rrect(ctx, x, y, 960, 270, 30)
        ctx.set_source_rgba(.07, .14, .3, .92); ctx.fill_preserve()
        ctx.set_source_rgba(*ZUNDA, 1); ctx.set_line_width(4); ctx.stroke()
        iso = Iso(x + 170, y + 150, 36, 2, 2)
        box(ctx, iso, 0, 0, 0, 4, 4, 0.3, hexc("#2d6a4f"))
        box(ctx, iso, 1.2, 1.2, 0.3, 1.6, 1.6, 0.4, hexc("#3a4256"))
        if i == 0:
            lift = 1.2 + 0.6 * math.sin(T * 3)
            box(ctx, iso, 3.0, 1.4, 0.3 + lift, 0.8, 1.2, 0.35, hexc("#8fa3c0"))
            text(ctx, "?", x + 270, y + 90, 60, ORANGE)
        elif i == 1:
            q = iso.p(2, 2, 0.8); heat(ctx, q[0], q[1], T, 1, n=3, spread=28, hgt=80)
        else:
            for j in range(5):
                f = [iso.p(4, 0.5 + j * 0.75, 0.4), iso.p(6.5, 0.5 + j * 0.75 + 1.5, 0.4)]
                glow_line(ctx, f, CYAN, 3, .9)
        text(ctx, title, x + 360, y + 120, 54, (1, 1, 1), align="left")
        text(ctx, sub, x + 360, y + 195, 38, (.75, .88, 1), align="left", bold=False)


def sc_end(ctx, lt, ls, T):
    k = back(lt / .8)
    iso = Iso(W / 2, 880 + 12 * math.sin(T * 2), 46 * lerp(.6, 1, k), 5, 5)
    package_chip(ctx, iso, T)
    a = ease((lt - .3) / .5)
    text(ctx, "光 × 電子", W / 2, 400, 120, CYAN, alpha=a, outline=hexc("#0a1330"), ow=14)
    text(ctx, "の融合はこれからなのだ！", W / 2, 500, 54, (1, 1, 1), alpha=a)
    fo = ease((lt - (scenes[-1]["end"] - scenes[-1]["start"] - 0.8)) / .8)
    if fo > 0:
        ctx.set_source_rgba(0, 0, 0, fo); ctx.paint()


SCENE_FN = {"title": sc_title, "problem": sc_problem, "cpo": sc_cpo, "engine": sc_engine,
            "benefit": sc_benefit, "roadmap": sc_roadmap, "challenge": sc_challenge, "end": sc_end}


def frame(surf, T):
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_GOOD)
    background(ctx, T)
    for sc in scenes:
        if sc["start"] <= T < sc["end"] or (sc is scenes[-1] and T >= sc["start"]):
            lt = T - sc["start"]
            SCENE_FN[sc["name"]](ctx, lt, sc["lines"], T)
            # シーン切り替えのフェード
            f = max(1 - ease(lt / .3), ease((T - sc["end"] + .25) / .25) if sc is not scenes[-1] else 0)
            if f > 0:
                ctx.set_source_rgba(*hexc("#0a1330"), f); ctx.paint()
            break
    subtitle(ctx, T)


def main():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    if "--preview" in sys.argv:
        for ts in sys.argv[sys.argv.index("--preview") + 1].split(","):
            frame(surf, float(ts))
            surf.write_to_png(os.path.join(BUILD, f"prev_{float(ts):06.2f}.png"))
        return
    out = os.path.join(BUILD, "video_noaudio.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                          "-crf", "20", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    n = int(TOTAL * FPS)
    for i in range(n):
        frame(surf, i / FPS)
        surf.flush()
        p.stdin.write(surf.get_data())
        if i % 300 == 0:
            print(f"frame {i}/{n}", flush=True)
    p.stdin.close(); p.wait()
    json.dump({"total": TOTAL, "starts": [m["start"] for m in meta]}, open(os.path.join(BUILD, "timeline.json"), "w"))
    print("done", out, TOTAL)


if __name__ == "__main__":
    main()
