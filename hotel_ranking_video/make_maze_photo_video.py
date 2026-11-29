"""迷子になりそうな巨大温泉ホテル TOP5（写真入り・ナレーション: VOICEVOX 四国めたん）

前提:
  - VOICEVOX ENGINE が 127.0.0.1:50021 で起動していること
  - photos/ に各ホテルの写真 (Wikimedia Commons, 自由ライセンス) と photos/credits.json
実行: python3 make_maze_photo_video.py  -> out/maze_onsen_photo_short.mp4
"""
import copy
import json
import math
import os
import subprocess
import urllib.parse
import urllib.request
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_maze_video as mm
from make_video import (W, H, FPS, SR, font, gradient, text_c, fit_size, ease_out, ease_out_back,
                        draw_confetti, make_bgm, sfx_pop, sfx_drumroll, sfx_fanfare)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = mm.OUT
TMP = os.path.join(OUT, "tmp_maze_photo")
PHOTOS = os.path.join(HERE, "photos")
os.makedirs(TMP, exist_ok=True)
CREDITS = json.load(open(os.path.join(PHOTOS, "credits.json"), encoding="utf-8"))

VV = "http://127.0.0.1:50021"
METAN = 2          # 四国めたん ノーマル
METAN_WHISPER = 37  # 四国めたん ヒソヒソ (ドラムロール用)
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# 読み上げ用テキスト(読み間違えやすい固有名詞はひらがな)
SAY = {
    "intro": "広すぎて迷子になりそう！巨大温泉ホテル、迷子度ランキング！",
    5: "第5位！げろ温泉、すいめいかん！飛騨川沿いに4つの館！湯めぐりしてたら、自分の部屋どこだっけ？",
    4: "第4位！登別温泉、だいいちたきもとかん！大浴場はなんと1500坪！お風呂の中で迷子になれちゃう！",
    3: "第3位！かしこじま、ほうしょうえん！吹き抜けに庭園や滝、まるで館内に町！迷子確定！",
    2: "第2位！べっぷ温泉、すぎのいホテル！泊まれるのは約2000人！絶景の棚湯で、帰り道を忘れそう！",
    "drum": "そして、迷子度ナンバーワンは……",
    1: "なんきかつうら温泉、ホテル浦島！岬にどーんと4つの館！洞窟風呂のぼうきどうは、名前のとおり帰るのを忘れちゃう！",
    "outro": "あなたが迷子になってみたいのはどこ？コメントで教えてね！",
}

SCENES = copy.deepcopy(mm.SCENES)
for s in SCENES:
    s["say"] = SAY[s.get("rank", s["kind"])]
    if s["kind"] == "rank":
        ph = CREDITS[str(s["rank"])]
        s["photos"] = ph if isinstance(ph, list) else [ph]


def vv_post(path, data=b""):
    req = urllib.request.Request(VV + path, data=data, method="POST", headers={"Content-Type": "application/json"})
    return _opener.open(req, timeout=300).read()


def tts_all():
    for i, s in enumerate(SCENES):
        wav = os.path.join(TMP, f"n{i}.wav")
        spk = METAN_WHISPER if s["kind"] == "drum" else METAN
        if not os.path.exists(wav):
            q = json.loads(vv_post("/audio_query?" + urllib.parse.urlencode({"text": s["say"], "speaker": spk})))
            q.update(speedScale=1.18, intonationScale=1.35, pitchScale=0.02, volumeScale=1.2,
                     prePhonemeLength=0.05, postPhonemeLength=0.1, outputSamplingRate=SR, outputStereo=False)
            open(wav, "wb").write(vv_post(f"/synthesis?speaker={spk}", json.dumps(q).encode()))
        with wave.open(wav) as w:
            s["voice_len"] = w.getnframes() / w.getframerate()


# ---------- 写真 ----------
PX0, PY0, PX1, PY1 = 50, 225, W - 50, 1010
_photo_cache = {}


def photo_base(path, focus):
    """枠より少し大きめに cover クロップした写真 (ケンバーンズ用に余白を持たせる)。"""
    if path not in _photo_cache:
        im = Image.open(os.path.join(PHOTOS, path)).convert("RGB")
        bw, bh = int((PX1 - PX0) * 1.12), int((PY1 - PY0) * 1.12)
        sc = max(bw / im.width, bh / im.height)
        im = im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1), Image.LANCZOS)
        fx = int((im.width - bw) * focus[0])
        fy = int((im.height - bh) * focus[1])
        _photo_cache[path] = im.crop((fx, fy, fx + bw, fy + bh))
    return _photo_cache[path]


_mask = None
_shadow = None
XFADE = 0.35


def photo_frame(ph, lt, seg, k):
    """1枚分のフレーム。k の偶奇でズームイン/アウトを交互に。"""
    base = photo_base(ph["file"], tuple(ph.get("focus", (0.5, 0.5))))
    fw, fh = PX1 - PX0, PY1 - PY0
    p = min(1, max(0, lt / max(seg, 0.1)))
    z = 1.0 + 0.11 * ((1 - p) if k % 2 == 0 else p)
    cw, ch = int(fw * z), int(fh * z)
    ox = (base.width - cw) // 2
    oy = (base.height - ch) // 2
    return base.crop((ox, oy, ox + cw, oy + ch)).resize((fw, fh), Image.BILINEAR)


def paste_photo(img, photos, t, dur):
    global _mask, _shadow
    fw, fh = PX1 - PX0, PY1 - PY0
    if _mask is None:
        _mask = Image.new("L", (fw, fh), 0)
        ImageDraw.Draw(_mask).rounded_rectangle([0, 0, fw - 1, fh - 1], 36, fill=255)
        sh = Image.new("RGBA", (fw + 40, fh + 40), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([20, 28, fw + 20, fh + 28], 40, fill=(0, 0, 0, 90))
        _shadow = sh.filter(ImageFilter.GaussianBlur(12))
    n = len(photos)
    seg = dur / n
    k = min(n - 1, int(t / seg))
    lt = t - k * seg
    frame = photo_frame(photos[k], lt + XFADE, seg + XFADE, k)
    if k > 0 and lt < XFADE:
        prev = photo_frame(photos[k - 1], seg + lt + XFADE, seg + XFADE, k - 1)
        frame = Image.blend(prev, frame, ease_out(lt / XFADE))
    # 出現: 下からスライド + フェード
    a = ease_out(t / 0.45)
    dy = int((1 - a) * 80)
    m = _mask if a >= 1 else _mask.point(lambda v: int(v * a))
    img.paste(_shadow, (PX0 - 20, PY0 - 20 + dy), _shadow if a >= 1 else _shadow.point(lambda v: int(v * a)))
    img.paste(frame, (PX0, PY0 + dy), m)
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([PX0, PY0 + dy, PX1, PY1 + dy], 36, outline=(255, 255, 255, int(255 * a)), width=8)
    ph = photos[k]
    # 写真キャプション (左下)
    if ph.get("caption"):
        cf = font(40)
        cw_ = cf.getlength(ph["caption"]) + 50
        d.rounded_rectangle([PX0 + 22, PY1 - 125 + dy, PX0 + 22 + cw_, PY1 - 62 + dy], 30, fill=(255, 255, 255, int(225 * a)))
        d.text((PX0 + 22 + cw_ / 2, PY1 - 93 + dy), ph["caption"], font=cf, fill=(40, 40, 60), anchor="mm")
    # 枚数ドット (右上)
    if n > 1:
        for i in range(n):
            x = PX1 - 40 - (n - 1 - i) * 34
            r = 10 if i == k else 7
            d.ellipse([x - r, PY0 + 40 - r + dy, x + r, PY0 + 40 + r + dy],
                      fill=(255, 255, 255, int((255 if i == k else 140) * a)), outline=(0, 0, 0, int(90 * a)))
    # クレジット
    cred = f"Photo: {ph['artist']} / {ph['license']} (Wikimedia Commons)"
    f = font(22)
    tw = f.getlength(cred)
    d.rounded_rectangle([PX1 - tw - 34, PY1 - 46 + dy, PX1 - 12, PY1 - 12 + dy], 12, fill=(0, 0, 0, int(150 * a)))
    d.text((PX1 - 23, PY1 - 29 + dy), cred, font=f, fill=(255, 255, 255, int(255 * a)), anchor="rm")


def render_scene(s, t, dur):
    if s["kind"] != "rank":
        img = mm.render_scene(s, t, dur)
        if s["kind"] == "outro":
            d = ImageDraw.Draw(img, "RGBA")
            d.rectangle([0, 1872, W, H], fill=(0, 0, 0, 0))
            d.text((W / 2, 1540), "ナレーション  VOICEVOX:四国めたん", font=font(34), fill="white", anchor="mm",
                   stroke_width=3, stroke_fill=(30, 30, 30))
            d.text((W / 2, 1595), "写真  Wikimedia Commons（各写真に撮影者・ライセンス表記）", font=font(28), fill="white",
                   anchor="mm", stroke_width=3, stroke_fill=(30, 30, 30))
        return img

    img = gradient(*s["bg"])
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(8):
        x = (i * 173) % W
        y = H - ((t * 90 + i * 260) % (H + 200))
        r = 60 + (i % 3) * 35
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 26))
    d.rounded_rectangle([60, 60, W - 60, 190], 40, fill=(0, 0, 0, 90))
    text_c(d, (W / 2, 125), mm.HEADER, 52, stroke=0)

    paste_photo(img, s["photos"], t, dur)
    d = ImageDraw.Draw(img, "RGBA")
    rank = s["rank"]
    if rank == 1:
        draw_confetti(d, t, 3, 60)

    # 順位バッジ (写真の左上に重ねる)
    sc = ease_out_back((t - 0.2) / 0.5)
    r = 105 * sc
    cx, cy = 165, 300
    medal = {1: (255, 205, 40), 2: (215, 220, 230), 3: (220, 140, 70)}.get(rank, (255, 255, 255))
    if r > 2:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=medal + (255,), outline=(40, 40, 40), width=7)
        d.text((cx, cy - 10), f"{rank}", font=font(max(1, int(130 * sc))), fill=(40, 40, 40), anchor="mm")
        d.text((cx, cy + 66 * sc), "位", font=font(max(1, int(38 * sc))), fill=(40, 40, 40), anchor="mm")
    if rank == 1 and t > 0.5:
        text_c(d, (cx, cy + 135), "★★★", 46, fill=(255, 230, 80), stroke=5)

    a = ease_out((t - 0.35) / 0.5)
    if a > 0:
        name = s["name"].replace("\n", " ")
        size = fit_size(name, W - 100, 92)
        text_c(d, (W / 2 + (1 - a) * 600, 1085), name, size, stroke=8)
        text_c(d, (W / 2, 1170), s["place"], 42, stroke=5)
    if t > 0.6:
        pulse = 1 + 0.08 * max(0, 1 - abs(t - 2.0) * 4)
        if s.get("stat"):
            num, unit = s["stat"]
            n = int(num * ease_out((t - 0.6) / 1.2))
            txt = f"{s.get('stat_prefix', '')}{n:,}{unit}"
        else:
            txt = s["big_text"]
        text_c(d, (W / 2, 1290), txt, int(fit_size(txt, W - 160, 130) * pulse), fill=(255, 245, 120), stroke=10)
        text_c(d, (W / 2, 1395), s["stat_label"], 40, stroke=5)
    if t > 1.4:
        tag = s["tag"]
        tw = font(48).getlength(tag) + 80
        a2 = ease_out_back((t - 1.4) / 0.4)
        d.rounded_rectangle([W / 2 - tw / 2 * a2, 1445, W / 2 + tw / 2 * a2, 1525], 40, fill=(255, 255, 255, 235))
        if a2 > 0.6:
            d.text((W / 2, 1485), tag, font=font(48), fill=(220, 40, 80), anchor="mm")
    # 迷子度メーター
    d.text((100, 1610), "迷子度", font=font(36), fill="white", anchor="lm", stroke_width=3, stroke_fill=(30, 30, 30))
    bx0, bx1 = 240, W - 100
    d.rounded_rectangle([bx0, 1594, bx1, 1626], 16, fill=(0, 0, 0, 80))
    bw = (bx1 - bx0) * s["meter"] * ease_out((t - 0.6) / 1.4)
    if bw > 32:
        d.rounded_rectangle([bx0, 1594, bx0 + bw, 1626], 16, fill=(255, 245, 120) if rank > 1 else (255, 80, 80))
    if rank == 1 and t > 2.0:
        text_c(d, (bx1 - 60, 1610), "MAX!", 34, fill="white", stroke=4, stroke_fill=(200, 30, 30))

    sub = s["sub"]
    d.rounded_rectangle([50, 1690, W - 50, 1870], 30, fill=(0, 0, 0, 150))
    text_c(d, (W / 2, 1780), sub, fit_size(sub, W - 160, 60), stroke=0, spacing=12)
    return img


def main():
    tts_all()
    pad = {"intro": 0.3, "rank": 0.3, "drum": 0.6, "outro": 1.6}
    t0 = 0.0
    for s in SCENES:
        s["start"] = t0
        s["dur"] = s["voice_len"] + pad[s["kind"]]
        t0 += s["dur"]
    total = t0
    print(f"total {total:.1f}s")

    np.random.seed(0)
    mix = make_bgm(total)[: int(SR * total)] * 0.5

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
        add(v, s["start"] + 0.25, 1.5)
    fo = int(SR * 1.2)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.95), -1, 1)
    audio = os.path.join(TMP, "mix.wav")
    with wave.open(audio, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    out = os.path.join(OUT, "maze_onsen_photo_short.mp4")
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
        ff.stdin.write(render_scene(s, t - s["start"], s["dur"]).convert("RGB").tobytes())
    ff.stdin.close()
    ff.wait()
    for i, s in enumerate(SCENES):
        render_scene(s, min(2.6, s["dur"] - 0.1), s["dur"]).convert("RGB").save(os.path.join(TMP, f"preview{i}.png"))
    print(out)


if __name__ == "__main__":
    main()
