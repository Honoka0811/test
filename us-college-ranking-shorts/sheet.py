"""プレビュー静止画を横に並べた確認用画像を作る: python sheet.py out.jpg a.png b.png ..."""
import sys
from PIL import Image
out, files = sys.argv[1], sys.argv[2:]
ims = [Image.open(f).convert("RGB").resize((540, 960), Image.LANCZOS) for f in files]
sheet = Image.new("RGB", (540 * len(ims) + 8 * (len(ims) - 1), 960), (60, 60, 60))
for i, im in enumerate(ims):
    sheet.paste(im, (i * 548, 0))
sheet.save(out, quality=88)
