# -*- coding: utf-8 -*-
"""動画で使う写真を Wikimedia Commons から取得し、photos/ に書き出す。

  python3 fetch_photos.py            # 未取得の写真だけダウンロード
  python3 fetch_photos.py --meta     # ライセンス情報を取得して photos/credits.json と CREDITS.md を更新

写真はすべてパブリックドメインのものだけを使う(--meta でライセンス表記を確認できる)。
取得後は白黒に統一し、幅 1600px 以下の JPEG にして保存する。
"""
import sys, os, io, json, time, hashlib, urllib.request, urllib.parse, urllib.error
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, 'photos')
UA = 'shortvideo-build/1.0 (python-urllib)'

# キー: Commons のファイル名
MANIFEST = {
    'musashi_1942': 'Musashi battleship in 1942.jpg',
    'musashi_bow': 'Bow of Battleship Musashi.jpg',
    'musashi_brunei': 'Japanese battleship Musashi leaving Brunei, Borneo, in 1944 (NH 63473).jpg',
    'musashi_bridge': 'Musashi,Bridge.jpg',
    'musashi_trials': 'Musashi-Trials.jpg',
    'kirishima_1937': 'Kirishima Tsukumowan 1937.jpg',
    'kirishima_build': 'IJN Kirishima Construction Mitsubishi Dockyard August 9 1914.png',
    'kirishima_launch': 'Kirishima Launch.jpg',
    'kirishima_1915': 'Kirishima Sasebo 1915.jpg',
    'hyuga': 'HyugaEarly.jpg',
    'furutaka': 'Furutaka 1926-04-05 off Nagasaki.jpg',
    'tone': 'Tone-194009.jpg',
    'chokai': 'NH 73025 Chokai.jpg',
    'haruna_fitting': 'Haruna under fitting-out works.jpg',
    'haruna_1915': 'Haruna at Kobe 1915.jpg',
    'haruna_trials': 'Haruna sea trials 1915.jpg',
    'zuikaku_1941': 'Japanese aircraft carrier Zuikaku.jpg',
    'taiho': 'Japanese aircraft carrier Taihou.jpg',
    'maya_launch': 'Launching Maya.jpg',
    'destroyers': 'D 4OhdDUwAAnS9E.jpg',
    'yamagumo_launch': 'Ship-launch-Yamagumo-at-Fujinagata-Shipyards-July-24-1937.png',
    'murasame_launch': 'Murasame-19350620.jpg',
    'uraga': 'Uraga Dock Company.jpg',
    'ikazuchi_1936': 'Ikazuchi II.jpg',
    'inazuma_1936': 'Inazuma II.jpg',
    'shigure': 'Lot-2406-85 (26988177885).jpg',
    'amagiri_1930': 'Amagiri 1930.jpg',
    'amagiri_2': 'Japanese destroyer Amagiri (cropped).jpg',
    'pt109_b': 'Lt. John F. Kennedy with other crewmen on board USS PT-109.jpg',
    'akitsu': 'AkitsuMaru.png',
    'akitsu_b': 'AkitsuMaru2.jpg',
    'hikawa_1': 'Hikawa Maru-1930.jpg',
    'hikawa_2': 'Hikawa Maru-inWartime.jpg',
    'ryujo': 'Japanese aircraft carrier Ryūjō 1931.jpg',
    'ryujo_b': 'RyujoBeforeCompletion.jpg',
    'yamato_fitting': 'Japanese battleship Yamato fitting out at the Kure Naval Base, Japan, 20 September 1941 (NH 63433).jpg',
    'yamato_trial': 'Japanese battleship Yamato running trials off Bungo Strait, 20 October 1941.jpg',
    'shokaku_launch': 'Shokaku launch.jpg',
    'shokaku_slip': 'Shokaku pre-launch.jpg',
    'shinano': 'Japanese aircraft carrier Shinano.jpg',
    'shinshu_1': 'Shinshū Maru1937.jpg',
    'shinshu_2': '306494shinsyu.jpg',
    'shinshu_3': 'Shinshū Maru.jpg',
    'kaibokan_1': 'Japanese escort ship Shimushu 1940.jpg',
    'kaibokan_2': 'Japanese escort ship Etorofu 1943.jpg',
    'ukuru_launch': 'Japanese escort ship Ukuru in launching ceremony.jpg',
}

# 切り抜き(左, 上, 右, 下 の比率)。台紙ごと写っている写真から 1 枚だけ使うときなど
CROP = {
    'shigure': (0.0, 0.0, 1.0, 0.43),
}


def fetch(url, tries=5, quiet=False):
    """(データ, HTTPステータス) を返す。429/5xx は間隔を空けて再試行する。"""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            return urllib.request.urlopen(req, timeout=120).read(), 200
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404):
                return None, e.code
            wait = 15 * (i + 1)
            if not quiet:
                print(f'    http {e.code}, {wait}s 待機', flush=True)
            time.sleep(wait)
        except Exception as e:  # noqa
            print('    error', e, flush=True)
            time.sleep(10)
    return None, 0


def candidates(title):
    """サムネイル配信サーバーの URL を直接組み立てる(API を叩かずに済む)。"""
    name = title.replace(' ', '_')
    h = hashlib.md5(name.encode('utf-8')).hexdigest()
    q = urllib.parse.quote(name)
    base = f'{h[0]}/{h[:2]}/{q}'
    ext = name.rsplit('.', 1)[-1].lower()
    for wpx in (1920, 1280, 960):
        if ext in ('tif', 'tiff'):
            thumb = f'lossy-page1-{wpx}px-{q}.jpg'
        else:
            thumb = f'{wpx}px-{q}'
        yield f'https://thumb.wikimedia.org/wikipedia/commons/thumb/{base}/{thumb}'
    yield f'https://upload.wikimedia.org/wikipedia/commons/{base}'
    yield 'https://commons.wikimedia.org/wiki/Special:FilePath/' + q


def download():
    os.makedirs(DIR, exist_ok=True)
    for key, title in MANIFEST.items():
        out = os.path.join(DIR, key + '.jpg')
        if os.path.exists(out):
            continue
        data = None
        for url in candidates(title):
            data, code = fetch(url)
            if data:
                break
            time.sleep(1.5)
        if not data:
            print('NG ', key, title, flush=True)
            continue
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im).convert('L')
        if key in CROP:
            l, t, r, b = CROP[key]
            im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
        im = ImageOps.autocontrast(im, cutoff=0.4)
        im.thumbnail((1600, 1920), Image.LANCZOS)
        im.save(out, quality=88)
        print('ok ', key, im.size, flush=True)
        time.sleep(2)
    write_index()


def write_index():
    idx = {}
    for key in MANIFEST:
        f = os.path.join(DIR, key + '.jpg')
        if os.path.exists(f):
            with Image.open(f) as im:
                idx[key] = {'file': key + '.jpg', 'w': im.width, 'h': im.height}
    with open(os.path.join(DIR, 'photos.js'), 'w', encoding='utf-8') as f:
        f.write('// fetch_photos.py が生成\nwindow.PHOTOS = ' + json.dumps(idx, ensure_ascii=False, indent=1) + ';\n')


def meta():
    import re
    titles = ['File:' + t for t in MANIFEST.values()]
    info = {}
    for i in range(0, len(titles), 25):
        q = urllib.parse.urlencode({'action': 'query', 'titles': '|'.join(titles[i:i + 25]), 'prop': 'imageinfo',
                                    'iiprop': 'extmetadata|url', 'format': 'json'})
        data, _ = fetch('https://commons.wikimedia.org/w/api.php?' + q, tries=8)
        r = json.loads(data)
        norm = {n['to']: n['from'] for n in r['query'].get('normalized', [])}
        for p in r['query']['pages'].values():
            if 'imageinfo' not in p:
                continue
            m = p['imageinfo'][0].get('extmetadata', {})
            g = lambda k: re.sub(r'<[^>]+>', '', m.get(k, {}).get('value', '')).strip()  # noqa
            info[norm.get(p['title'], p['title'])[5:]] = {
                'license': g('LicenseShortName'), 'date': g('DateTimeOriginal')[:40], 'author': g('Artist')[:80],
                'url': p['imageinfo'][0].get('descriptionurl', '')}
        time.sleep(5)
    rows = []
    for key, title in MANIFEST.items():
        d = info.get(title, {})
        rows.append({'key': key, 'title': title, **d})
    with open(os.path.join(DIR, 'credits.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    for r in rows:
        print(f"{r['key']:18s} {r.get('license', '?'):16s} {r.get('date', '')[:22]:22s} {r['title'][:60]}")


if __name__ == '__main__':
    if '--meta' in sys.argv:
        meta()
    else:
        download()
