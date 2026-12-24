# -*- coding: utf-8 -*-
"""photos_meta.json に載っている Pexels の写真を photos/ にダウンロードする(幅 1600px)。"""
import json, os, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, 'photos'), exist_ok=True)
for m in json.load(open(os.path.join(HERE, 'photos_meta.json'))).values():
    dst = os.path.join(HERE, 'photos', f"{m['id']}.jpg")
    if os.path.exists(dst): continue
    req = urllib.request.Request(m['src'] + '?auto=compress&cs=tinysrgb&w=1600', headers={'User-Agent': 'Mozilla/5.0'})
    open(dst, 'wb').write(urllib.request.urlopen(req, timeout=60).read())
    print('downloaded', m['id'])
