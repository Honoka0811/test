"""迷子になりそうな巨大温泉ホテル TOP5 ショート動画 (1080x1920, 縦型)

make_video.py の描画・音声ヘルパを再利用。
実行: SSL_CERT_FILE=/root/.ccr/ca-bundle.crt python3 make_maze_video.py
  -> out/maze_onsen_short.mp4
迷子度の順位は独断。数値は各施設の紹介・予約サイト掲載情報より。
"""
import asyncio
import math
import os
import subprocess
import wave
from collections import deque

import numpy as np
from PIL import ImageDraw

import edge_tts
import make_video as mv
from make_video import (W, H, FPS, SR, font, gradient, text_c, fit_size, ease_out, ease_out_back,
                        draw_confetti, make_bgm, sfx_pop, sfx_drumroll, sfx_fanfare)

OUT = mv.OUT
TMP = os.path.join(OUT, "tmp_maze")
os.makedirs(TMP, exist_ok=True)
HEADER = "迷子になりそうな巨大温泉ホテル"

SCENES = [
    dict(kind="intro",
         say="広すぎて迷子になりそう！巨大温泉ホテル、迷子度ランキング！",
         sub="広すぎて迷子になりそう！\n巨大温泉ホテル", bg=("#00b09b", "#96c93d")),
    dict(kind="rank", rank=5, name="下呂温泉 水明館", place="岐阜県下呂市",
         stat=(4, "館"), stat_label="飛騨川沿いにずらり", tag="大浴場は3か所", meter=0.6,
         say="第5位！下呂温泉、水明館！飛騨川沿いに4つの館！湯めぐりしてたら、自分の部屋どこだっけ？",
         sub="湯めぐりしてたら\n自分の部屋どこだっけ？", bg=("#2193b0", "#6dd5ed")),
    dict(kind="rank", rank=4, name="登別温泉\n第一滝本館", place="北海道登別市",
         stat=(1500, "坪"), stat_label="大浴場の広さ", tag="浴槽はなんと35個", meter=0.7,
         say="第4位！登別温泉、第一滝本館！大浴場はなんと1500坪！お風呂の中で迷子になれちゃう！",
         sub="お風呂の中で\n迷子になれちゃう！", bg=("#11998e", "#38ef7d")),
    dict(kind="rank", rank=3, name="賢島宝生苑", place="三重県志摩市",
         stat=None, big_text="館内に町！？", stat_label="吹き抜けに日本庭園や滝", tag="お散歩気分で迷子", meter=0.8,
         say="第3位！かしこじま、ほうしょうえん！吹き抜けに庭園や滝、まるで館内に町！迷子確定！",
         sub="まるで館内に町！\n迷子確定！", bg=("#f7971e", "#ffd200")),
    dict(kind="rank", rank=2, name="別府温泉\n杉乃井ホテル", place="大分県別府市",
         stat=(2000, "人"), stat_prefix="約", stat_label="泊まれる人数（客室554室）", tag="棚湯は300人入れる", meter=0.9,
         say="第2位！別府温泉、杉乃井ホテル！泊まれるのは約2000人！絶景の棚湯で、帰り道を忘れそう！",
         sub="絶景すぎて\n帰り道を忘れそう！", bg=("#8e2de2", "#4a00e0")),
    dict(kind="drum",
         say="そして、迷子度ナンバーワンは……",
         sub="迷子度ナンバーワンは……", bg=("#000000", "#434343")),
    dict(kind="rank", rank=1, name="南紀勝浦温泉\nホテル浦島", place="和歌山県那智勝浦町",
         stat=(4, "館"), stat_label="岬にどーんと4つの館", tag="洞窟風呂「忘帰洞」", meter=1.0,
         say="南紀勝浦温泉、ホテル浦島！岬にどーんと4つの館！洞窟風呂のぼうきどうは、名前のとおり帰るのを忘れちゃう！",
         sub="洞窟風呂「忘帰洞」で\n帰るのを忘れちゃう！", bg=("#f12711", "#f5af19")),
    dict(kind="outro",
         say="あなたが迷子になってみたいのはどこ？コメントで教えてね！",
         sub="迷子になってみたいのは？\nコメントで教えてね！", bg=("#00b09b", "#96c93d")),
]


async def tts_all():
    for i, s in enumerate(SCENES):
        mp3 = os.path.join(TMP, f"n{i}.mp3")
        if not os.path.exists(mp3) or os.path.getsize(mp3) == 0:
            await edge_tts.Communicate(s["say"], mv.VOICE, rate="+28%", pitch="+15Hz",
                                       proxy=os.environ.get("HTTPS_PROXY")).save(mp3)
        wav = os.path.join(TMP, f"n{i}.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ar", "44100", "-ac", "1", wav], check=True)
        with wave.open(wav) as w:
            s["voice_len"] = w.getnframes() / w.getframerate()


# ---------- 迷路 ----------
_maze_cache = {}


def maze(cols, rows, seed):
    """DFSで迷路生成。walls[(cell, dir)] -> 通路なら open に入る。解の経路も返す。"""
    key = (cols, rows, seed)
    if key in _maze_cache:
        return _maze_cache[key]
    rs = np.random.RandomState(seed)
    opened = set()
    seen = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        x, y = stack[-1]
        nb = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= x + dx < cols and 0 <= y + dy < rows and (x + dx, y + dy) not in seen]
        if nb:
            n = nb[rs.randint(len(nb))]
            opened.add(frozenset(((x, y), n)))
            seen.add(n)
            stack.append(n)
        else:
            stack.pop()
    # BFSで解
    goal = (cols - 1, rows - 1)
    prev = {(0, 0): None}
    q = deque([(0, 0)])
    while q:
        c = q.popleft()
        if c == goal:
            break
        x, y = c
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in prev and frozenset((c, n)) in opened:
                prev[n] = c
                q.append(n)
    path = []
    c = goal
    while c is not None:
        path.append(c)
        c = prev[c]
    path.reverse()
    _maze_cache[key] = (opened, path)
    return opened, path


def draw_maze(d, rank, t, dur, box=(130, 1250, W - 130, 1585)):
    x0, y0, x1, y1 = box
    rows = 4 + (6 - rank)
    cols = int(rows * (x1 - x0) / (y1 - y0))
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    opened, path = maze(cols, rows, 100 + rank)
    d.rounded_rectangle([x0 - 18, y0 - 18, x1 + 18, y1 + 18], 24, fill=(255, 255, 255, 225))
    wc, lw = (60, 60, 90), 6
    for cx in range(cols):
        for cy in range(rows):
            px, py = x0 + cx * cw, y0 + cy * ch
            if cx + 1 < cols and frozenset(((cx, cy), (cx + 1, cy))) not in opened:
                d.line([px + cw, py, px + cw, py + ch], fill=wc, width=lw)
            if cy + 1 < rows and frozenset(((cx, cy), (cx, cy + 1))) not in opened:
                d.line([px, py + ch, px + cw, py + ch], fill=wc, width=lw)
    # 外枠 (左上が入口、右下のゴールに「湯」)
    d.line([x0, y0 + ch, x0, y1], fill=wc, width=lw)
    d.line([x0, y0, x1, y0], fill=wc, width=lw)
    d.line([x1, y0, x1, y1], fill=wc, width=lw)
    d.line([x0, y1, x1, y1], fill=wc, width=lw)
    gx, gy = x0 + (cols - 0.5) * cw, y0 + (rows - 0.5) * ch
    d.ellipse([gx - ch * 0.35, gy - ch * 0.35, gx + ch * 0.35, gy + ch * 0.35], fill=(255, 120, 60))
    d.text((gx, gy), "湯", font=font(int(ch * 0.45)), fill="white", anchor="mm")
    # 迷う人(点)が解の経路を進む。途中で行き止まりに寄り道しているように揺らす
    p = ease_out(max(0, t - 0.5) / max(1, dur - 1.2)) * (len(path) - 1)
    i = int(p)
    f = p - i
    a = path[i]
    b = path[min(i + 1, len(path) - 1)]
    px = x0 + (a[0] + (b[0] - a[0]) * f + 0.5) * cw
    py = y0 + (a[1] + (b[1] - a[1]) * f + 0.5) * ch
    trail = [(x0 + (c[0] + 0.5) * cw, y0 + (c[1] + 0.5) * ch) for c in path[: i + 1]] + [(px, py)]
    if len(trail) > 1:
        d.line(trail, fill=(255, 170, 40), width=5)
    r = ch * 0.28
    d.ellipse([px - r, py - r, px + r, py + r], fill=(40, 140, 255), outline="white", width=3)
    if i < len(path) - 1:
        bob = 6 * math.sin(t * 8)
        d.text((px + r, py - r - 10 + bob), "?", font=font(int(ch * 0.55)), fill=(220, 40, 80), anchor="lb")


def render_scene(s, t, dur):
    img = gradient(*s["bg"])
    d = ImageDraw.Draw(img, "RGBA")
    kind = s["kind"]
    # 湯気っぽい丸
    for i in range(8):
        x = (i * 173) % W
        y = H - ((t * 90 + i * 260) % (H + 200))
        r = 60 + (i % 3) * 35
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 26))

    d.rounded_rectangle([60, 80, W - 60, 220], 40, fill=(0, 0, 0, 90))
    text_c(d, (W / 2, 150), HEADER, 54, stroke=0)

    if kind == "intro":
        text_c(d, (W / 2, 560), "広すぎて\n迷子！？", int(160 * ease_out_back(t / 0.6)) or 1, stroke=10, spacing=20)
        text_c(d, (W / 2, 900), "巨大温泉ホテル", int(100 * ease_out_back((t - 0.3) / 0.6)) or 1,
               fill=(255, 245, 120), stroke=8)
        text_c(d, (W / 2, 1040), "迷子度ランキング", int(80 * ease_out_back((t - 0.5) / 0.6)) or 1, stroke=7)
        draw_maze(d, 1, t, dur + 2)
    elif kind == "drum":
        shake = 10 * math.sin(t * 60) * min(t / dur, 1)
        text_c(d, (W / 2 + shake, 650), "迷子度\nNo.1は…", 140, fill=(255, 215, 0), stroke=10, spacing=20)
        text_c(d, (W / 2, 1150), "？", int(300 + 40 * math.sin(t * 12)), stroke=12)
    elif kind == "outro":
        draw_confetti(d, t, 7, 40)
        text_c(d, (W / 2, 600), "迷子に\nなりたい？", int(130 * ease_out_back(t / 0.6)) or 1, stroke=10, spacing=20)
        lines = ["1位 ホテル浦島（和歌山）", "2位 杉乃井ホテル（大分）", "3位 賢島宝生苑（三重）",
                 "4位 第一滝本館（北海道）", "5位 水明館（岐阜）"]
        for i, ln in enumerate(lines):
            a = ease_out((t - 0.4 - i * 0.12) / 0.4)
            if a > 0:
                y = 930 + i * 95
                d.rounded_rectangle([140 - (1 - a) * 200, y - 40, W - 140, y + 40], 20, fill=(255, 255, 255, int(210 * a)))
                d.text((W / 2, y), ln, font=font(50), fill=(40, 60, 40), anchor="mm")
        d.text((W / 2, 1450), "※迷子度は独断です", font=font(36), fill="white", anchor="mm")
    else:
        rank = s["rank"]
        if rank == 1:
            draw_confetti(d, t, 3, 70)
        sc = ease_out_back(t / 0.5)
        r = 140 * sc
        cx, cy = W / 2, 420
        medal = {1: (255, 205, 40), 2: (215, 220, 230), 3: (220, 140, 70)}.get(rank, (255, 255, 255))
        if r > 2:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=medal + (255,), outline=(40, 40, 40), width=8)
            d.text((cx, cy - 10), f"{rank}", font=font(max(1, int(170 * sc))), fill=(40, 40, 40), anchor="mm")
            d.text((cx, cy + 88 * sc), "位", font=font(max(1, int(48 * sc))), fill=(40, 40, 40), anchor="mm")
        if rank == 1 and t > 0.3:
            text_c(d, (cx, cy - 200), "★ ★ ★", 64, fill=(255, 230, 80), stroke=6)
        a = ease_out((t - 0.35) / 0.5)
        if a > 0:
            size = fit_size(s["name"], W - 140, 96)
            ny = 690 if "\n" in s["name"] else 700
            text_c(d, (W / 2 + (1 - a) * 600, ny), s["name"], size, stroke=8)
            text_c(d, (W / 2, 845), s["place"], 44, stroke=5)
        if t > 0.6:
            pulse = 1 + 0.08 * max(0, 1 - abs(t - 2.0) * 4)
            if s.get("stat"):
                num, unit = s["stat"]
                n = int(num * ease_out((t - 0.6) / 1.2))
                txt = f"{s.get('stat_prefix', '')}{n:,}{unit}"
            else:
                txt = s["big_text"]
            text_c(d, (W / 2, 975), txt, int(fit_size(txt, W - 160, 140) * pulse), fill=(255, 245, 120), stroke=10)
            text_c(d, (W / 2, 1088), s["stat_label"], 40, stroke=5)
        if t > 1.4:
            tag = s["tag"]
            tw = font(48).getlength(tag) + 80
            a2 = ease_out_back((t - 1.4) / 0.4)
            d.rounded_rectangle([W / 2 - tw / 2 * a2, 1125, W / 2 + tw / 2 * a2, 1205], 40, fill=(255, 255, 255, 235))
            if a2 > 0.6:
                d.text((W / 2, 1165), tag, font=font(48), fill=(220, 40, 80), anchor="mm")
        draw_maze(d, rank, t, dur)
        # 迷子度メーター
        d.text((100, 1638), "迷子度", font=font(34), fill="white", anchor="lm", stroke_width=3, stroke_fill=(30, 30, 30))
        bx0, bx1 = 230, W - 100
        d.rounded_rectangle([bx0, 1624, bx1, 1654], 15, fill=(0, 0, 0, 80))
        bw = (bx1 - bx0) * s["meter"] * ease_out((t - 0.6) / 1.4)
        if bw > 30:
            d.rounded_rectangle([bx0, 1624, bx0 + bw, 1654], 15, fill=(255, 245, 120) if rank > 1 else (255, 80, 80))
        if rank == 1 and t > 2.0:
            text_c(d, (bx1 - 60, 1639), "MAX!", 34, fill="white", stroke=4, stroke_fill=(200, 30, 30))

    sub = s["sub"]
    d.rounded_rectangle([50, 1690, W - 50, 1870], 30, fill=(0, 0, 0, 150))
    text_c(d, (W / 2, 1780), sub, fit_size(sub, W - 160, 60), stroke=0, spacing=12)
    if kind == "outro":
        d.text((W / 2, 1895), "数値は各施設の紹介・予約サイト掲載情報より", font=font(26), fill="white", anchor="mm")
    return img


def main():
    asyncio.run(tts_all())
    pad = {"intro": 0.3, "rank": 0.3, "drum": 0.6, "outro": 1.0}
    t0 = 0.0
    for s in SCENES:
        s["start"] = t0
        s["dur"] = s["voice_len"] + pad[s["kind"]]
        t0 += s["dur"]
    total = t0
    print(f"total {total:.1f}s")

    np.random.seed(0)
    mix = make_bgm(total)[: int(SR * total)] * 0.55

    def add(seg, at, gain=1.0):
        st = int(at * SR)
        e = min(len(mix), st + len(seg))
        if e > st:
            mix[st:e] += seg[: e - st] * gain
    for i, s in enumerate(SCENES):
        with wave.open(os.path.join(TMP, f"n{i}.wav")) as w:
            v = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768.0
        add(sfx_pop(), s["start"])
        if s["kind"] == "drum":
            st, e = int(s["start"] * SR), int((s["start"] + s["dur"]) * SR)
            mix[st:e] *= 0.35
            add(sfx_drumroll(s["dur"]), s["start"])
        if s.get("rank") == 1:
            add(sfx_fanfare(), s["start"])
        add(v, s["start"] + 0.25, 1.6)
    fo = int(SR * 1.2)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)
    audio = os.path.join(TMP, "mix.wav")
    with wave.open(audio, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    out = os.path.join(OUT, "maze_onsen_short.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    si = 0
    for f in range(int(total * FPS)):
        t = f / FPS
        while si + 1 < len(SCENES) and t >= SCENES[si + 1]["start"]:
            si += 1
        s = SCENES[si]
        ff.stdin.write(render_scene(s, t - s["start"], s["dur"]).tobytes())
    ff.stdin.close()
    ff.wait()
    for i, s in enumerate(SCENES):
        render_scene(s, min(2.6, s["dur"] - 0.1), s["dur"]).save(os.path.join(TMP, f"preview{i}.png"))
    print(out)


if __name__ == "__main__":
    main()
