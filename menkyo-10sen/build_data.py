# -*- coding: utf-8 -*-
"""timeline.json + script_data.py + photo_list.py から、画面描画用の web/data.js と背景用のぼかし画像を作る。"""
import os, json
from PIL import Image, ImageFilter, ImageEnhance
from script_data import ITEMS
from photo_list import PHOTOS

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, 'web', 'assets'); os.makedirs(ASSETS, exist_ok=True)
tl = json.load(open(os.path.join(HERE, 'timeline.json')))

def blur_bg(pid, fx, fy):
    """9:16 に切り出して強くぼかした暗い背景を作る(ブラウザ側で毎フレームぼかすと重いため)"""
    dst = os.path.join(ASSETS, f'bg_{pid}.jpg')
    im = Image.open(os.path.join(HERE, 'photos', f'{pid}.jpg')).convert('RGB')
    w, h = im.size; tw = min(w, h * 9 / 16); th = tw * 16 / 9
    x0 = min(max(fx * w - tw / 2, 0), w - tw); y0 = min(max(fy * h - th / 2, 0), h - th)
    im = im.crop((int(x0), int(y0), int(x0 + tw), int(y0 + th))).resize((270, 480), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(14))
    im = ImageEnhance.Color(im).enhance(1.4); im = ImageEnhance.Brightness(im).enhance(0.8)
    im.resize((540, 960), Image.BICUBIC).save(dst, quality=88)

items = []
for it, sc in zip(ITEMS, tl['scenes'][1:-1]):
    ph = []
    for pid, fx, fy in PHOTOS[it['key']]:
        blur_bg(pid, fx, fy)
        ph.append(dict(id=pid, fx=fx, fy=fy))
    items.append(dict(title=it['title'], short=it['short'], license=it['license'], note=it['note'], photos=ph,
                      start=sc['start'], dur=sc['dur'], voice_start=sc['voice_start'], voice_end=sc['voice_end']))
data = dict(total=tl['total'], fps=30, intro=tl['scenes'][0], outro=tl['scenes'][-1], items=items)
open(os.path.join(HERE, 'web', 'data.js'), 'w', encoding='utf-8').write('window.DATA = ' + json.dumps(data, ensure_ascii=False, indent=1) + ';\n')
print('wrote web/data.js', len(items), 'items, total', tl['total'])
