"""使用写真のクレジット一覧 CREDITS.md を作る: python credits.py"""
import json
import os

import content
from render import clean_author

ROOT = os.path.dirname(os.path.abspath(__file__))
photos = json.load(open(os.path.join(ROOT, "assets", "photos.json")))
out = ["# クレジット", "",
       "## 音声", "", "- VOICEVOX:四国めたん(https://voicevox.hiroshiba.jp/ )", "",
       "## BGM・効果音", "", "- 本リポジトリの `bgm.py` で作成したオリジナル曲(音源: FluidR3_GM サウンドフォント)", "",
       "## 出典", "", "- 順位: U.S. News & World Report「Best Colleges 2027」(2026年9月発表)", "",
       "## 写真(Wikimedia Commons)", "",
       "各写真は動画内にも作者とライセンスを表示しています。", ""]
for v in content.VIDEOS:
    out += [f"### {v['title_sub']}", "", "| 大学 / 人物 | 作者 | ライセンス | ファイル |", "|---|---|---|---|"]
    for s in sorted(v["schools"], key=lambda s: s["rank"]):
        for r in photos["schools"][s["key"]]:
            out.append(f"| {s['ja']} | {clean_author(r.get('author'))} | {r.get('license')} | [{r['name']}]({r['page']}) |")
        seen = []
        for ln in s["lines"]:
            for k in ln["people"]:
                if k in seen:
                    continue
                seen.append(k)
                r = photos["people"][k]
                out.append(f"| {content.P[k][0]}({s['ja']}) | {clean_author(r.get('author'))} | {r.get('license')} | [{r['name']}]({r['page']}) |")
    out.append("")
open(os.path.join(ROOT, "CREDITS.md"), "w").write("\n".join(out))
print("photos:", sum(len(x) for x in photos["schools"].values()) + len(photos["people"]))
