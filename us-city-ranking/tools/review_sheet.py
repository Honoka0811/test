# 選んだ写真を横に並べ、fx を決めるための 10% 刻みの目盛りを重ねる
import sys, os
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None
out, names = sys.argv[1], sys.argv[2:]
tiles = []
for n in names:
    im = Image.open(os.path.join('photos', n)).convert('RGB'); im.thumbnail((620, 620)); d = ImageDraw.Draw(im)
    for i in range(1, 10):
        x = im.width * i // 10; d.line([x, 0, x, 14], fill=(255, 255, 0), width=2); d.text((x - 6, 16), str(i), fill=(255, 255, 0))
    tiles.append(im)
cols = 3; rows = (len(tiles) + cols - 1) // cols
sheet = Image.new('RGB', (cols * 630, rows * 630), (20, 20, 20))
for i, im in enumerate(tiles): sheet.paste(im, ((i % cols) * 630 + 5, (i // cols) * 630 + 5))
sheet.save(out, quality=82)
