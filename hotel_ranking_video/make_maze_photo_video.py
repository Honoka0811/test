"""迷子になりそうな巨大温泉ホテル TOP5（写真入り・ナレーション: VOICEVOX 四国めたん）

ナレーションのフレーズごとに、その内容に合う写真へ切り替わる。

前提:
  - VOICEVOX ENGINE が 127.0.0.1:50021 で起動していること
  - photos/ に各ホテルの写真 (Wikimedia Commons, 自由ライセンス) と photos/credits.json
実行: python3 make_maze_photo_video.py  -> out/maze_onsen_photo_short.mp4

事実関係の確認元 (2026-11-30 時点):
  水明館: 公式サイト (4館 / 大浴場3か所)      第一滝本館: 公式サイト (1500坪 / 35浴槽 / 地獄谷が目の前)
  賢島宝生苑: 公式サイト (滝が流れる三層吹き抜けのアトリウム和風庭園 / 英虞湾)
  杉乃井ホテル: トラベルボイス 2025-01-23・Walkerplus (虹館・宙館・星館 全791室 / 棚湯は5段)
  ホテル浦島: トラベルボイス 2026-08-28・PR TIMES (4館 / エスカレーター高低差77m)
"""
import copy
import hashlib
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
METAN = 2           # 四国めたん ノーマル
METAN_WHISPER = 37  # 四国めたん ヒソヒソ (ドラムロール用)
VPARAMS = dict(speedScale=1.25, intonationScale=1.35, pitchScale=0.02, volumeScale=1.2,
               prePhonemeLength=0.05, postPhonemeLength=0.1, outputSamplingRate=SR, outputStereo=False)
VOICE_AT = 0.2    # シーン開始から声が出るまで
UNIT_GAP = 0.06   # フレーズ間の無音
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# ナレーション: (読み上げテキスト, 字幕, そのフレーズで見せる写真の番号リスト)
#  - 読み上げテキストは VOICEVOX の読み (audio_query の kana) を確認して表記を選んでいる
#    例: 「忘帰洞」は漢字だと誤読するのでひらがな、「4つの館」は「よっつのやかた」
#  - 写真が複数あるフレーズは、読点「、」の位置で切り替える
NARR = {
    "intro": [("広すぎて迷子になりそう！巨大温泉ホテル、迷子度ランキング！", "広すぎて迷子になりそう！\n巨大温泉ホテル", None)],
    5: [("第5位！下呂温泉、水明館！", "第5位\n下呂温泉 水明館", [0]),
        ("飛騨川沿いに、よっつのやかた！", "飛騨川沿いに\n4つの館！", [1]),
        ("大浴場は3か所！", "大浴場は3か所！", [2]),
        ("湯めぐりしてたら、自分の部屋どこだっけ？", "湯めぐりしてたら\n自分の部屋どこだっけ？", [3, 4])],
    4: [("第4位！登別温泉、第一滝本館！", "第4位\n登別温泉 第一滝本館", [0]),
        ("地獄谷が目の前！", "地獄谷が目の前！", [1]),
        ("大浴場はなんと1500坪！お風呂の中で迷子になれちゃう！", "大浴場はなんと1500坪！\nお風呂の中で迷子になれちゃう！", [2])],
    3: [("第3位！かしこじま、ほうしょうえん！", "第3位\n賢島宝生苑", [0]),
        ("英虞湾を望む巨大な宿！", "英虞湾を望む\n巨大な宿！", [1]),
        ("中に入ると、滝が流れる吹き抜けの庭園！まるで町で、迷子確定！", "中に入ると 滝が流れる吹き抜けの庭園！\nまるで町で迷子確定！", [2])],
    2: [("第2位！別府温泉、杉乃井ホテル！", "第2位\n別府温泉 杉乃井ホテル", [0]),
        ("大リニューアルで、みっつのやかたに791室！", "大リニューアルで\n3つの館に791室！", None),
        ("別府湾を見わたす絶景の棚湯で、帰り道を忘れそう！", "別府湾を見わたす絶景の棚湯で\n帰り道を忘れそう！", [1])],
    "drum": [("そして、迷子度ナンバーワンは……", "迷子度ナンバーワンは……", None)],
    1: [("なんきかつうら温泉、ホテル浦島！", "南紀勝浦温泉\nホテル浦島！", [0]),
        ("岬にどーんと、よっつのやかた！", "岬にどーんと\n4つの館！", [1]),
        ("山の上のやかたへは、高低差77メートルのエスカレーター！", "山の上の館へは\n高低差77mのエスカレーター！", [2]),
        ("洞窟風呂のぼうきどうは、名前のとおり、帰ることを忘れちゃう！", "洞窟風呂「忘帰洞」は 名前のとおり\n帰ることを忘れちゃう！", [3, 4, 5])],
    "outro": [("迷子になってみたいのはどこ？コメントで教えてね！", "迷子になってみたいのは？\nコメントで教えてね！", None)],
}

# 画面の数字・ラベル (make_maze_video の内容を、確認した最新情報で上書き)
OVERRIDE = {
    3: dict(stat_label="滝が流れる吹き抜けの和風庭園"),
    2: dict(stat=(791, "室"), stat_prefix="", stat_label="虹館・宙館・星館の3棟", tag="棚湯は5段の湯船"),
    1: dict(tag="エスカレーターは高低差77m"),
}

SCENES = copy.deepcopy(mm.SCENES)
for s in SCENES:
    s["key"] = s.get("rank", s["kind"])
    if s["kind"] == "rank":
        s.update(OVERRIDE.get(s["rank"], {}))
        s["photos"] = CREDITS[str(s["rank"])]


def vv_post(path, data=b""):
    req = urllib.request.Request(VV + path, data=data, method="POST", headers={"Content-Type": "application/json"})
    return _opener.open(req, timeout=300).read()


def synth_unit(text, spk):
    """1フレーズを合成。戻り値: (波形, 読点ごとの切れ目位置[0-1], 読み)。結果はキャッシュ。"""
    key = hashlib.md5(json.dumps([text, spk, VPARAMS], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    wav, js = os.path.join(TMP, f"u_{key}.wav"), os.path.join(TMP, f"u_{key}.json")
    if not (os.path.exists(wav) and os.path.exists(js)):
        q = json.loads(vv_post("/audio_query?" + urllib.parse.urlencode({"text": text, "speaker": spk})))
        q.update(VPARAMS)
        cum, cuts = q["prePhonemeLength"], []
        for ap in q["accent_phrases"]:
            for m in ap["moras"]:
                cum += (m.get("consonant_length") or 0) + m["vowel_length"]
            if ap.get("pause_mora"):
                cum += ap["pause_mora"]["vowel_length"]
                cuts.append(cum)
        total = cum + q["postPhonemeLength"]
        open(wav, "wb").write(vv_post(f"/synthesis?speaker={spk}", json.dumps(q).encode()))
        json.dump(dict(text=text, kana=q["kana"], cuts=[c / total for c in cuts]), open(js, "w"), ensure_ascii=False)
    meta = json.load(open(js))
    with wave.open(wav) as w:
        v = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768.0
    return v, meta["cuts"], meta["kana"]


def tts_all():
    for s in SCENES:
        spk = METAN_WHISPER if s["kind"] == "drum" else METAN
        t, parts, s["units"], s["cues"] = VOICE_AT, [], [], []
        for say, show, photos in NARR[s["key"]]:
            v, cuts, kana = synth_unit(say, spk)
            L = len(v) / SR
            s["units"].append(dict(t0=t, show=show, kana=kana))
            if photos:
                n = len(photos)
                fr = [0.0] + (cuts[:n - 1] if len(cuts) >= n - 1 else [i / n for i in range(1, n)])
                for p, f in zip(photos, fr):
                    s["cues"].append((max(0.0, t + f * L - 0.12), p))
            parts += [v, np.zeros(int(UNIT_GAP * SR))]
            t += L + UNIT_GAP
        if s["cues"]:
            s["cues"][0] = (0.0, s["cues"][0][1])
        s["voice"] = np.concatenate(parts[:-1])
        s["voice_len"] = len(s["voice"]) / SR


def current_unit(s, t):
    cur = s["units"][0]
    for u in s["units"]:
        if t >= u["t0"] - 0.1:
            cur = u
    return cur


# ---------- 写真 ----------
PX0, PY0, PX1, PY1 = 50, 225, W - 50, 1010
_photo_cache = {}


def photo_base(path, focus):
    """枠より少し大きめに cover クロップした写真 (ゆっくりズーム用に余白を持たせる)。"""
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
XFADE = 0.3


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


def paste_photo(img, s, t, dur):
    """s["cues"] = [(開始秒, 写真番号), ...] に従って写真を切り替える。"""
    global _mask, _shadow
    photos, cues = s["photos"], s["cues"]
    fw, fh = PX1 - PX0, PY1 - PY0
    if _mask is None:
        _mask = Image.new("L", (fw, fh), 0)
        ImageDraw.Draw(_mask).rounded_rectangle([0, 0, fw - 1, fh - 1], 36, fill=255)
        sh = Image.new("RGBA", (fw + 40, fh + 40), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([20, 28, fw + 20, fh + 28], 40, fill=(0, 0, 0, 90))
        _shadow = sh.filter(ImageFilter.GaussianBlur(12))
    k = max(i for i, (ct, _) in enumerate(cues) if t >= ct)
    seg_of = lambda i: (cues[i + 1][0] if i + 1 < len(cues) else dur) - cues[i][0]
    lt = t - cues[k][0]
    frame = photo_frame(photos[cues[k][1]], lt, seg_of(k) + XFADE, k)
    if k > 0 and lt < XFADE:
        prev = photo_frame(photos[cues[k - 1][1]], seg_of(k - 1) + lt, seg_of(k - 1) + XFADE, k - 1)
        frame = Image.blend(prev, frame, ease_out(lt / XFADE))
    # 出現: 下からスライド + フェード
    a = ease_out(t / 0.45)
    dy = int((1 - a) * 80)
    m = _mask if a >= 1 else _mask.point(lambda v: int(v * a))
    img.paste(_shadow, (PX0 - 20, PY0 - 20 + dy), _shadow if a >= 1 else _shadow.point(lambda v: int(v * a)))
    img.paste(frame, (PX0, PY0 + dy), m)
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([PX0, PY0 + dy, PX1, PY1 + dy], 36, outline=(255, 255, 255, int(255 * a)), width=8)
    ph = photos[cues[k][1]]
    # 写真キャプション (左下、撮影年つき)
    if ph.get("caption"):
        size = 40
        while size > 26 and font(size).getlength(ph["caption"]) + 50 > fw - 44:
            size -= 2
        cf = font(size)
        cw_ = cf.getlength(ph["caption"]) + 50
        d.rounded_rectangle([PX0 + 22, PY1 - 125 + dy, PX0 + 22 + cw_, PY1 - 62 + dy], 30, fill=(255, 255, 255, int(230 * a)))
        d.text((PX0 + 22 + cw_ / 2, PY1 - 93 + dy), ph["caption"], font=cf, fill=(40, 40, 60), anchor="mm")
    # 枚数ドット (右上)
    n = len(cues)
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
    sub = current_unit(s, t)["show"]
    if s["kind"] != "rank":
        s["sub"] = sub
        img = mm.render_scene(s, t, dur)
        if s["kind"] == "outro":
            d = ImageDraw.Draw(img, "RGBA")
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

    paste_photo(img, s, t, dur)
    d = ImageDraw.Draw(img, "RGBA")
    rank = s["rank"]
    if rank == 1:
        draw_confetti(d, t, 3, 45)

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

    # 字幕 (いま読んでいるフレーズ)
    d.rounded_rectangle([50, 1690, W - 50, 1870], 30, fill=(0, 0, 0, 150))
    text_c(d, (W / 2, 1780), sub, fit_size(sub, W - 160, 60), stroke=0, spacing=12)
    return img


def main():
    tts_all()
    pad = {"intro": 0.25, "rank": 0.25, "drum": 0.5, "outro": 1.3}
    t0 = 0.0
    for s in SCENES:
        s["start"] = t0
        s["dur"] = VOICE_AT + s["voice_len"] + pad[s["kind"]]
        t0 += s["dur"]
    total = t0
    print(f"total {total:.1f}s")
    for s in SCENES:
        print(f'[{s["start"]:5.1f}s] {s["key"]}: ' + " / ".join(u["kana"] for u in s["units"]))

    np.random.seed(0)
    mix = make_bgm(total)[: int(SR * total)] * 0.5

    def add(seg, at, gain=1.0):
        st = int(at * SR)
        e = min(len(mix), st + len(seg))
        if e > st:
            mix[st:e] += seg[: e - st] * gain
    for s in SCENES:
        add(sfx_pop(), s["start"])
        if s["kind"] == "drum":
            st, e = int(s["start"] * SR), int((s["start"] + s["dur"]) * SR)
            mix[st:e] *= 0.35
            add(sfx_drumroll(s["dur"]), s["start"])
        if s.get("rank") == 1:
            add(sfx_fanfare(), s["start"])
        add(s["voice"], s["start"] + VOICE_AT, 1.5)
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
                           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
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

    # 確認用: 写真が切り替わるたびに1枚ずつ静止画を書き出す
    shots = []
    for s in SCENES:
        times = [c[0] for c in s["cues"]] if s["cues"] else [0.0]
        for i, ct in enumerate(times):
            nxt = times[i + 1] if i + 1 < len(times) else s["dur"]
            shots.append(render_scene(s, min(ct + max(0.9, (nxt - ct) * 0.6), s["dur"] - 0.05), s["dur"]).convert("RGB"))
    cols = 6
    sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(shots) / cols)), "white")
    for i, im in enumerate(shots):
        sheet.paste(im.resize((270, 480)), ((i % cols) * 270, (i // cols) * 480))
    sheet.save(os.path.join(TMP, "sheet.png"))
    for i, im in enumerate(shots):
        im.save(os.path.join(TMP, f"shot{i:02d}.png"))
    print(out)


if __name__ == "__main__":
    main()
