# -*- coding: utf-8 -*-
"""photos/manifest.json に挙げた Wikimedia Commons のファイルを取得し、ライセンス情報を photos/credits.json に記録する。
原寸画像の直接取得は制限されるため、標準サイズ(1920/1280/960/500px)のサムネイルを使う。
使い方: python3 tools/fetch_photos.py
"""
import os, re, sys, json, html, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commons_html import fetch, thumb_at

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'photos')
STD = [1920, 1280, 960, 500]

def strip(s):
    s = re.sub(r'<style.*?</style>', '', s or '', flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()

def info(title):
    url = 'https://commons.wikimedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_'))
    page = fetch(url).replace('&#95;', '_')
    m = re.search(r'<div class="fullImageLink" id="file"><a href="([^"]+)"[^>]*><img[^>]+src="([^"]+)"[^>]+width="(\d+)"', page)
    dim = re.search(r'class="fileInfo">\(([\d,]+) × ([\d,]+) pixels', page)
    def cell(id_):
        mm = re.search(r'<td id="%s"[^>]*>.*?</td>\s*<td[^>]*>(.*?)</td>' % id_, page, re.S)
        return strip(mm.group(1))[:200] if mm else ''
    lic = re.search(r'class="licensetpl_short"[^>]*>(.*?)</span>', page, re.S)
    attr = re.search(r'class="licensetpl_attr_req"[^>]*>(.*?)</span>', page, re.S)
    return {'title': title, 'page': url, 'original': html.unescape(m.group(1)).split('?')[0], 'preview': html.unescape(m.group(2)),
            'w': int(dim.group(1).replace(',', '')), 'h': int(dim.group(2).replace(',', '')),
            'license': strip(lic.group(1)) if lic else '', 'attribution_required': bool(attr and strip(attr.group(1)) == 'true'), 'author': cell('fileinfotpl_aut'), 'date': cell('fileinfotpl_date'),
            'source': cell('fileinfotpl_src'), 'description': cell('fileinfotpl_desc')}

if __name__ == '__main__':
    man = json.load(open(os.path.join(ROOT, 'manifest.json'), encoding='utf-8'))
    cpath = os.path.join(ROOT, 'credits.json')
    credits = json.load(open(cpath, encoding='utf-8')) if os.path.exists(cpath) else {}
    for pid, title in man.items():
        dst = os.path.join(ROOT, pid + '.jpg')
        if pid in credits and credits[pid]['title'] == title and os.path.exists(dst): continue
        i = info(title)
        width = next((s for s in STD if s < i['w']), 500)
        base = i['preview'].split('?')[0]
        if '/thumb/' not in base:   # プレビューが原寸のとき
            base = base.replace('/commons/', '/commons/thumb/') + '/1px-' + base.rsplit('/', 1)[1]
        data = fetch(thumb_at(base, width), True)
        open(dst, 'wb').write(data)
        i['file'] = pid + '.jpg'; i['thumb_width'] = width; del i['preview']
        credits[pid] = i
        json.dump(credits, open(cpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(pid, width, i['license'], '|', i['date'][:30], '|', i['author'][:40], file=sys.stderr)
        time.sleep(1.5)
