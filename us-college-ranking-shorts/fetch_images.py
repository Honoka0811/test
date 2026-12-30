"""Wikipedia / Wikimedia Commons から写真候補と採用写真のライセンス情報を取得する。

  python fetch_images.py candidates   # 記事HTMLから候補画像を集め、確認用の一覧画像を作る
  python fetch_images.py final        # selection.py で選んだ写真を取得し、ライセンスを記録する

APIはレート制限が厳しいため、記事HTMLとファイルページHTMLを控えめな間隔で読む。
"""
import html
import json
import os
import re
import sys
import time
import urllib.parse

import requests
from PIL import Image, ImageDraw, ImageFont

import content

ROOT = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(ROOT, "assets")
UA = {"User-Agent": "CollegeRankingVideoBuilder/1.0 (one-off educational video script) python-requests"}
SESSION = requests.Session()
SESSION.headers.update(UA)
BAD_WORDS = ("logo", "seal", "coat_of_arms", "arms", "map", "icon", "flag", "signature", "wordmark",
             "shield", "crest", "locator", "diagram", "chart", "symbol", "emblem", "medal", "ribbon",
             "edit-clear", "question_book", "commons-logo", "ambox", "wikt", "stub")


def get(url, path, binary=False, pause=1.2):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return open(path, "rb").read() if binary else open(path, encoding="utf-8").read()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for attempt in range(6):
        r = SESSION.get(url, timeout=60)
        if r.status_code == 200:
            with open(path, "wb") as f:
                f.write(r.content)
            time.sleep(pause)
            return r.content if binary else r.content.decode("utf-8", "replace")
        if r.status_code in (429, 503):
            wait = int(r.headers.get("retry-after", 20)) + 5 * attempt
            print(f"  {r.status_code} -> wait {wait}s: {url[:90]}", flush=True)
            time.sleep(wait)
            continue
        print(f"  HTTP {r.status_code}: {url[:110]}", flush=True)
        return None
    return None


def article_html(title):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", title)
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title, safe="_(),.")
    return get(url, os.path.join(A, "cache", "html", safe + ".html"))


IMG_RE = re.compile(r"<img\b[^>]*>")
ATTR_RE = re.compile(r'([a-zA-Z-]+)="([^"]*)"')
SRC_RE = re.compile(r"(?:upload|thumb)\.wikimedia\.org/wikipedia/commons/(thumb/)?([0-9a-f])/([0-9a-f]{2})/([^/\"?]+)")


def parse_imgs(doc):
    out = []
    for m in IMG_RE.finditer(doc):
        attrs = dict(ATTR_RE.findall(m.group(0)))
        sm = SRC_RE.search(attrs.get("src", ""))
        if not sm:
            continue
        name = sm.group(4)
        try:
            w = int(attrs.get("data-file-width", 0))
            h = int(attrs.get("data-file-height", 0))
        except ValueError:
            continue
        out.append(dict(name=urllib.parse.unquote(name), enc=name, a=sm.group(2), ab=sm.group(3),
                        w=w, h=h, pos=m.start()))
    return out


STEPS = [250, 330, 500, 960, 1280, 1920, 3840]  # Wikimediaが配信する標準サムネイル幅


def image_url(im, width):
    """thumb.wikimedia.org の標準幅サムネイルURL(原寸を超えない最大の幅)。"""
    ok = [w for w in STEPS if w <= width and (not im["w"] or w <= im["w"])] or [STEPS[0]]
    suffix = im["enc"]
    if suffix.lower().endswith((".tif", ".tiff")):
        suffix += ".jpg"
    return (f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{im['a']}/{im['ab']}/{im['enc']}/"
            f"{ok[-1]}px-{suffix}")


def download(im, width, path):
    data = get(image_url(im, width), path, binary=True, pause=0.4)
    if data is None:
        return False
    try:
        Image.open(path).verify()
        return True
    except Exception as e:  # noqa
        print("  bad image", path, e)
        os.remove(path)
        return False


def is_photo(im):
    n = im["name"].lower()
    if not n.endswith((".jpg", ".jpeg", ".tif", ".tiff")):
        return False
    return not any(b in n for b in BAD_WORDS)


def sheet(items, path, cols=4, cell=(330, 250), title=""):
    font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 18)
    rows = (len(items) + cols - 1) // cols
    W, H = cols * cell[0], rows * cell[1] + 30
    img = Image.new("RGB", (W, H), (30, 30, 34))
    d = ImageDraw.Draw(img)
    d.text((8, 4), title, font=font, fill=(255, 220, 120))
    for i, (label, p) in enumerate(items):
        x, y = (i % cols) * cell[0], (i // cols) * cell[1] + 30
        try:
            t = Image.open(p).convert("RGB")
            t.thumbnail((cell[0] - 8, cell[1] - 30))
            img.paste(t, (x + 4, y + 26))
        except Exception:
            d.text((x + 8, y + 60), "(no image)", font=font, fill=(255, 90, 90))
        d.text((x + 6, y + 2), label, font=font, fill=(255, 255, 255))
    img.save(path, quality=80)


def cmd_candidates():
    cand = {"schools": {}, "people": {}}
    os.makedirs(os.path.join(A, "sheets"), exist_ok=True)
    for v, s in content.all_schools():
        doc = article_html(s["wiki"])
        if not doc:
            print("MISSING article", s["wiki"])
            continue
        seen, picks = set(), []
        for im in parse_imgs(doc):
            if im["name"] in seen or not is_photo(im):
                continue
            seen.add(im["name"])
            if im["w"] < 1000 or im["h"] < 600 or im["w"] < im["h"] * 1.05:
                continue  # 横長で十分大きいものだけ
            picks.append(im)
        picks = picks[:16]
        items = []
        for i, im in enumerate(picks):
            p = os.path.join(A, "cand", s["key"], f"{i:02d}.jpg")
            if download(im, 500, p):
                im["file"] = p
                items.append((f"{i} {im['w']}x{im['h']}", p))
        cand["schools"][s["key"]] = picks
        sheet(items, os.path.join(A, "sheets", f"school_{s['key']}.jpg"), title=f"{s['key']} / {s['en']}")
        print(s["key"], len(items), "candidates", flush=True)

    items = []
    for k in content.people_used():
        ja, desc, title = content.P[k]
        doc = article_html(title)
        if not doc:
            print("MISSING article", title)
            continue
        i0 = doc.find('class="infobox')
        imgs = [im for im in parse_imgs(doc[i0:] if i0 >= 0 else doc)
                if im["name"].lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff"))
                and not any(b in im["name"].lower() for b in BAD_WORDS) and im["h"] >= 300]
        if not imgs:
            print("NO portrait", k, title)
            cand["people"][k] = None
            continue
        im = imgs[0]
        p = os.path.join(A, "cand", "_people", k + ".jpg")
        if download(im, 500, p):
            im["file"] = p
            items.append((f"{k} {im['w']}x{im['h']}", p))
        cand["people"][k] = im
    for n in range(0, len(items), 24):
        sheet(items[n:n + 24], os.path.join(A, "sheets", f"people_{n // 24}.jpg"), cols=6, cell=(220, 290),
              title="people")
    json.dump(cand, open(os.path.join(A, "candidates.json"), "w"), ensure_ascii=False, indent=1)
    print("people:", len(items))


def strip_tags(s):
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def license_info(im):
    """CommonsのファイルページHTMLからライセンスと作者を読む。"""
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", im["name"])[:150]
    url = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(im["name"].replace(" ", "_"), safe="_(),.")
    doc = get(url, os.path.join(A, "cache", "file", safe + ".html"), pause=1.5)
    info = dict(page=url, license=None, author=None)
    if not doc:
        return info
    doc = doc.replace("&#95;", "_")
    shorts = [strip_tags(x) for x in re.findall(r'class="licensetpl_short"[^>]*>(.*?)</span>', doc, re.S)]
    if shorts:  # GFDLとCCの併用なら、扱いやすいCCの方を採る
        info["license"] = next((x for x in shorts if x.startswith("CC")), shorts[0])
    m = re.search(r'id="fileinfotpl_aut".*?</td>\s*<td[^>]*>(.*?)</td>', doc, re.S)
    if m:
        info["author"] = strip_tags(m.group(1))[:120]
    m = re.search(r'class="licensetpl_attr"[^>]*>(.*?)</span>', doc, re.S)
    if m and strip_tags(m.group(1)):
        info["attr"] = strip_tags(m.group(1))[:120]
    return info


def cmd_final():
    import selection
    cand = json.load(open(os.path.join(A, "candidates.json")))
    out = {"schools": {}, "people": {}}
    for key, idxs in selection.SCHOOL_PHOTOS.items():
        out["schools"][key] = []
        for i in idxs:
            im = cand["schools"][key][i]
            p = os.path.join(A, "photos", key, f"{i:02d}.jpg")
            wide = im["h"] and im["w"] / im["h"] > 2.4  # パノラマは高さが足りなくなるので大きめに取る
            if not download(im, 3840 if wide else 1920, p):
                print("FAILED", key, i)
                continue
            out["schools"][key].append(dict(file=os.path.relpath(p, ROOT), name=im["name"], **license_info(im)))
        print(key, [(x["license"], x["author"]) for x in out["schools"][key]], flush=True)
    for k in content.people_used():
        im = cand["people"].get(k)
        if not im or k in selection.PEOPLE_SKIP:
            continue
        p = os.path.join(A, "photos", "_people", k + ".jpg")
        if not download(im, 960, p):
            print("FAILED", k)
            continue
        out["people"][k] = dict(file=os.path.relpath(p, ROOT), name=im["name"], **license_info(im))
        print(k, out["people"][k]["license"], "|", out["people"][k]["author"], flush=True)
    json.dump(out, open(os.path.join(A, "photos.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    {"candidates": cmd_candidates, "final": cmd_final}[sys.argv[1]]()
