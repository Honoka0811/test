# -*- coding: utf-8 -*-
"""選定した写真の高解像度原本(TIFF)を議会図書館から取得し、短辺 2000px の JPEG にして photos/ に保存する。
使い方: python3 fetch_photos.py <候補ディレクトリ(picked.json がある場所)>"""
import sys, os, json, time, requests
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
CAND = sys.argv[1]
picked = json.load(open(os.path.join(CAND, 'picked.json')))
final = json.load(open(os.path.join(HERE, 'final_picks.json')))
os.makedirs(os.path.join(ROOT, 'photos'), exist_ok=True)
meta = {}
for city, idx in final.items():
    for n, i in enumerate(idx, 1):
        x = picked[f'{city}/{i:02d}']
        name = f'{city}_{n}.jpg'; dst = os.path.join(ROOT, 'photos', name)
        meta[name] = {'title': x['title'], 'creator': 'Carol M. Highsmith', 'source': x['item'], 'repro': x['repro'],
                      'date': x['date'], 'rights': x['rights']}
        if not os.path.exists(dst):
            tmp = os.path.join(CAND, 'tmp.tif')
            for attempt in range(4):
                try:
                    with requests.get(x['larger'], headers={'User-Agent': 'CityRankingVideo/1.0'}, stream=True, timeout=120) as r:
                        r.raise_for_status()
                        with open(tmp, 'wb') as f:
                            for chunk in r.iter_content(1 << 20): f.write(chunk)
                    im = Image.open(tmp); im.load(); break
                except Exception as e:
                    print('retry', name, e, flush=True); time.sleep(10 * (attempt + 1))
            else:
                print('FAILED', name, flush=True); continue
            if im.mode not in ('RGB',):
                if im.mode.startswith('I;16') or im.mode == 'I':
                    im = im.point(lambda v: v / 256).convert('L')
                im = im.convert('RGB')
            s = 2000 / min(im.size)
            if s < 1: im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            im.save(dst, quality=86, optimize=True, progressive=True)
            os.remove(tmp); time.sleep(1)
        w, h = Image.open(dst).size
        meta[name]['w'], meta[name]['h'] = w, h
        print(name, w, h, flush=True)
json.dump(meta, open(os.path.join(ROOT, 'photos', 'photos.json'), 'w'), ensure_ascii=False, indent=1)
print('done')
