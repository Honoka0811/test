# -*- coding: utf-8 -*-
"""Natural Earth(パブリックドメイン)の都道府県ポリゴンから、電力エリア別の日本地図データ map_data.js を作る。
使い方: python3 build_map.py <ne_10m_admin_1_states_provinces.shp>
  入手元: https://www.naturalearthdata.com/downloads/10m-cultural-vectors/ (Admin 1 – States, Provinces)
必要なもの: pip install pyshp
"""
import sys, os, json, math
import shapefile

HERE = os.path.dirname(os.path.abspath(__file__))
SHP = sys.argv[1]

# 一般送配電事業者の供給エリア(概略。県をまたぐ細かい境界は省略)
AREAS = [
    ('hokkaido', '北海道', 50, [1]),
    ('tohoku', '東北', 50, [2, 3, 4, 5, 6, 7, 15]),
    ('tokyo', '東京', 50, [8, 9, 10, 11, 12, 13, 14, 19]),       # + 静岡県の富士川以東
    ('chubu', '中部', 60, [20, 21, 23, 24]),                      # + 静岡県の富士川以西
    ('hokuriku', '北陸', 60, [16, 17, 18]),
    ('kansai', '関西', 60, [25, 26, 27, 28, 29, 30]),
    ('chugoku', '中国', 60, [31, 32, 33, 34, 35]),
    ('shikoku', '四国', 60, [36, 37, 38, 39]),
    ('kyushu', '九州', 60, [40, 41, 42, 43, 44, 45, 46]),
    ('okinawa', '沖縄', 60, [47]),
]
PREF2AREA = {p: a[0] for a in AREAS for p in a[3]}
FUJIGAWA_LON = 138.62   # 富士川の河口付近の経度。静岡県をここで東西に分ける(概略)

LAT0 = 36.0
KX = math.cos(math.radians(LAT0))
def proj(lon, lat):
    return (round((lon - 137.0) * KX, 4), round(-(lat - LAT0), 4))

def ring_area(pts):
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2

def clip_lon(pts, lon0, keep_east):
    """Sutherland–Hodgman で経度 lon0 の東側(または西側)だけを残す"""
    inside = (lambda p: p[0] >= lon0) if keep_east else (lambda p: p[0] <= lon0)
    out = []
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        ia, ib = inside(a), inside(b)
        if ia: out.append(a)
        if ia != ib:
            t = (lon0 - a[0]) / (b[0] - a[0])
            out.append((lon0, a[1] + t * (b[1] - a[1])))
    return out

r = shapefile.Reader(SHP, encoding='utf-8')
names = [f[0] for f in r.fields[1:]]
polys = {a[0]: [] for a in AREAS}
for sr in r.iterShapeRecords():
    d = dict(zip(names, sr.record))
    if d.get('iso_a2') != 'JP':
        continue
    code = int(d['iso_3166_2'].split('-')[1])
    pts = sr.shape.points
    parts = list(sr.shape.parts) + [len(pts)]
    for i in range(len(parts) - 1):
        ring = [tuple(p) for p in pts[parts[i]:parts[i + 1]]]
        if ring[0] == ring[-1]:
            ring = ring[:-1]
        lat_c = sum(p[1] for p in ring) / len(ring)
        if code != 47 and lat_c < 30.3:      # 奄美・小笠原など画面外の離島は省く
            continue
        if ring_area(ring) < (0.004 if code != 47 else 0.01):   # ごく小さな島は省く
            continue
        if code == 22:                        # 静岡県: 富士川で東京エリア/中部エリアに分ける
            for area, east in (('tokyo', True), ('chubu', False)):
                c = clip_lon(ring, FUJIGAWA_LON, east)
                if len(c) >= 3:
                    polys[area].append(c)
        else:
            polys[PREF2AREA[code]].append(ring)

out = {}
for key, name, hz, _ in AREAS:
    rings = [[proj(*p) for p in ring] for ring in polys[key]]
    big = max(rings, key=ring_area)
    cx = sum(p[0] for p in big) / len(big); cy = sum(p[1] for p in big) / len(big)
    out[key] = {'name': name, 'hz': hz, 'c': [round(cx, 3), round(cy, 3)],
                'polys': [[c for p in ring for c in p] for ring in rings]}
    print(key, name, hz, 'rings', len(rings), 'points', sum(len(x) for x in rings))

with open(os.path.join(HERE, 'map_data.js'), 'w', encoding='utf-8') as f:
    f.write('// build_map.py が生成。地図データ: Natural Earth (public domain)。座標は (経度-137)*cos36°, -(緯度-36)\n')
    f.write('window.MAP = ' + json.dumps({'kx': KX, 'lat0': LAT0, 'lon0': 137.0, 'areas': out}, ensure_ascii=False, separators=(',', ':')) + ';\n')
print('wrote map_data.js')
