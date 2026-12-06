#!/usr/bin/env python3
"""Quick look at a raw float32 render: exposure + simple tone curve to an 8-bit PNG.
   python3 tools/f32png.py <file.f32> <out.png> [exposure]"""
import sys, json, numpy as np
from PIL import Image
f = sys.argv[1]; meta = json.load(open(f[:-4] + '.json'))
w, h = meta['width'], meta['height']
x = np.fromfile(f, np.float32).reshape(h, w, 4)[..., :3]
e = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
y = x * e
y = y / (1 + y)                      # Reinhard
y = np.clip(y, 0, 1) ** (1 / 2.2)
Image.fromarray((y * 255 + 0.5).astype(np.uint8)).save(sys.argv[2])
print(f'{f}: {w}x{h} mean {x.mean():.4f} max {x.max():.2f}')
