# -*- coding: utf-8 -*-
"""米国議会図書館 (Carol M. Highsmith Archive / パブリックドメイン) から都市ごとの候補写真を検索し、
選定用のコンタクトシートを作る。使い方: python3 search_photos.py <作業ディレクトリ>"""
import sys, os, json, time, io, urllib.parse
import requests
from PIL import Image, ImageDraw

OUT = sys.argv[1]
UA = {'User-Agent': 'CityRankingVideo/1.0'}
QUERIES = {
    'jacksonville': ['Jacksonville Florida skyline', 'Jacksonville Florida bridge', 'Jacksonville Florida beach', 'Jacksonville Florida downtown'],
    'dallas': ['Dallas Texas skyline', 'Dallas Texas Reunion Tower', 'Dallas Texas downtown', 'Dallas Texas aerial'],
    'sandiego': ['San Diego California skyline', 'San Diego California beach', 'San Diego Balboa Park', 'San Diego California harbor'],
    'sanantonio': ['San Antonio Texas River Walk', 'Alamo San Antonio Texas', 'San Antonio Texas skyline', 'San Antonio Texas mission'],
    'philadelphia': ['Philadelphia Pennsylvania skyline', 'Independence Hall Philadelphia', 'Liberty Bell Philadelphia', 'Philadelphia City Hall'],
    'phoenix': ['Phoenix Arizona skyline', 'Phoenix Arizona saguaro', 'Phoenix Arizona desert', 'Phoenix Arizona aerial'],
    'houston': ['Houston Texas skyline', 'Johnson Space Center Houston', 'Houston Texas downtown', 'Houston Texas aerial'],
    'chicago': ['Chicago Illinois skyline', 'Chicago River', 'Chicago Illinois aerial', 'Chicago theatre', 'Chicago elevated train'],
    'losangeles': ['Los Angeles California skyline', 'Hollywood sign', 'Griffith Observatory', 'Venice Beach California', 'Hollywood Boulevard'],
    'newyork': ['New York City skyline', 'Statue of Liberty', 'Times Square New York', 'Brooklyn Bridge', 'Manhattan aerial', 'Empire State Building'],
}
PER_QUERY = 10

def search(q):
    url = 'https://www.loc.gov/pictures/search/?' + urllib.parse.urlencode({'q': q, 'co': 'highsm', 'fo': 'json', 'c': PER_QUERY})
    for attempt in range(4):
        r = requests.get(url, headers=UA, timeout=60)
        if r.status_code == 200:
            return r.json().get('results', [])
        time.sleep(5 * (attempt + 1))
    return []

only = sys.argv[2:]
for city, qs in QUERIES.items():
    if only and city not in only: continue
    cdir = os.path.join(OUT, city); os.makedirs(cdir, exist_ok=True)
    seen, cands = set(), []
    for q in qs:
        for r in search(q):
            pk = r['pk']
            full = (r.get('image') or {}).get('full') or ''
            if pk in seen or not full.endswith('r.jpg'): continue
            seen.add(pk)
            cands.append({'pk': pk, 'title': r['title'], 'item': r['links']['item'], 'full': full,
                          'repro': r.get('reproduction_number', ''), 'creator': r.get('creator', ''), 'q': q})
        time.sleep(1.0)
    tiles = []
    for i, c in enumerate(cands):
        p = os.path.join(cdir, f'{i:02d}.jpg')
        if not os.path.exists(p):
            try:
                b = requests.get(c['full'], headers=UA, timeout=60).content
                open(p, 'wb').write(b); time.sleep(0.3)
            except Exception as e:
                print('fail', c['full'], e); continue
        try:
            im = Image.open(p).convert('RGB'); c['w'], c['h'] = im.size
        except Exception: continue
        im.thumbnail((300, 225)); tiles.append((i, im))
    json.dump(cands, open(os.path.join(cdir, 'cands.json'), 'w'), ensure_ascii=False, indent=1)
    cols = 6; rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * 310, rows * 250), (20, 20, 20)); d = ImageDraw.Draw(sheet)
    for n, (i, im) in enumerate(tiles):
        x, y = (n % cols) * 310 + 5, (n // cols) * 250 + 5
        sheet.paste(im, (x, y)); d.rectangle([x, y, x + 34, y + 18], fill=(0, 0, 0)); d.text((x + 4, y + 3), f'{i:02d}', fill=(255, 255, 0))
    sheet.save(os.path.join(OUT, f'sheet_{city}.jpg'), quality=80)
    print(city, len(cands), 'candidates')
