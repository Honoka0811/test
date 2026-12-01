# -*- coding: utf-8 -*-
"""Wikimedia Commons を検索し、候補画像のライセンス情報つき一覧を JSON で出力する。
使い方: python3 commons_search.py out.json "検索語1" "検索語2" ...
"""
import sys, json, os, time, urllib.parse, urllib.request, urllib.error, re
API = 'https://commons.wikimedia.org/w/api.php'
UA = 'slideshow-builder/1.0 (educational video; python-urllib)'

def get(params):
    url = API + '?' + urllib.parse.urlencode(params)
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 20) + 2
            print('  http', e.code, 'wait', wait, file=sys.stderr); time.sleep(wait)
        except Exception as e:
            time.sleep(5 * (i + 1))
    raise RuntimeError('failed ' + url)

def strip(s): return re.sub(r'<[^>]+>', '', s or '').strip()

def search(q, limit=12):
    d = get({'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': q, 'gsrnamespace': 6,
             'gsrlimit': limit, 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata|mime', 'iiurlwidth': 640})
    out = []
    for p in sorted(d.get('query', {}).get('pages', {}).values(), key=lambda p: p.get('index', 0)):
        ii = p['imageinfo'][0]; m = ii.get('extmetadata', {})
        if ii.get('mime') not in ('image/jpeg', 'image/png'): continue
        out.append({'title': p['title'], 'w': ii['width'], 'h': ii['height'], 'url': ii['url'].split('?')[0], 'thumb': ii.get('thumburl'),
                    'license': strip(m.get('LicenseShortName', {}).get('value')), 'artist': strip(m.get('Artist', {}).get('value'))[:80],
                    'date': strip(m.get('DateTimeOriginal', {}).get('value'))[:40], 'desc': strip(m.get('ImageDescription', {}).get('value'))[:160],
                    'page': ii.get('descriptionurl'), 'q': q})
    return out

if __name__ == '__main__':
    res = json.load(open(sys.argv[1])) if os.path.exists(sys.argv[1]) else {}
    for q in sys.argv[2:]:
        if q in res: continue
        res[q] = search(q); time.sleep(5)
        print(q, len(res[q]), file=sys.stderr)
        json.dump(res, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
