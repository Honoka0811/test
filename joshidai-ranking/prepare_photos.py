# -*- coding: utf-8 -*-
"""各大学の写真(Wikimedia Commons)をカード用にトリミングし、photos/<順位>.jpg と photos/credits.json を作る。
使い方: python3 prepare_photos.py <元画像のフォルダ>
  元画像は <順位>.jpg という名前で置く(下の PHOTOS の page からダウンロードしたもの)。
写真を差し替えるときは PHOTOS を書き換える。focus は縦方向の切り出し位置(0 = 上端, 1 = 下端)。rank 0 は番外編。
"""
import sys, os, json
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'photos')
W, H = 1280, 694          # render.html の写真カード(940×510)と同じ縦横比

C = 'https://commons.wikimedia.org/wiki/File:'
PHOTOS = {
    1:  dict(title='お茶の水女子大学 正門', author='Abasaa', license='Public domain', license_url=None, focus=0.15,
             page=C + 'Ochanomizu_University_Main_Gate_01.JPG'),
    2:  dict(title='奈良女子大学 記念館', author='663highland', license='CC BY 2.5', license_url='https://creativecommons.org/licenses/by/2.5/', focus=0.0,
             page=C + 'Nara_Women%27s_University_Nara_Japan01s5.jpg'),
    3:  dict(title='津田塾大学 小平キャンパス', author='Hykw-a4', license='CC BY-SA 3.0', license_url='https://creativecommons.org/licenses/by-sa/3.0/', focus=0.1,
             page=C + 'Tsudajukuuniv.JPG'),
    4:  dict(title='東京女子大学 本館', author='Kakidai', license='CC BY-SA 4.0', license_url='https://creativecommons.org/licenses/by-sa/4.0/', focus=0.5,
             page=C + 'Tokyo_Woman%27s_Christian_University_03.jpg'),
    5:  dict(title='日本女子大学 正門', author='Kakidai', license='CC BY-SA 4.0', license_url='https://creativecommons.org/licenses/by-sa/4.0/', focus=0.45,
             page=C + 'Japan_Women%27s_University.jpg'),
    6:  dict(title='京都女子大学', author='Corpse Reviver', license='CC BY-SA 3.0', license_url='https://creativecommons.org/licenses/by-sa/3.0/', focus=0.35,
             page=C + 'Kyoto_Women%27s_University.jpg'),
    7:  dict(title='同志社女子大学 京田辺キャンパス 友和館', author='Doujo koho', license='CC BY-SA 3.0', license_url='https://creativecommons.org/licenses/by-sa/3.0/', focus=0.3,
             page=C + 'Yuwakan.jpg'),
    8:  dict(title='神戸女学院大学 文学館', author='Miya', license='CC BY-SA 3.0', license_url='https://creativecommons.org/licenses/by-sa/3.0/', focus=0.15,
             page=C + 'Vories_kc_01.jpg'),
    9:  dict(title='昭和女子大学 正門', author='Abasaa', license='Public domain', license_url=None, focus=0.3,
             page=C + 'Showa_Women%27s_University.JPG'),
    0:  dict(title='東京女子医科大学 弥生記念講堂', author='Kentin', license='CC BY-SA 3.0', license_url='https://creativecommons.org/licenses/by-sa/3.0/', focus=1.0, credit_top=True,
             page=C + 'Twmu_hospital_yayoi_memorial_hall_diabetes_center_wakamatsucho_shinjuku_tokyo_2009.JPG'),   # 0 = 番外編
    10: dict(title='聖心女子大学', author='Syced', license='CC0', license_url='https://creativecommons.org/publicdomain/zero/1.0/', focus=1.0,
             page=C + 'University_of_the_Sacred_Heart.jpg'),
}

if __name__ == '__main__':
    src = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    credits = {}
    for rank, p in PHOTOS.items():
        im = Image.open(os.path.join(src, f'{rank}.jpg')).convert('RGB')
        s = max(W / im.width, H / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        x = (im.width - W) // 2; y = round((im.height - H) * p['focus'])
        im.crop((x, y, x + W, y + H)).save(os.path.join(OUT, f'{rank}.jpg'), quality=88, optimize=True)
        pd = p['license'] in ('Public domain', 'CC0')
        credits[rank] = dict(file=f'photos/{rank}.jpg', title=p['title'], author=p['author'], license=p['license'], license_url=p['license_url'], page=p['page'],
                             credit_top=bool(p.get('credit_top')),   # 写真下部に看板などがあるときは出典を右上に出す
                             credit=f"写真: {p['author']}" + ('' if pd else f" / {p['license']}"))
    with open(os.path.join(OUT, 'credits.json'), 'w', encoding='utf-8') as f:
        json.dump(credits, f, ensure_ascii=False, indent=1)
    print('wrote', len(credits), 'photos to', OUT)
