"""CPO 解説ショート：斜視図アニメーションを cairo で描画し ffmpeg で動画化する。
usage: python3 render.py BUILD_DIR [--preview t1,t2,...]
"""
import json, math, os, random, subprocess, sys
import cairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *  # noqa: F401,F403  (描画ヘルパー)

FPS = 30
BUILD = sys.argv[1]
LEAD, GAP, TAIL = 0.4, 0.25, 1.6
NAVY = hexc("#0a1330")
RED = (1.0, 0.35, 0.35)
PINK = (1.0, 0.45, 0.6)        # CW 光（無変調）
GOLD = (0.95, 0.78, 0.3)
LAMBDA = [(1, .35, .35), (1, .75, .2), (.4, 1, .4), (.4, .6, 1)]  # λ1..λ4 の表示色

# ---------- タイムライン ----------
meta = json.load(open(os.path.join(BUILD, "lines.json")))
t = LEAD
for m in meta:
    m["start"] = t
    t += m["dur"] + GAP
TOTAL = t - GAP + TAIL
scenes = []
for m in meta:
    if not scenes or scenes[-1]["name"] != m["scene"]:
        scenes.append({"name": m["scene"], "start": 0 if not scenes else m["start"] - GAP / 2, "lines": []})
    scenes[-1]["lines"].append(m["start"] - scenes[-1]["start"])
for a, b in zip(scenes, scenes[1:]):
    a["end"] = b["start"]
scenes[-1]["end"] = TOTAL


def ap(lt, t0, d=.4):
    return ease((lt - t0) / d)


def win(lt, t0, t1, d=.35):
    """t0〜t1 の間だけ表示（前後フェード）"""
    return ease((lt - t0) / d) * (1 - ease((lt - t1) / d))


# ---------- 背景・共通UI ----------
def background(ctx, T):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *NAVY)
    g.add_color_stop_rgb(1, *hexc("#16305a"))
    ctx.set_source(g); ctx.paint()
    iso = Iso(W / 2, 900 + (T * 12) % 60, 60)
    ctx.set_line_width(1)
    ctx.set_source_rgba(0.4, 0.7, 1, 0.06)
    for k in range(-30, 31):
        a, b = iso.p(k, -30), iso.p(k, 30); ctx.move_to(*a); ctx.line_to(*b)
        a, b = iso.p(-30, k), iso.p(30, k); ctx.move_to(*a); ctx.line_to(*b)
    ctx.stroke()


def header(ctx, s, lt, step=None):
    k = back(lt / 0.5)
    if k <= 0:
        return
    size = 60
    while text_w(ctx, s, size) > 900:
        size -= 2
    w = text_w(ctx, s, size) + 80
    x = W / 2 - w / 2
    y = 140 - (1 - k) * 60
    a = ease(lt / 0.3)
    rrect(ctx, x, y, w, 100, 50)
    ctx.set_source_rgba(*ZUNDA, a); ctx.fill()
    text(ctx, s, W / 2, y + 50 + size * 0.36, size, (1, 1, 1), alpha=a, outline=shade(ZUNDA, 0.55), ow=10)
    if step:
        text(ctx, step, W / 2, y - 18, 32, (0.75, 0.9, 1), alpha=a)


def subtitle(ctx, T):
    for m in meta:
        st, en = m["start"], m["start"] + m["dur"] + GAP * 0.9
        if st - 0.1 <= T < en:
            k = back((T - st + 0.1) / 0.25)
            s = m["sub"]
            size = 52
            while text_w(ctx, s, size) > 920:
                size -= 2
            nl = s.count("\n") + 1
            bh = nl * size * 1.32 + 64
            by = 1470
            ctx.save()
            ctx.translate(W / 2, by + bh / 2); ctx.scale(lerp(0.9, 1, k), lerp(0.9, 1, k)); ctx.translate(-W / 2, -(by + bh / 2))
            rrect(ctx, 44, by, W - 88, bh, 34)
            ctx.set_source_rgba(1, 1, 1, 0.96); ctx.fill_preserve()
            ctx.set_source_rgb(*ZUNDA); ctx.set_line_width(8); ctx.stroke()
            rrect(ctx, 74, by - 40, 240, 66, 33)
            ctx.set_source_rgb(*ZUNDA); ctx.fill()
            text(ctx, "ずんだもん", 194, by + 6, 36, (1, 1, 1))
            text(ctx, s, W / 2, by + 46 + size * 0.95, size, hexc("#1d2a3a"))
            ctx.restore()
            break
    text(ctx, "VOICEVOX:ずんだもん", W - 36, H - 40, 28, (1, 1, 1), align="right", alpha=0.75, bold=False)
    text(ctx, "※数値は公表値・一般的な目安", 36, H - 40, 26, (1, 1, 1), align="left", alpha=0.5, bold=False)


# ---------- 部品 ----------
def eye(ctx, x, y, w, h, q, T, title, col):
    """PAM4 アイダイアグラム。q=1 で開いたアイ、q 小で減衰・ISI で閉じる"""
    rrect(ctx, x, y, w, h, 18)
    ctx.set_source_rgba(0.02, 0.05, 0.12, .92); ctx.fill_preserve()
    ctx.set_source_rgba(*col, .9); ctx.set_line_width(3); ctx.stroke()
    text(ctx, title, x + w / 2, y + 44, 30, col)
    px, py, pw, ph = x + 20, y + 70, w - 40, h - 95
    rnd = random.Random(int(T * 8))
    amp = lerp(0.42, 1.0, q)
    ctx.set_line_width(2.2)
    for n in range(60):
        a, b = rnd.randrange(4), rnd.randrange(4)
        isi = (1 - q) * (rnd.random() - .5) * .9
        la = (a / 3 - .5) * amp + isi + (1 - q) * (rnd.random() - .5) * .25
        lb = (b / 3 - .5) * amp + isi + (1 - q) * (rnd.random() - .5) * .25
        ctx.move_to(px, py + ph / 2 - la * ph * .9)
        for i in range(1, 41):
            s = i / 40
            k = (1 - math.cos(math.pi * clamp((s - .25) / .5))) / 2
            v = la + (lb - la) * k
            ctx.line_to(px + s * pw, py + ph / 2 - v * ph * .9)
        ctx.set_source_rgba(*col, .12)
        ctx.stroke()


def pcb_board(ctx, iso):
    box(ctx, iso, 0, 0, -0.4, 18, 11, 0.4, hexc("#1e5e42"))


def front_panel(ctx, iso, alpha=1):
    box(ctx, iso, 17.6, 0, 0, 0.4, 11, 1.8, hexc("#5b6577"), alpha=.95 * alpha)


MOD_Y = [0.8, 3.2, 5.6, 8.0]


def switch_view(ctx, iso, T, k, lt, focus=None, els_pull=0.0):
    """k=0: プラガブル構成, k=1: CPO 構成（モーフィング）"""
    pcb_board(ctx, iso)
    front_panel(ctx, iso)
    pk = (lerp(2.5, 3.8, k), lerp(3.5, 2.3, k)); pw, pd = lerp(4, 7.4, k), lerp(4, 6.4, k)
    box(ctx, iso, pk[0], pk[1], 0, pw, pd, 0.3, hexc("#3f7d5c"))
    die_c = (pk[0] + pw / 2, pk[1] + pd / 2)
    eng = [(die_c[0] - 3.3, die_c[1] - 2.7), (die_c[0] - 3.3, die_c[1] + 1.5),
           (die_c[0] + 2.1, die_c[1] - 2.7), (die_c[0] + 2.1, die_c[1] + 1.5)]
    mods = []
    for i, my in enumerate(MOD_Y):
        kk = ease((k - i * 0.12) / 0.64) if k > 0 else 0
        x = lerp(14.8, eng[i][0], kk); y = lerp(my, eng[i][1], kk)
        w = lerp(2.8, 1.2, kk); d = lerp(1.6, 1.2, kk); h = lerp(1.1, 0.45, kk)
        z = lerp(0, 0.3, kk) + math.sin(kk * math.pi) * 2.5
        mods.append((x, y, z, w, d, h, kk))
    # PCB 上の長い電気配線（プラガブル時）
    for i, (x, y, z, w, d, h, kk) in enumerate(mods):
        a = 1 - kk
        if a <= 0.02:
            continue
        src = (die_c[0] + 1.0, die_c[1] - 0.6 + i * 0.4)
        pts = [iso.p(src[0], src[1], 0.02), iso.p(10.5, src[1], 0.02), iso.p(12.5, y + d / 2, 0.02), iso.p(x, y + d / 2, 0.02)]
        hl = focus == "trace"
        glow_line(ctx, pts, hexc("#d9a441"), 6 if hl else 4, a * (1 if hl else .7), glow=hl)
        pulses(ctx, pts, T, 120, 70, ORANGE, 7, atten=True, alpha=a)
    # 前面ファイバ（プラガブル時）
    for (x, y, z, w, d, h, kk) in mods:
        if kk < 0.05:
            f = [iso.p(18, y + d / 2, 0.6), iso.p(21, y + d / 2, 0.6)]
            glow_line(ctx, f, CYAN, 4, .8); pulses(ctx, f, T, 200, 60, CYAN, 5)
    if k > 0.75:
        a = ease((k - 0.75) / 0.25)
        # ELS（前面の外部光源）と PM ファイバ（CW 光：変調なし＝連続発光）
        els_y = [1.0, 9.2]
        for j, ey in enumerate(els_y):
            box(ctx, iso, 15.6 + (els_pull * 3.5 if j == 1 else 0), ey - 0.6, 0, 2.0, 1.2, 1.0,
                hexc("#e0605a" if (j == 1 and els_pull) else "#b8474a"), alpha=a)
        for i, (x, y, z, w, d, h, kk) in enumerate(mods):
            ey = els_y[0] if y < die_c[1] else els_y[1]
            pm = [iso.p(15.6, ey, 0.5), iso.p(12.5, ey + (0.6 if ey < 5 else -0.6), 0.35), iso.p(x + w, y + d * .3, z + .3)]
            glow_line(ctx, pm, PINK, 3, a * (0.6 + 0.4 * (focus == "els")), glow=focus == "els")
            data = [iso.p(x + w, y + d * .7, z + .3), iso.p(13.5, y + d * .7, 0.35), iso.p(17.6, 3.6 + i * 1.3, 0.8),
                    iso.p(21, 3.6 + i * 1.3, 0.8)]
            glow_line(ctx, data, CYAN, 3.5, a)
            pulses(ctx, data, T, 380, 60, CYAN, 6, alpha=a, pattern=[1, 0, 1, 1, 0, 1, 1, 0])
        # 前面の光コネクタ（MPO 等）
        for i in range(4):
            box(ctx, iso, 17.6, 3.2 + i * 1.3, 0.5, 0.5, 0.8, 0.6, hexc("#d6dde8"), alpha=a)
        # ASIC〜OE の短距離電気リンク
        for (x, y, z, w, d, h, kk) in mods:
            cx, cy = x + w / 2, y + d / 2
            pts = [iso.p(die_c[0] + (0.9 if cx > die_c[0] else -0.9), die_c[1] + (0.6 if cy > die_c[1] else -0.6), 0.31),
                   iso.p(cx, cy, 0.31)]
            glow_line(ctx, pts, ORANGE, 4 if focus == "link" else 3, a, glow=focus == "link")
            pulses(ctx, pts, T, 120, 30, ORANGE, 4, alpha=a)
    box(ctx, iso, die_c[0] - 1, die_c[1] - 1, 0.3, 2, 2, 0.6, hexc("#3a4256"), top=hexc("#4c5672"))
    for (x, y, z, w, d, h, kk) in sorted(mods, key=lambda m: m[0] + m[1]):
        box(ctx, iso, x, y, z, w, d, h, hexc("#a9b6c9") if kk < .5 else hexc("#8fa3c0"))
        if kk < 0.5:
            box(ctx, iso, x + w - 0.3, y + 0.2, z + h, 0.3, d - 0.4, 0.05, CYAN)
    return die_c, mods


def module_cutaway(ctx, iso, T, a):
    """プラガブル光トランシーバ（OSFP 等）の内部構成"""
    box(ctx, iso, 0, 0, 0, 13, 4.4, 0.25, hexc("#7d8796"), alpha=a)       # 筐体底面
    box(ctx, iso, 0, 0, 0.25, 13, 0.2, 1.4, hexc("#8e98a8"), alpha=a)     # 奥の側壁
    box(ctx, iso, 0.3, 0.4, 0.25, 12.4, 3.7, 0.12, hexc("#22704c"), alpha=a)  # 基板
    for i in range(7):  # 金端子（エッジコネクタ）
        box(ctx, iso, 0.3, 0.6 + i * 0.5, 0.37, 1.2, 0.3, 0.03, GOLD, alpha=a)
    z = 0.37
    # 電気：端子 → DSP → ドライバ
    e1 = [iso.p(1.5, 2.2, z), iso.p(2.4, 2.2, z)]
    e2 = [iso.p(4.8, 1.3, z), iso.p(5.8, 1.3, z)]
    glow_line(ctx, e1, ORANGE, 3, a); pulses(ctx, e1, T, 80, 25, ORANGE, 4, alpha=a)
    glow_line(ctx, e2, ORANGE, 3, a); pulses(ctx, e2, T, 80, 25, ORANGE, 4, alpha=a)
    box(ctx, iso, 2.4, 1.1, z, 2.4, 2.2, 0.35, hexc("#2d3142"), alpha=a, top=hexc("#3d4258"))  # DSP
    box(ctx, iso, 5.8, 0.8, z, 1.2, 1.0, 0.25, hexc("#444a5e"), alpha=a)  # Driver
    box(ctx, iso, 5.8, 2.5, z, 1.2, 1.0, 0.25, hexc("#444a5e"), alpha=a)  # TIA
    for i in range(2):  # レーザー
        box(ctx, iso, 7.6, 0.6 + i * 0.7, z, 0.6, 0.5, 0.35, hexc("#c0504d"), alpha=a)
    box(ctx, iso, 8.5, 0.7, z, 2.0, 2.8, 0.18, hexc("#5a5f9e"), alpha=a, top=hexc("#6e74b8"))  # PIC（変調器・PD）
    o = [iso.p(10.5, 1.4, z + .1), iso.p(11.0, 1.4, z + .1)]
    glow_line(ctx, o, CYAN, 3, a)
    box(ctx, iso, 11.0, 1.0, z, 1.5, 2.4, 0.8, hexc("#d6dde8"), alpha=a)  # 光コネクタ
    f = [iso.p(12.5, 1.6, 0.8), iso.p(15.5, 1.6, 0.8)]
    glow_line(ctx, f, CYAN, 4, a); pulses(ctx, f, T, 200, 40, CYAN, 5, alpha=a)


def package_chip(ctx, iso, T):
    sub = hexc("#2d6a4f")
    box(ctx, iso, 0, 0, 0, 10, 10, 0.5, sub)
    eng = hexc("#8fa3c0"); die = hexc("#3a4256")
    back_f = [[iso.p(0.6, 5, 0.8), iso.p(-4, 5, 0.8)], [iso.p(5, 0.6, 0.8), iso.p(5, -4, 0.8)]]
    front_f = [[iso.p(9.4, 5, 0.8), iso.p(14, 5, 0.8)], [iso.p(5, 9.4, 0.8), iso.p(5, 14, 0.8)]]
    for f in back_f:
        glow_line(ctx, f, CYAN, 5, .8); pulses(ctx, f[::-1], T, 260, 90, CYAN, 7)
    box(ctx, iso, 0.6, 3.8, 0.5, 1.6, 2.4, 0.5, eng)
    box(ctx, iso, 3.8, 0.6, 0.5, 2.4, 1.6, 0.5, eng)
    box(ctx, iso, 3.5, 3.5, 0.5, 3, 3, 0.7, die, top=hexc("#4c5672"))
    for k in range(5):
        a = iso.p(3.8, 3.8 + k * 0.6, 1.2); b = iso.p(6.2, 3.8 + k * 0.6, 1.2)
        glow_line(ctx, [a, b], CYAN, 2, .35 + .25 * math.sin(T * 4 + k), glow=False)
    box(ctx, iso, 7.8, 3.8, 0.5, 1.6, 2.4, 0.5, eng)
    box(ctx, iso, 3.8, 7.8, 0.5, 2.4, 1.6, 0.5, eng)
    for f in front_f:
        glow_line(ctx, f, CYAN, 5, .8); pulses(ctx, f, T, 260, 90, CYAN, 7)


# ---------- シーン ----------
def sc_title(ctx, lt, ls, T):
    header(ctx, "光電融合デバイス", lt)
    k = back(lt / 0.8)
    iso = Iso(W / 2, 900 + (1 - k) * 300 + 12 * math.sin(T * 2), 46 * lerp(0.6, 1, k), 5, 5)
    package_chip(ctx, iso, T)
    a = ap(lt, .6, .5)
    text(ctx, "CPO", W / 2, 450, 150, CYAN, alpha=a, outline=NAVY, ow=14)
    text(ctx, "Co-Packaged Optics", W / 2, 525, 46, (0.85, 0.95, 1), alpha=a)
    la = ap(lt, ls[1])
    label(ctx, "光エンジン（OE）", 820, 1300, iso.p(8.6, 6.2, 1.0), alpha=la, size=36)
    label(ctx, "スイッチASIC", 260, 1300, iso.p(5, 6.5, 1.2), col=ZUNDA, alpha=la, size=36)
    label(ctx, "パッケージ基板", W / 2, 640, iso.p(2.0, 1.0, 0.5), col=(.8, .9, 1), alpha=ap(lt, ls[1] + .6), size=32)


def sc_pluggable(ctx, lt, ls, T):
    header(ctx, "従来：プラガブル光トランシーバ", lt, "STEP 1")
    # P3（モジュール内部）の間は基板ビューを退避
    bv = 1 - win(lt, ls[3], ls[4])
    if bv > 0.01:
        iso = Iso(W / 2, 1010, 38, 9, 5.5)
        ctx.push_group()
        focus = "trace" if ls[1] <= lt < ls[3] else None
        die_c, mods = switch_view(ctx, iso, T, 0, lt, focus)
        # P0
        a0 = ap(lt, .5) * bv * (1 - ap(lt, ls[1], .3))
        label(ctx, "スイッチASIC\n（SerDes内蔵）", 230, 640, iso.p(die_c[0], die_c[1] - 1, 0.9), col=ZUNDA, alpha=a0, size=32)
        label(ctx, "PCB配線＋コネクタ", 520, 1330, iso.p(11, 7.2, 0), col=ORANGE, alpha=ap(lt, 2.0) * bv, size=32)
        label(ctx, "プラガブル\n（OSFP等）", 900, 1300, iso.p(16.2, 9.6, 1.1), alpha=ap(lt, 3.5) * bv, size=32)
        label(ctx, "前面パネル", 900, 640, iso.p(17.8, 1.0, 1.8), col=(.8, .85, .95), alpha=ap(lt, 4.2) * bv * (1 - ap(lt, ls[1], .3)), size=30)
        # P2: LR SerDes
        a2 = ap(lt, ls[2]) * (1 - ap(lt, ls[3]))
        if a2 > 0:
            label(ctx, "LR SerDes：強い等化（CTLE/FFE/DFE）\n＝電力大", 560, 640, iso.p(die_c[0], die_c[1], 0.9), col=ORANGE, alpha=a2 * bv, size=30)
        # P4: 電力
        a4 = ap(lt, ls[4] + .2)
        if a4 > 0:
            dx, dy = iso.p(die_c[0], die_c[1], 1)
            heat(ctx, dx, dy, T, a4)
            for (x, y, z, w, d, h, kk) in mods:
                px, py = iso.p(x + w / 2, y + d / 2, h)
                heat(ctx, px, py, T + x + y, a4 * .9, n=2, spread=30, hgt=90)
            label(ctx, "1.6T：20〜30W級／個 × 数十ポート", 560, 640, col=RED, alpha=a4, size=34)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(bv)
    # P1: アイダイアグラム（送信端 vs 受信端）
    a1 = win(lt, ls[1] + .2, ls[3] - .2)
    if a1 > 0:
        ctx.push_group()
        eye(ctx, 60, 310, 450, 300, 1.0, T, "ASIC送信端", ORANGE)
        eye(ctx, 570, 310, 450, 300, 0.15, T, "モジュール入力（数十cm後）", RED)
        text(ctx, "→", W / 2, 480, 60, (1, 1, 1))
        ctx.pop_group_to_source(); ctx.paint_with_alpha(a1)
    # P3: モジュール内部
    a3 = win(lt, ls[3], ls[4])
    if a3 > 0:
        iso2 = Iso(W / 2, 900, 58, 7, 2.2)
        ctx.push_group()
        module_cutaway(ctx, iso2, T, 1)
        label(ctx, "電気端子", 170, 640, iso2.p(0.9, 0.6, 0.4), col=GOLD, size=32)
        label(ctx, "DSP\n等化・CDR・リタイミング", 360, 1260, iso2.p(3.6, 3.3, 0.7), col=ZUNDA, size=32)
        label(ctx, "ドライバ／TIA", 560, 470, iso2.p(6.4, 0.8, 0.6), col=ORANGE, size=32)
        label(ctx, "レーザー", 830, 600, iso2.p(7.9, 0.6, 0.7), col=RED, size=32)
        label(ctx, "変調器・PD（PIC）", 860, 1180, iso2.p(9.5, 3.5, 0.55), size=32)
        label(ctx, "光コネクタ", 960, 1330, iso2.p(11.7, 3.4, 0.5), col=(.85, .9, 1), size=30)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(a3)


def sc_cpo(ctx, lt, ls, T):
    header(ctx, "CPO：光エンジンをパッケージ内へ", lt, "STEP 2")
    k = ease((lt - 0.3) / 2.2)
    iso = Iso(W / 2, 960, lerp(38, 44, k), lerp(9, 9.3, k), lerp(5.5, 5.3, k))
    focus = "link" if ls[1] <= lt < ls[2] else ("els" if ls[2] <= lt < ls[3] else None)
    die_c, mods = switch_view(ctx, iso, T, k, lt, focus)
    a0 = ap(lt, 2.6)
    label(ctx, "光エンジン（OE）", 230, 1330, iso.p(mods[1][0] + .6, mods[1][1] + 1.2, .75), alpha=a0, size=34)
    label(ctx, "パッケージ基板", 240, 560, iso.p(die_c[0] - 3.7, die_c[1] - 3.2, 0.3), col=ZUNDA, alpha=a0, size=34)
    a1 = win(lt, ls[1], ls[2])
    label(ctx, "短距離電気リンク\nDSPリタイマ不要・低電力SerDes", W / 2, 420 + 0, iso.p(die_c[0] + 1.5, die_c[1] - 1.3, 0.3),
          col=ORANGE, alpha=a1, size=32)
    a2 = ap(lt, ls[2])
    label(ctx, "ELS\n（外部光源・前面から交換可）", 830, 560, iso.p(16.6, 0.4, 1.0), col=RED, alpha=a2, size=30)
    label(ctx, "PMファイバ：CW光", 560, 720, iso.p(12.5, 1.6, 0.35), col=PINK, alpha=a2 * (1 - ap(lt, ls[3])), size=30)
    a3 = ap(lt, ls[3])
    label(ctx, "データ光 → 光コネクタ（MPO等）", 640, 1330, iso.p(17.6, 7.5, 1.1), alpha=a3, size=32)


def sc_engine(ctx, lt, ls, T):
    header(ctx, "光エンジン（OE）の構造", lt, "STEP 3")
    iso = Iso(W / 2 + 20, 1010, 58, 5, 3)
    zt = 0.9           # PIC 上面
    # EIC：E1 で一度密着（3D積層）→ E2 以降は持ち上げて半透明（PIC を見せる）
    st = win(lt, ls[1] + .3, ls[2] - .2, .8)
    ze = lerp(zt + 3.2, zt + 0.08, st)
    ea = lerp(1, .9, st) if lt < ls[2] else lerp(.9, .28, ap(lt, ls[2], .6))
    box(ctx, iso, -0.4, -0.4, 0, 10.8, 6.8, 0.4, hexc("#2d6a4f"))           # 基板
    box(ctx, iso, 0, 0, 0.4, 10, 6, 0.5, hexc("#5a5f9e"), top=hexc("#6e74b8"))  # PIC
    # ---- PIC 上の回路 ----
    rings_tx = [3.0, 4.6, 6.2, 7.8]
    pa = ap(lt, ls[2])  # 光が流れ始める
    # 送信：入力エッジカプラ（CW, 多波長）→ バス導波路 → 出力
    tx_in = [iso.p(-3.0, 1.2, zt), iso.p(0, 1.2, zt), iso.p(2.2, 1.2, zt)]
    tx_bus = [iso.p(2.2, 1.2, zt), iso.p(10, 1.2, zt)]
    tx_out = [iso.p(10, 1.2, zt), iso.p(13.5, 1.2, zt)]
    glow_line(ctx, [iso.p(0, 1.2, zt), iso.p(10, 1.2, zt)], CYAN, 2.5, .5, glow=False)
    if pa > 0:
        glow_line(ctx, tx_in, PINK, 4, pa)
        glow_line(ctx, tx_bus, PINK, 3, pa * .6)
        glow_line(ctx, tx_out, CYAN, 4, pa)
        for j in range(4):
            pulses(ctx, tx_out, T + j * .13, 300, 60, LAMBDA[j], 6, alpha=pa, pattern=[1, 0, 1, 1, 0, 0, 1][j:] + [1, 0, 1][:j])
    for j, rx in enumerate(rings_tx):
        ring = iso_circle(iso, rx, 1.2 + 0.62, zt, 0.5)
        col = LAMBDA[j] if lt >= ls[3] else (1, .5, 1)
        glow_line(ctx, ring, col, 3.5, .95)
        box(ctx, iso, rx - .15, 1.2 + .62 + .55, zt, .3, .35, .05, ORANGE)  # ヒーター
    # 受信：入力 → デマックスリング → Ge PD
    rx_in = [iso.p(13.5, 4.6, zt), iso.p(10, 4.6, zt), iso.p(2.2, 4.6, zt)]
    glow_line(ctx, [iso.p(10, 4.6, zt), iso.p(2.2, 4.6, zt)], CYAN, 2.5, .5, glow=False)
    ra = ap(lt, ls[4])
    if ra > 0:
        glow_line(ctx, rx_in[:2], CYAN, 4, ra)
        for j in range(4):
            pulses(ctx, rx_in[:2], T + j * .1, 300, 60, LAMBDA[j], 6, alpha=ra, pattern=[1, 1, 0, 1, 0, 1])
    for j, rx in enumerate(reversed(rings_tx)):
        jj = 3 - j
        ring = iso_circle(iso, rx, 4.6 - 0.62, zt, 0.5)
        glow_line(ctx, ring, LAMBDA[jj] if lt >= ls[3] else (1, .5, 1), 3.5, .95)
        drop = [iso.p(rx - .7, 4.6 - 1.24, zt), iso.p(rx + .7, 4.6 - 1.24, zt)]
        glow_line(ctx, drop, CYAN, 2.5, .6, glow=False)
        box(ctx, iso, rx + .7, 4.6 - 1.24 - .3, zt, .6, .6, .15, GOLD)  # Ge PD
        if ra > 0:
            pulses(ctx, drop, T + jj * .2, 120, 40, LAMBDA[jj], 5, alpha=ra)
    # カプラ（E5 で強調）
    ca = win(lt, ls[5], 999)
    for (cx, cy) in ((0, 1.2), (10, 1.2), (10, 4.6)):
        q = iso.p(cx, cy, zt)
        dot(ctx, *q, 9 + 3 * ca, (1, 1, 1), .5 + .5 * ca)
    # ---- EIC ----
    box(ctx, iso, 0.6, 0.3, ze, 8.8, 5.4, 0.5, hexc("#30323d"), alpha=ea, top=hexc("#3d4050"))
    blk = [("DRV", rx, 1.3, ORANGE) for rx in rings_tx] + [("TIA", rx + .5, 3.2, GOLD) for rx in rings_tx]
    for name, bx, by, col in blk:
        box(ctx, iso, bx - .45, by - .4, ze + .5, .9, .8, .12, shade(col, .55), alpha=ea)
    box(ctx, iso, 1.0, 4.6, ze + .5, 1.6, .8, .12, shade(CYAN, .45), alpha=ea)
    # 3D 接続（E3: ドライバ→リング, E4: PD→TIA）
    va = ap(lt, ls[2] + 1.5) * (ze - zt > 1)
    if va > 0:
        for name, bx, by, col in blk:
            on = name == "DRV" or lt >= ls[4]
            if not on:
                continue
            ry = 1.82 if name == "DRV" else 3.36
            rx_ = bx if name == "DRV" else bx + .5
            a_, b_ = iso.p(rx_, ry, zt + .05), iso.p(bx, by, ze)
            ctx.set_dash([8, 8]); glow_line(ctx, [a_, b_], col, 2.5, va * .9, glow=False); ctx.set_dash([])
    # ---- ラベル ----
    a0 = win(lt, .5, ls[2])
    label(ctx, "EIC（CMOS）\nドライバ・TIA・制御", 270, 470, iso.p(1.5, 0.5, ze + .5), col=ORANGE, alpha=a0, size=32)
    label(ctx, "PIC（シリコンフォトニクス）\n導波路・変調器・Ge PD", 330, 1330, iso.p(3, 6, 0.6), alpha=a0, size=32)
    a1 = win(lt, ls[1] + .8, ls[2])
    label(ctx, "3D積層：ハイブリッド接合等\n（例：TSMC COUPE＝SoIC）", 760, 470, iso.p(9.0, 3.0, zt + .3), col=ZUNDA, alpha=a1, size=30)
    a2 = win(lt, ls[2], ls[4] + .2)
    label(ctx, "CW光（ELSから）", 200, 900, iso.p(-2.0, 1.2, zt), col=PINK, alpha=a2, size=30)
    label(ctx, "MRM（マイクロリング変調器）\n＋ヒーター", 330, 560, iso.p(4.6, 2.4, zt), col=(1, .5, 1), alpha=a2 * (1 - ap(lt, ls[3])), size=30)
    label(ctx, "DRV → MRM", 830, 520, iso.p(7.8, 1.3, ze + .6), col=ORANGE, alpha=a2 * ap(lt, ls[2] + 1.5), size=30)
    a3 = win(lt, ls[3], ls[4])
    label(ctx, "λ1〜λ4：WDM", 330, 560, iso.p(4.6, 2.4, zt), col=(1, .9, .5), alpha=a3, size=34)
    label(ctx, "変調された光 → ファイバへ", 860, 900, iso.p(12.5, 1.2, zt), alpha=win(lt, ls[2] + 1, ls[4]), size=28)
    a4 = win(lt, ls[4], ls[5])
    label(ctx, "デマックス用リング", 250, 1330, iso.p(3.0, 4.6 - .62 + .5, zt), col=(1, .9, .5), alpha=a4, size=30)
    label(ctx, "Ge PD → TIA", 820, 1330, iso.p(8.8, 3.4, zt + .15), col=GOLD, alpha=a4, size=32)
    label(ctx, "受信データ光", 890, 840, iso.p(12.5, 4.6, zt), alpha=a4, size=28)
    a5 = ap(lt, ls[5])
    label(ctx, "エッジカプラ（V溝ファイバアレイ等）", W / 2, 1330, iso.p(0, 1.2, zt), col=(1, 1, 1), alpha=a5, size=30)
    label(ctx, "※グレーティングカプラ方式もある", W / 2, 420, col=(.8, .9, 1), alpha=a5, size=28)


def sc_benefit(ctx, lt, ls, T):
    header(ctx, "CPOの効果（目安）", lt, "STEP 4")
    iso = Iso(W / 2, 1060, 62, 4, 1.5)
    box(ctx, iso, -1.5, -1, -0.3, 11, 5, 0.3, hexc("#22385e"))
    h1 = 7 * back((lt - .3) / .9)
    h2 = 7 / 3.5 * back((lt - 1.2) / .9)
    if h1 > 0:
        box(ctx, iso, 0, 0.5, 0, 2.2, 2.2, h1, hexc("#e0605a"))
    if h2 > 0:
        box(ctx, iso, 5.5, 0.5, 0, 2.2, 2.2, h2, ZUNDA)
    a = ap(lt, .6)
    text(ctx, "光I/Oのエネルギー効率（pJ/bit）", W / 2, 420, 38, (.85, .93, 1), alpha=a)
    tp = iso.p(1.1, 1.6, 0); text(ctx, "プラガブル（DSP）", tp[0] - 30, tp[1] + 110, 36, alpha=a, outline=NAVY)
    tp2 = iso.p(6.6, 1.6, 0); text(ctx, "CPO", tp2[0] + 10, tp2[1] + 110, 46, ZUNDA, alpha=ap(lt, 1.3), outline=NAVY)
    q = iso.p(1.1, 1.6, 7.4)
    label(ctx, "約3.5倍の差\n（NVIDIA公称）", 770, 560, col=ZUNDA, alpha=ap(lt, 2.0), size=36)
    a1 = ap(lt, ls[1])
    label(ctx, "十数〜20 pJ/bit級", q[0] - 40, q[1] - 50, col=RED, alpha=a1, size=32)
    q2 = iso.p(6.6, 1.6, 2.4)
    label(ctx, "≈5 pJ/bit前後", q2[0] + 60, q2[1] - 60, col=ZUNDA, alpha=a1, size=32)
    a2 = ap(lt, ls[2])
    label(ctx, "帯域密度↑（前面パネル制約なし）\nレーザー数↓（ELSで共有）", W / 2, 1340, col=CYAN, alpha=a2, size=34)


def sc_roadmap(ctx, lt, ls, T):
    header(ctx, "実装形態の進化", lt, "STEP 5")
    iso = Iso(W / 2 - 10, 1000, 54, 3.6 * 2 / 2 + 1.4, -5.4 + 1.2)
    steps = [("プラガブル\n（DSP）", (.75, .8, .9), "#5b6577"), ("LPO\n（DSPレス）", (.6, .85, .8), "#3f8f86"),
             ("CPO\n2025年〜", CYAN, "#3aa0c8"), ("OIO\nXPU直結", (.65, .6, 1), "#7a6be0"),
             ("チップ内\n光配線\n研究段階", (.95, .55, 1), "#c35ad6")]
    times = [0.2, 1.4, 3.0, ls[1] + .8, ls[1] + 2.5]
    geo = []
    for i in range(5):
        k = back((lt - times[i]) / .6)
        geo.append((i * 1.3, -i * 3.0, (1 + i * 1.1) * k, k))
    for i in reversed(range(5)):
        x, y, hgt, k = geo[i]
        if k > 0:
            box(ctx, iso, x, y, 0, 2.4, 2.2, hgt, hexc(steps[i][2]))
    tops = [iso.p(x + 1.2, y + 1.1, hgt) for x, y, hgt, k in geo if k > 0]
    if lt > times[-1] + .6 and len(tops) == 5:
        glow_line(ctx, tops, CYAN, 3, .6); pulses(ctx, tops, T, 250, 120, CYAN, 7)
    for i, (name, lc, col) in enumerate(steps):
        x, y, hgt, k = geo[i]
        if k <= 0:
            continue
        q = iso.p(x + 1.2, y + 1.1, hgt)
        label(ctx, name, q[0], q[1] - 120 - (40 if i % 2 else 0), q, col=lc, alpha=ap(lt, times[i] + .2), size=28)
        if i == 2:
            b = iso.p(x + 1.2, y + 2.2, 0)
            text(ctx, "▲ スイッチで量産", b[0] + 40, b[1] + 60 + 6 * math.sin(T * 5), 32, ZUNDA, alpha=ap(lt, 3.4), outline=NAVY)
    a2 = ap(lt, ls[2])
    if a2 > 0:
        x0, y0 = 70, 1190
        rrect(ctx, x0, y0, W - 140, 220, 24)
        ctx.set_source_rgba(.05, .1, .22, .92 * a2); ctx.fill_preserve()
        ctx.set_source_rgba(*ZUNDA, a2); ctx.set_line_width(3); ctx.stroke()
        text(ctx, "NTT IOWN 光電融合デバイス（PEC）ロードマップ", W / 2, y0 + 52, 32, ZUNDA, alpha=a2)
        items = [("PEC-2", "ボード間"), ("PEC-3", "チップ間"), ("PEC-4", "チップ内")]
        for j, (n, d) in enumerate(items):
            aa = ap(lt, ls[2] + .8 + j * .8)
            cx = x0 + 150 + j * 320
            text(ctx, n, cx, y0 + 125, 40, (1, 1, 1), alpha=aa)
            text(ctx, d, cx, y0 + 180, 32, (.8, .9, 1), alpha=aa, bold=False)
            if j < 2:
                text(ctx, "→", cx + 160, y0 + 150, 44, ZUNDA, alpha=aa)


def resonance_plot(ctx, x, y, w, h, shift, a, T):
    """リング共振器の透過スペクトル（ノッチ）と、レーザー波長"""
    rrect(ctx, x, y, w, h, 20)
    ctx.set_source_rgba(.03, .06, .14, .93 * a); ctx.fill_preserve()
    ctx.set_source_rgba(1, .5, 1, a); ctx.set_line_width(3); ctx.stroke()
    px, py, pw, ph = x + 70, y + 70, w - 110, h - 140
    ctx.set_source_rgba(1, 1, 1, .6 * a); ctx.set_line_width(2)
    ctx.move_to(px, py); ctx.line_to(px, py + ph); ctx.line_to(px + pw, py + ph); ctx.stroke()
    text(ctx, "透過率", px - 10, py - 18, 26, (1, 1, 1), alpha=a, align="left")
    text(ctx, "波長 λ", px + pw, py + ph + 44, 26, (1, 1, 1), alpha=a, align="right")
    lam0 = px + pw * .42
    ctx.set_dash([10, 8]); ctx.set_source_rgba(*PINK, a); ctx.move_to(lam0, py); ctx.line_to(lam0, py + ph); ctx.stroke(); ctx.set_dash([])
    text(ctx, "レーザー波長", lam0, py + ph + 44, 26, PINK, alpha=a)
    c = lam0 + shift * pw * .35
    ctx.move_to(px, py + 10)
    for i in range(1, 201):
        xx = px + pw * i / 200
        g = 1 / (1 + ((xx - c) / 22) ** 2)
        ctx.line_to(xx, py + 10 + (ph - 20) * .9 * g)
    ctx.set_source_rgba(1, .5, 1, a); ctx.set_line_width(4); ctx.stroke()


def sc_challenge(ctx, lt, ls, T):
    header(ctx, "CPOの技術課題", lt, "STEP 6")
    # 課題1：熱（共振波長シフトとヒーター制御）
    a1 = win(lt, .2, ls[2])
    if a1 > 0:
        heat_k = ease((lt - 1.0) / 2.5)                       # 温度上昇でレッドシフト
        fb = ap(lt, ls[1] + .5, 2.0)                         # フィードバックで引き戻し
        shift = heat_k * (1 - fb)
        resonance_plot(ctx, 70, 330, W - 140, 520, shift, a1, T)
        text(ctx, "温度↑ → 共振波長が長波長側へ（約70pm/℃）", W / 2, 920, 34, RED, alpha=a1 * ap(lt, 1.2))
        iso = Iso(W / 2, 1150, 60, 0, 0)
        ctx.push_group()
        box(ctx, iso, -3, -1.5, -.4, 6, 3, .4, hexc("#5a5f9e"), top=hexc("#6e74b8"))
        glow_line(ctx, [iso.p(-3, -.8), iso.p(3, -.8)], PINK, 3, .9)
        glow_line(ctx, iso_circle(iso, 0, .1, 0, .7), (1, .5, 1), 4, 1)
        box(ctx, iso, -.3, .95, 0, .6, .4, .06, ORANGE)
        if fb > 0:
            label(ctx, "ヒーター＋PD監視で波長ロック", W / 2 + 160, 1330, iso.p(0, 1.2, .1), col=ORANGE, alpha=fb, size=30)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(a1)
    # 課題2：保守性
    a2 = win(lt, ls[2], ls[3])
    if a2 > 0:
        iso = Iso(W / 2, 900, 44, 9, 5.5)
        pull = ease(((lt - ls[2]) % 3.0 - .5) / 1.0) * (1 - ease(((lt - ls[2]) % 3.0 - 2.2) / .6))
        ctx.push_group()
        die_c, mods = switch_view(ctx, iso, T, 1, 99, els_pull=max(pull, 1e-3))
        ctx.pop_group_to_source(); ctx.paint_with_alpha(a2)
        label(ctx, "OE：直付け → 交換困難", 260, 520, iso.p(mods[0][0] + .6, mods[0][1], .8), col=RED, alpha=a2, size=32)
        label(ctx, "ELS：前面から抜き差し可", 760, 1300, iso.p(17.5 + pull * 3.5, 9.2, 1.0), col=ZUNDA, alpha=a2, size=32)
    # 課題3：その他
    a3 = ap(lt, ls[3])
    if a3 > 0:
        items = [("多芯ファイバ実装", "サブμmアライメント・着脱式コネクタ"), ("KGD・光テスト", "実装前のウェハレベル光検査"),
                 ("標準化・エコシステム", "OIF等でマルチベンダー化")]
        for i, (tt, sub) in enumerate(items):
            k = back((lt - ls[3] - i * .7) / .5)
            if k <= 0:
                continue
            y = 380 + i * 330
            x = lerp(-900, 60, k)
            rrect(ctx, x, y, 960, 280, 30)
            ctx.set_source_rgba(.07, .14, .3, .92); ctx.fill_preserve()
            ctx.set_source_rgba(*ZUNDA, 1); ctx.set_line_width(4); ctx.stroke()
            iso = Iso(x + 160, y + 160, 34, 2, 2)
            box(ctx, iso, 0, 0, 0, 4, 4, 0.3, hexc("#2d6a4f"))
            box(ctx, iso, 1.2, 1.2, 0.3, 1.6, 1.6, 0.4, hexc("#3a4256"))
            if i == 0:
                for j in range(6):
                    glow_line(ctx, [iso.p(4, .4 + j * .6, .4), iso.p(6.5, .4 + j * .6 + 1.5, .4)], CYAN, 2.5, .9)
            elif i == 1:
                for j in range(3):
                    dot(ctx, *iso.p(1 + j, 3.3, .35), 6, (.4, 1, .4))
            else:
                text(ctx, "OIF", x + 160, y + 120, 40, ZUNDA)
            text(ctx, tt, x + 330, y + 125, 50, (1, 1, 1), align="left")
            text(ctx, sub, x + 330, y + 200, 32, (.75, .88, 1), align="left", bold=False)


def sc_end(ctx, lt, ls, T):
    k = back(lt / .8)
    iso = Iso(W / 2, 920 + 12 * math.sin(T * 2), 46 * lerp(.6, 1, k), 5, 5)
    package_chip(ctx, iso, T)
    a = ap(lt, .3, .5)
    text(ctx, "電気は最短に、", W / 2, 400, 80, ORANGE, alpha=a, outline=NAVY, ow=12)
    text(ctx, "光はチップの隣へ", W / 2, 500, 80, CYAN, alpha=a, outline=NAVY, ow=12)
    fo = ease((lt - (scenes[-1]["end"] - scenes[-1]["start"] - 0.8)) / .8)
    if fo > 0:
        ctx.set_source_rgba(0, 0, 0, fo); ctx.paint()


SCENE_FN = {"title": sc_title, "pluggable": sc_pluggable, "cpo": sc_cpo, "engine": sc_engine,
            "benefit": sc_benefit, "roadmap": sc_roadmap, "challenge": sc_challenge, "end": sc_end}


def frame(surf, T):
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_GOOD)
    background(ctx, T)
    for sc in scenes:
        if sc["start"] <= T < sc["end"] or (sc is scenes[-1] and T >= sc["start"]):
            lt = T - sc["start"]
            SCENE_FN[sc["name"]](ctx, lt, sc["lines"], T)
            f = max(1 - ease(lt / .3), ease((T - sc["end"] + .25) / .25) if sc is not scenes[-1] else 0)
            if f > 0:
                ctx.set_source_rgba(*NAVY, f); ctx.paint()
            break
    subtitle(ctx, T)


def main():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    if "--scenes" in sys.argv:
        for s in scenes:
            print(s["name"], round(s["start"], 2), round(s["end"], 2), [round(x, 2) for x in s["lines"]])
        return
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
        if i % 600 == 0:
            print(f"frame {i}/{n}", flush=True)
    p.stdin.close(); p.wait()
    json.dump({"total": TOTAL, "starts": [m["start"] for m in meta]}, open(os.path.join(BUILD, "timeline.json"), "w"))
    print("done", out, TOTAL)


if __name__ == "__main__":
    main()
