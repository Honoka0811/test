"""投稿用の一式を upload/ に書き出す: 動画、字幕(SRT)、サムネイル、説明文などのメタデータ。

  python export_upload.py     # render.py all の後に実行
"""
import json
import os
import shutil
import subprocess

from PIL import Image, ImageDraw

import content
import render as R

ROOT = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(ROOT, "upload")


def ts(t, srt=False):
    if srt:
        ms = int(round(t * 1000))
        return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)
    return "%d:%02d" % (int(t) // 60, int(t) % 60)


def write_srt(sc, path):
    rows, n = [], 1
    for seg in sc["segs"]:
        for ln in seg["lines"]:
            rows.append(f"{n}\n{ts(ln['start'], True)} --> {ts(ln['end'], True)}\n{ln['line']['t']}\n")
            n += 1
    open(path, "w", encoding="utf-8").write("\n".join(rows))


def thumbnail(v, photos, path):
    recs = [photos["schools"][k][0] for k in v["intro_photos"][:4]]
    img = R.make_bg(os.path.join(ROOT, recs[0]["file"]), dark=0.34)
    R.put(img, R.header_layer(v), 44, 70)
    top = R.text_img(v["title_top"], R.font(R.F_BLACK, 86), R.WHITE, stroke=8, stroke_fill=R.NAVY, shadow=6)
    R.put_c(img, top, R.W / 2, 180)
    big = R.gradient_text(v["title_main"], R.font(R.F_NUM, 250), (255, 236, 150), R.GOLD2, stroke=10)
    R.put_c(img, big, R.W / 2, 262)
    st = R.text_img(v["title_sub"], R.fit(R.F_BLACK, v["title_sub"], 860, 64, 36), R.NAVY)
    pill = R.rrect((st.size[0] + 72, 104), 52, R.GOLD + (255,))
    pill.alpha_composite(st, (36, (104 - st.size[1]) // 2))
    R.put_c(img, pill, R.W / 2, 262 + big.size[1] - 6)
    gy = 262 + big.size[1] + 130
    cw, ch, gap = 484, 330, 24
    for i, rec in enumerate(recs):
        src = Image.open(os.path.join(ROOT, rec["file"])).convert("RGB")
        s = max(cw / src.size[0], ch / src.size[1])
        src = src.resize((int(src.size[0] * s) + 1, int(src.size[1] * s) + 1), Image.LANCZOS)
        l, t = (src.size[0] - cw) // 2, (src.size[1] - ch) // 2
        tile = src.crop((l, t, l + cw, t + ch))
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], 30, fill=255)
        x, y = 44 + (i % 2) * (cw + gap), gy + (i // 2) * (ch + gap)
        img.paste(tile, (x, y), mask)
        ImageDraw.Draw(img).rounded_rectangle([x, y, x + cw - 1, y + ch - 1], 30, outline=(255, 255, 255, 235), width=5)
    hy = gy + 2 * ch + gap + 50
    for k, line in enumerate(v["thumb_hook"]):
        f = R.fit(R.F_BLACK, line, 1000, 112, 60)
        h = R.text_img(line, f, R.GOLD if k == 0 else R.WHITE, stroke=12, stroke_fill=R.NAVY, shadow=7)
        R.put_c(img, h, R.W / 2, hy + k * 142)
    img.convert("RGB").save(path, quality=90)


def credit_lines(sc_video, photos):
    seen, out = set(), []
    recs = []
    for s in sc_video["schools"]:
        recs += photos["schools"][s["key"]]
        for ln in s["lines"]:
            recs += [photos["people"][k] for k in ln["people"]]
    for r in recs:
        c = R.credit_text(r)
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def main():
    os.makedirs(UP, exist_ok=True)
    photos = json.load(open(os.path.join(ROOT, "assets", "photos.json")))
    md = ["# アップロード用メタデータ(YouTube ショート / TikTok / Instagram リール 共通)", ""]
    for v in content.VIDEOS:
        sc = R.build_scene(v)
        name = f"us-college-ranking-2027-{v['id']}"
        src = os.path.join(ROOT, "out", name + ".mp4")
        shutil.copy2(src, os.path.join(UP, name + ".mp4"))
        write_srt(sc, os.path.join(UP, name + ".srt"))
        thumbnail(v, photos, os.path.join(UP, name + "-thumbnail.jpg"))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                                   capture_output=True, text=True).stdout)
        chapters = []
        for seg in sc["segs"]:
            if seg["key"] == "intro":
                chapters.append("0:00 ランキングの前提")
            elif seg["key"] == "outro":
                chapters.append(f"{ts(seg['start'])} まとめ")
            else:
                s = seg["school"]
                chapters.append(f"{ts(seg['start'])} {s['rank']}位 {s['ja']}")
        creds = " / ".join(credit_lines(v, photos))
        desc = "\n".join([
            v["summary"], "", "▼内容", *chapters, "",
            "▼出典", "・U.S. News & World Report「Best Colleges 2027」(2026年9月発表)",
            "・順位は指標と配点で変わるため、あくまで一つの目安です", "",
            "▼クレジット", "ナレーション: VOICEVOX:四国めたん", "BGM: 自作(権利フリー)",
            "写真: Wikimedia Commons より(作者 / ライセンス)", creds, "", v["hashtags"]])
        md += [f"## {v['title_sub']}", "", "### ファイル", "", "| 用途 | ファイル |", "|---|---|",
               f"| 動画本体 | `{name}.mp4`(1080×1920・30fps・{ts(dur)}・H.264 + AAC ステレオ・-14 LUFS) |",
               f"| 字幕(任意) | `{name}.srt`(動画には字幕を焼き込み済み。YouTube の字幕欄に入れると検索に効く) |",
               f"| サムネイル(任意) | `{name}-thumbnail.jpg`(ショートはスマホアプリからのみ設定可) |", "",
               "### タイトル案(100文字以内)", "", *[f"{i + 1}. {t}" for i, t in enumerate(v["titles"])], "",
               f"### 説明文({len(desc)}文字 / 上限5000文字)", "", "```", desc, "```", "",
               "### タグ(カンマ区切り、500文字以内)", "", "```", v["tags"], "```", ""]
        print(name, "desc chars:", len(desc), "max title:", max(len(t) for t in v["titles"]), "tags:", len(v["tags"]))
    md += ["## 設定(2本共通)", "",
           "- カテゴリ: 教育", "- 言語: 日本語", "- 視聴者: 子ども向けではない",
           "- 公開設定: まず「限定公開」で再生確認 → 問題なければ「公開」", "",
           "## 投稿前チェックリスト", "",
           "- [ ] スマホで実際に再生し、声の聞き取りやすさ・BGMとのバランス・固有名詞の読みを確認",
           "- [ ] 画面下部と右端(ショートのUIが重なる領域)で字幕や出身者カードが隠れていないか確認",
           "- [ ] 説明文に「VOICEVOX:四国めたん」のクレジットが入っている(VOICEVOX・キャラクター利用規約)",
           "- [ ] 説明文に写真のクレジットが入っている(CC BY / CC BY-SA の写真を含むため)",
           "- [ ] 2本を相互に関連動画として設定する(それぞれの最後で、もう一方を案内しています)", "",
           "## 他プラットフォーム", "",
           "- YouTube ショート / TikTok / Instagram リール: 3分以内なのでそのまま投稿可",
           "- X(Twitter): 通常アカウントの上限(2分20秒)を超えるため、そのままでは投稿不可", ""]
    open(os.path.join(UP, "metadata.md"), "w", encoding="utf-8").write("\n".join(md))


if __name__ == "__main__":
    main()
