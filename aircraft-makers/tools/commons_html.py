# -*- coding: utf-8 -*-
"""Wikimedia Commons の検索ページ(HTML)から候補画像を集め、番号つきコンタクトシートを作る。
使い方: python3 commons_html.py 出力ディレクトリ "検索語" ...
"""
import sys, os, re, json, time, html, io, urllib.parse, urllib.request, urllib.error
from PIL import Image, ImageDraw, ImageFont
UA = 'slideshow-builder/1.0 (educational video; python-urllib)'

def fetch(url, binary=False):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                b = r.read(); return b if binary else b.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404: raise
            w = int(e.headers.get('Retry-After') or 10) + 1
            if w > 60: raise   # 原寸画像の直接取得は制限される → 標準サイズのサムネイルだけを使う
            print('  http', e.code, 'wait', w, file=sys.stderr); time.sleep(w)
        except Exception as e:
            time.sleep(4 * (i + 1))
    raise RuntimeError('failed ' + url)

def thumb_at(url, width):
    """.../thumb/a/ab/Name.jpg/120px-Name.jpg → 指定幅"""
    return re.sub(r'/(\d+)px-([^/]+)$', lambda m: f'/{width}px-{m.group(2)}', url)

def search(q, limit=20):
    url = 'https://commons.wikimedia.org/w/index.php?' + urllib.parse.urlencode({'search': q, 'ns6': 1, 'limit': limit, 'fulltext': 1})
    page = fetch(url)
    out = []
    for m in re.finditer(r'<li class="mw-search-result[^"]*".*?</li>', page, re.S):
        li = m.group(0)
        t = re.search(r'href="/wiki/(File:[^"]+)"', li); im = re.search(r'<img[^>]+src="([^"]+)"', li)
        dim = re.search(r'([\d,]+) × ([\d,]+)', li)
        if not (t and im): continue
        title = urllib.parse.unquote(html.unescape(t.group(1))).replace('_', ' ')
        if not re.search(r'\.(jpe?g|png)$', title, re.I): continue
        if '/thumb/' not in im.group(1): continue   # 小さすぎる画像(サムネイル無し)は除外
        out.append({'title': title, 'thumb': html.unescape(im.group(1)),
                    'w': int(dim.group(1).replace(',', '')) if dim else 0, 'h': int(dim.group(2).replace(',', '')) if dim else 0})
    return out

def sheet(items, path, cols=4, cw=420, ch=300):
    font = ImageFont.truetype('/usr/share/fonts/opentype/ipafont-gothic/ipagp.ttf', 15)
    rows = (len(items) + cols - 1) // cols
    im = Image.new('RGB', (cols * cw, rows * (ch + 40)), '#222')
    d = ImageDraw.Draw(im)
    for i, it in enumerate(items):
        x, y = (i % cols) * cw, (i // cols) * (ch + 40)
        try:
            t = Image.open(io.BytesIO(fetch(thumb_at(it['thumb'], 500), True))).convert('RGB')
            t.thumbnail((cw - 8, ch - 8)); im.paste(t, (x + 4, y + 4))
        except Exception as e:
            d.text((x + 8, y + 8), 'ERR ' + str(e)[:40], fill='red', font=font)
        d.text((x + 6, y + ch), f"[{i}] {it['title'][5:52]}", fill='#fff', font=font)
        d.text((x + 6, y + ch + 18), f"{it['w']}x{it['h']}", fill='#aaa', font=font)
        time.sleep(0.2)
    im.save(path, quality=85)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    idx_path = os.path.join(out, 'index.json')
    idx = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
    for q in sys.argv[2:]:
        if q in idx: continue
        items = search(q)[:16]
        name = re.sub(r'\W+', '_', q)
        sheet(items, os.path.join(out, name + '.jpg'))
        idx[q] = {'sheet': name + '.jpg', 'items': items}
        json.dump(idx, open(idx_path, 'w'), ensure_ascii=False, indent=1)
        print(q, len(items), file=sys.stderr); time.sleep(2)
