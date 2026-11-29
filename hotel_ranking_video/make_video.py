"""日本の大規模ホテル 客室数ランキング TOP5 ショート動画 (1080x1920, 縦型)

必要なもの: ffmpeg, Pillow, numpy, edge-tts
実行: python3 make_video.py  -> out/hotel_ranking_short.mp4
データ出典: Wikipedia「日本の大規模ホテル一覧」(2026年1月時点)
"""
import asyncio
import json
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import edge_tts

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TMP = os.path.join(OUT, "tmp")
os.makedirs(TMP, exist_ok=True)
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
VOICE = "ja-JP-NanamiNeural"

# (kind, rank, 表示名, 所在地, 客室数, ナレーション, 字幕, 背景色2つ, ひとこと)
SCENES = [
    dict(kind="intro",
         say="日本のでっかいホテル、客室数ランキング！トップ5、いっくよー！",
         sub="日本のでっかいホテル\n客室数ランキング！",
         bg=("#ff5f6d", "#ffc371")),
    dict(kind="rank", rank=5, name="ヴィラフォンテーヌ\n羽田空港", place="東京都大田区", rooms=1717,
         say="第5位！ヴィラフォンテーヌ羽田空港、1717室！空港直結で、寝坊しても飛行機に間に合うかも？",
         sub="空港直結！寝坊しても\n間に合っちゃうかも？", bg=("#2193b0", "#6dd5ed"), tag="✈ 空港直結"),
    dict(kind="rank", rank=4, name="アパホテル&リゾート\n〈東京ベイ幕張〉", place="千葉県千葉市", rooms=2007,
         say="第4位！アパホテル アンド リゾート東京ベイ幕張、2007室！ついに2000室の大台突破〜！",
         sub="ついに2000室の\n大台突破〜！", bg=("#11998e", "#38ef7d"), tag="🎉 2000室超え"),
    dict(kind="rank", rank=3, name="アパホテル&リゾート\n〈大阪なんば駅前タワー〉", place="大阪府大阪市", rooms=2055,
         say="第3位！アパホテル アンド リゾート大阪なんば駅前タワー、2055室！西日本代表が、なんばにドーン！",
         sub="西日本代表が\nなんばにドーン！", bg=("#f7971e", "#ffd200"), tag="🐙 西日本代表"),
    dict(kind="rank", rank=2, name="アパホテル&リゾート\n〈横浜ベイタワー〉", place="神奈川県横浜市", rooms=2311,
         say="第2位！アパホテル アンド リゾート横浜ベイタワー、2311室！1棟のホテルとしては、なんと日本最多！",
         sub="1棟のホテルとしては\nなんと日本最多！", bg=("#8e2de2", "#4a00e0"), tag="🏢 1棟で日本一"),
    dict(kind="drum",
         say="そして、栄えある第1位は……",
         sub="栄えある第1位は……", bg=("#000000", "#434343")),
    dict(kind="rank", rank=1, name="品川プリンスホテル", place="東京都品川区", rooms=3679,
         say="品川プリンスホテル！3679室！毎日ちがう部屋に泊まっても、全部屋制覇に10年かかっちゃう！",
         sub="全部屋制覇に\nなんと10年！", bg=("#f12711", "#f5af19"), tag="👑 4つのタワー"),
    dict(kind="outro",
         say="あなたはどのホテルに泊まってみたい？コメントで教えてね！",
         sub="どこに泊まってみたい？\nコメントで教えてね！", bg=("#ff5f6d", "#ffc371")),
]


# ---------- ナレーション ----------
async def tts_all():
    for i, s in enumerate(SCENES):
        mp3 = os.path.join(TMP, f"n{i}.mp3")
        if not os.path.exists(mp3):
            await edge_tts.Communicate(s["say"], VOICE, rate="+22%", pitch="+15Hz", proxy=os.environ.get("HTTPS_PROXY")).save(mp3)
        wav = os.path.join(TMP, f"n{i}.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ar", "44100", "-ac", "1", wav], check=True)
        with wave.open(wav) as w:
            s["voice_len"] = w.getnframes() / w.getframerate()


# ---------- BGM & 効果音 (自前で合成) ----------
SR = 44100


def tone(freq, dur, vol=0.2, kind="square", decay=6.0):
    t = np.arange(int(SR * dur)) / SR
    if kind == "square":
        w = np.sign(np.sin(2 * np.pi * freq * t)) * 0.6
    elif kind == "tri":
        w = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * freq * t))
    else:
        w = np.sin(2 * np.pi * freq * t)
    return w * np.exp(-decay * t) * vol


def make_bgm(total):
    bpm = 128
    beat = 60 / bpm
    out = np.zeros(int(SR * (total + 1)))
    notes = {"C": 261.6, "D": 293.7, "E": 329.6, "F": 349.2, "G": 392.0, "A": 440.0, "B": 493.9}
    prog = [("C", "E", "G"), ("A", "C", "E"), ("F", "A", "C"), ("G", "B", "D")]
    melody = "E G A G E D C D E E G A C A G E".split()
    n = int(total / beat) + 1
    for b in range(n):
        st = int(b * beat * SR)
        chord = prog[(b // 4) % 4]
        # bass
        bass = tone(notes[chord[0]] / 4, beat * 0.9, 0.10, "tri", 3)
        # kick on beat, hat on off-beat
        kick = np.sin(2 * np.pi * 60 * np.arange(int(SR * 0.15)) / SR * np.exp(-np.arange(int(SR * 0.15)) / SR * 20)) * np.exp(-np.arange(int(SR * 0.15)) / SR * 25) * 0.35
        hat = np.random.RandomState(b).uniform(-1, 1, int(SR * 0.04)) * np.exp(-np.arange(int(SR * 0.04)) / SR * 90) * 0.05
        mel = tone(notes[melody[b % len(melody)]] * 2, beat * 0.45, 0.035, "square", 8)
        for seg, off in ((bass, 0), (kick, 0), (hat, beat / 2), (mel, 0), (mel * 0.6, beat / 2)):
            s0 = st + int(off * SR)
            e = min(len(out), s0 + len(seg))
            out[s0:e] += seg[: e - s0]
    return out


def sfx_pop():
    t = np.arange(int(SR * 0.25)) / SR
    return np.sin(2 * np.pi * (500 + 1500 * t * 4) * t) * np.exp(-t * 18) * 0.35


def sfx_drumroll(dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = np.random.RandomState(1).uniform(-1, 1, n)
    mod = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 22 * t))
    return noise * mod * (0.05 + 0.25 * t / dur)


def sfx_fanfare():
    out = np.zeros(int(SR * 1.6))
    for i, (f, d) in enumerate([(523, 0.15), (659, 0.15), (784, 0.15), (1047, 0.9)]):
        st = int(sum(x[1] for x in [(523, 0.15), (659, 0.15), (784, 0.15)][:i]) * SR)
        seg = tone(f, d, 0.18, "square", 2.5) + tone(f * 1.5, d, 0.06, "tri", 2.5)
        out[st:st + len(seg)] += seg
    return out


# ---------- 描画ヘルパ ----------
_fonts = {}


def font(size):
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(FONT, size)
    return _fonts[size]


def hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


_bg_cache = {}


def gradient(c1, c2):
    key = (c1, c2)
    if key not in _bg_cache:
        a, b = np.array(hex2rgb(c1), float), np.array(hex2rgb(c2), float)
        y = np.linspace(0, 1, H)[:, None, None]
        x = np.linspace(0, 1, W)[None, :, None]
        tt = np.clip(0.7 * y + 0.3 * x, 0, 1)
        arr = (a * (1 - tt) + b * tt).astype(np.uint8)
        _bg_cache[key] = Image.fromarray(np.broadcast_to(arr, (H, W, 3)).copy())
    return _bg_cache[key].copy()


def ease_out_back(x):
    x = min(max(x, 0), 1)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def ease_out(x):
    x = min(max(x, 0), 1)
    return 1 - (1 - x) ** 3


def text_c(d, xy, s, size, fill="white", stroke=6, stroke_fill=(30, 30, 30), spacing=14):
    d.multiline_text(xy, s, font=font(size), fill=fill, anchor="mm", align="center",
                     stroke_width=stroke, stroke_fill=stroke_fill, spacing=spacing)


def fit_size(s, max_w, start):
    size = start
    while size > 30:
        w = max(font(size).getlength(line) for line in s.split("\n"))
        if w <= max_w:
            return size
        size -= 4
    return size


def draw_confetti(d, t, seed, n=60):
    rs = np.random.RandomState(seed)
    cols = [(255, 255, 255), (255, 230, 80), (255, 120, 160), (120, 220, 255), (150, 255, 150)]
    for i in range(n):
        x0 = rs.uniform(0, W)
        sp = rs.uniform(250, 600)
        ph = rs.uniform(0, H)
        y = (ph + t * sp) % (H + 100) - 50
        x = x0 + 40 * math.sin(t * 3 + i)
        r = rs.uniform(8, 18)
        c = cols[i % len(cols)]
        if i % 2:
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        else:
            d.rectangle([x - r, y - r / 2, x + r, y + r / 2], fill=c)


def draw_building(d, cx, base_y, rooms, t, max_rooms=3679):
    """部屋数に比例したビル。窓が下から順に点灯していく。"""
    floors = int(6 + 20 * rooms / max_rooms)
    cols = 6
    fw, fh = 320, 11
    top = base_y - floors * fh
    d.rounded_rectangle([cx - fw / 2 - 12, top - 20, cx + fw / 2 + 12, base_y], 14, fill=(255, 255, 255, 235))
    lit = int(floors * cols * ease_out(t / 1.6))
    k = 0
    for f in range(floors):
        y = base_y - (f + 1) * fh + 2
        for c in range(cols):
            x = cx - fw / 2 + 8 + c * (fw - 16) / cols
            on = k < lit
            d.rectangle([x + 4, y, x + (fw - 16) / cols - 6, y + fh - 5],
                        fill=(255, 205, 60) if on else (120, 130, 150))  # noqa
            k += 1


def render_scene(s, t, dur):
    img = gradient(*s["bg"])
    d = ImageDraw.Draw(img, "RGBA")
    kind = s["kind"]

    # 背景の流れる丸模様
    for i in range(7):
        x = (i * 190 + t * 60) % (W + 300) - 150
        y = 260 + (i * 337) % (H - 500)
        r = 90 + (i % 3) * 40
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 28))

    # ヘッダー
    d.rounded_rectangle([60, 80, W - 60, 220], 40, fill=(0, 0, 0, 90))
    text_c(d, (W / 2, 150), "日本の大規模ホテル 客室数TOP5", 54, stroke=0)

    if kind == "intro":
        sc = ease_out_back(t / 0.6)
        size = max(1, int(150 * sc))
        text_c(d, (W / 2, 620), "でっかい\nホテル", size, stroke=10, spacing=20)
        text_c(d, (W / 2, 960), "客室数ランキング", int(96 * ease_out_back((t - 0.3) / 0.6)) or 1, fill=(255, 245, 120), stroke=8)
        for i in range(3):
            bt = t - 0.6 - i * 0.2
            if bt > 0:
                draw_building(d, 220 + i * 320, 1520, [1700, 3679, 2300][i], bt * 2)
    elif kind == "drum":
        shake = 10 * math.sin(t * 60) * min(t / dur, 1)
        text_c(d, (W / 2 + shake, 700), "第1位は…", 150, fill=(255, 215, 0), stroke=10)
        text_c(d, (W / 2, 1100), "？", int(300 + 40 * math.sin(t * 12)), stroke=12)
    elif kind == "outro":
        draw_confetti(d, t, 7, 40)
        text_c(d, (W / 2, 640), "どこに\n泊まりたい？", int(130 * ease_out_back(t / 0.6)) or 1, stroke=10, spacing=20)
        lines = ["1位 品川プリンス 3,679室", "2位 横浜ベイタワー 2,311室", "3位 なんば駅前タワー 2,055室",
                 "4位 東京ベイ幕張 2,007室", "5位 羽田空港 1,717室"]
        for i, ln in enumerate(lines):
            a = ease_out((t - 0.4 - i * 0.12) / 0.4)
            if a > 0:
                y = 960 + i * 92
                d.rounded_rectangle([140 - (1 - a) * 200, y - 38, W - 140, y + 38], 20, fill=(255, 255, 255, int(200 * a)))
                d.text((W / 2, y), ln, font=font(48), fill=(60, 30, 30), anchor="mm")
    else:  # rank
        rank = s["rank"]
        if rank == 1:
            draw_confetti(d, t, 3, 70)
        # 順位バッジ
        sc = ease_out_back(t / 0.5)
        r = 170 * sc
        cx, cy = W / 2, 470
        medal = {1: (255, 205, 40), 2: (215, 220, 230), 3: (220, 140, 70)}.get(rank, (255, 255, 255))
        if r > 2:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=medal + (255,), outline=(40, 40, 40), width=8)
            d.text((cx, cy - 8), f"{rank}", font=font(max(1, int(200 * sc))), fill=(40, 40, 40), anchor="mm")
            d.text((cx, cy + 105 * sc), "位", font=font(max(1, int(56 * sc))), fill=(40, 40, 40), anchor="mm")
        if rank == 1 and t > 0.3:
            text_c(d, (cx, cy - 230), "👑".replace("👑", "★ ★ ★"), 70, fill=(255, 230, 80), stroke=6)
        # ホテル名
        a = ease_out((t - 0.35) / 0.5)
        if a > 0:
            size = fit_size(s["name"], W - 140, 92)
            text_c(d, (W / 2 + (1 - a) * 600, 800), s["name"], size, stroke=8)
            text_c(d, (W / 2, 950), "📍".replace("📍", "") + s["place"], 46, fill=(255, 255, 255), stroke=5)
        # 客室数カウントアップ
        ct = ease_out((t - 0.6) / 1.4)
        if t > 0.6:
            n = int(s["rooms"] * ct)
            pulse = 1 + 0.08 * max(0, 1 - abs(t - 2.1) * 4)
            text_c(d, (W / 2, 1100), f"{n:,}室", int(150 * pulse), fill=(255, 245, 120), stroke=10)
        # タグ
        if t > 1.6:
            tag = s["tag"].split(" ", 1)[1]
            tw = font(52).getlength(tag) + 80
            a2 = ease_out_back((t - 1.6) / 0.4)
            d.rounded_rectangle([W / 2 - tw / 2 * a2, 1200, W / 2 + tw / 2 * a2, 1290], 45, fill=(255, 255, 255, 230))
            if a2 > 0.6:
                d.text((W / 2, 1245), tag, font=font(52), fill=(220, 40, 80), anchor="mm")
        # ビル
        draw_building(d, W / 2, 1605, s["rooms"], t - 0.6)
        # 客室数バー (1位比)
        bw = (W - 200) * s["rooms"] / 3679 * ease_out((t - 0.6) / 1.4)
        d.rounded_rectangle([100, 1625, W - 100, 1655], 15, fill=(0, 0, 0, 80))
        if bw > 30:
            d.rounded_rectangle([100, 1625, 100 + bw, 1655], 15, fill=(255, 245, 120))

    # 字幕
    sub = s["sub"]
    d.rounded_rectangle([50, 1690, W - 50, 1870], 30, fill=(0, 0, 0, 150))
    text_c(d, (W / 2, 1780), sub, fit_size(sub, W - 160, 60), stroke=0, spacing=12)
    if kind == "outro":
        d.text((W / 2, 1895), "出典: Wikipedia「日本の大規模ホテル一覧」(2026年1月時点)", font=font(26), fill=(255, 255, 255), anchor="mm")
    return img


def main():
    asyncio.run(tts_all())
    pad = {"intro": 0.4, "rank": 0.35, "drum": 0.7, "outro": 1.2}
    t0 = 0.0
    for s in SCENES:
        s["start"] = t0
        s["dur"] = s["voice_len"] + pad[s["kind"]]
        t0 += s["dur"]
    total = t0
    print(f"total {total:.1f}s")

    # 音声ミックス
    mix = make_bgm(total)[: int(SR * total) + SR] * 0.55
    mix = mix[: int(SR * total)]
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
            add(sfx_drumroll(s["dur"]), s["start"])
            # ドラムロール中はBGMを下げる
            st, e = int(s["start"] * SR), int((s["start"] + s["dur"]) * SR)
            mix[st:e] *= 0.35
        if s.get("rank") == 1:
            add(sfx_fanfare(), s["start"], 1.0)
        add(v, s["start"] + 0.25, 1.6)
    # フェードアウト
    fo = int(SR * 1.2)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)
    audio = os.path.join(TMP, "mix.wav")
    with wave.open(audio, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    out = os.path.join(OUT, "hotel_ranking_short.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio,
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    nframes = int(total * FPS)
    si = 0
    for f in range(nframes):
        t = f / FPS
        while si + 1 < len(SCENES) and t >= SCENES[si + 1]["start"]:
            si += 1
        s = SCENES[si]
        ff.stdin.write(render_scene(s, t - s["start"], s["dur"]).tobytes())
    ff.stdin.close()
    ff.wait()
    # 確認用サムネ
    for i, s in enumerate(SCENES):
        render_scene(s, min(2.6, s["dur"] - 0.1), s["dur"]).save(os.path.join(TMP, f"preview{i}.png"))
    print(out)


if __name__ == "__main__":
    main()
