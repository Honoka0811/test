import json, wave, subprocess, random, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 540, 960
OW, OH = 1080, 1920
FPS = 24
SR = 44100
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
lines = json.load(open("script.json"))
N = len(lines)

# ---------- narration timing ----------
for i in range(N):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"audio/{i}.wav",
                    "-ar", str(SR), "-ac", "1", f"audio/n{i}.wav"], check=True)


def readwav(p):
    w = wave.open(p)
    return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


voices = [readwav(f"audio/n{i}.wav") for i in range(N)]
starts, t = [], 1.2
for v in voices:
    starts.append(t)
    t += len(v) / SR + 1.0
TOTAL = t + 2.5
bounds = [0.0] + [starts[i] - 0.5 for i in range(1, N)] + [TOTAL]
print("total", TOTAL, "starts", [round(s, 1) for s in starts])

# ---------- audio ----------
rng_a = np.random.RandomState(1)
n = int(TOTAL * SR)
tt = np.arange(n) / SR
ramp = 0.55 + 0.9 * tt / TOTAL
drone = (0.10 * np.sin(2 * np.pi * 55 * tt) + 0.07 * np.sin(2 * np.pi * 58.3 * tt)
         + 0.03 * np.sin(2 * np.pi * 110.7 * tt)) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.11 * tt))
wind = np.convolve(rng_a.randn(n), np.ones(300) / 300, mode="same") * 0.9
mix = (drone + 0.5 * wind) * ramp
mix = mix.astype(np.float32)


def add(sig, at, gain=1.0):
    a = int(at * SR)
    b = min(n, a + len(sig))
    if a < n:
        mix[a:b] += sig[:b - a] * gain


for i, v in enumerate(voices):
    v = v / (np.abs(v).max() + 1e-6) * 0.85
    add(v, starts[i])
    add(v, starts[i] + 0.11, 0.22)
    add(v, starts[i] + 0.24, 0.12)
    if i == 6:  # the whisper: extra echo
        for k in range(1, 5):
            add(v, starts[i] + 0.35 * k, 0.3 / k)


def tone(f, dur, decay):
    x = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * f * x) * np.exp(-decay * x)


# elevator ding
add(tone(1568, 1.6, 3) + 0.5 * tone(2093, 1.6, 4), bounds[3], 0.22)
# door thud
x = np.arange(int(1.5 * SR)) / SR
thud = np.sin(2 * np.pi * (70 * np.exp(-3 * x) + 30) * x) * np.exp(-4 * x)
add(thud + 0.3 * rng_a.randn(len(x)) * np.exp(-12 * x), bounds[4], 0.7)
# heartbeat
tb = bounds[5]
while tb < bounds[7] + 4:
    add(tone(58, 0.35, 12), tb, 0.55)
    add(tone(52, 0.35, 14), tb + 0.22, 0.4)
    tb += 0.85
# riser + scream-ish burst into scene 6
x = np.arange(int(1.0 * SR)) / SR
add(np.sin(2 * np.pi * (200 + 1300 * x ** 2) * x) * x * 0.5, bounds[6] - 1.0, 0.18)
x = np.arange(int(0.7 * SR)) / SR
burst = rng_a.randn(len(x)) * np.exp(-5 * x)
burst = burst - np.convolve(burst, np.ones(20) / 20, mode="same")  # crude high-pass
add(burst, bounds[6], 0.55)
# phone ring
tr = bounds[7] + 0.3
while tr < TOTAL - 0.5:
    for k in range(2):
        x = np.arange(int(0.4 * SR)) / SR
        ring = (np.sin(2 * np.pi * 440 * x) + np.sin(2 * np.pi * 480 * x)) * 0.5
        add(ring * np.minimum(1, x * 80) * np.minimum(1, (0.4 - x) * 80), tr + k * 0.55, 0.12)
    tr += 2.6
# fade out
fo = int(1.5 * SR)
mix[-fo:] *= np.linspace(1, 0, fo)
mix = np.tanh(mix * 1.1) * 0.9
st = np.stack([mix, mix], axis=1)
wf = wave.open("mix.wav", "wb")
wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
wf.writeframes((st * 32767).astype(np.int16).tobytes()); wf.close()

# ---------- visuals ----------
F = lambda s: ImageFont.truetype(FONT, s)


def glow(im, rad=14, k=1.0):
    b = im.filter(ImageFilter.GaussianBlur(rad))
    a = np.clip(np.asarray(im, np.float32) + np.asarray(b, np.float32) * k, 0, 255)
    return Image.fromarray(a.astype(np.uint8))


def vgrad(c1, c2):
    a = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(c1)[None, None, :] * (1 - a) + np.array(c2)[None, None, :] * a
    return Image.fromarray(np.repeat(arr, W, 1).astype(np.uint8))


def bg_city():
    im = vgrad((6, 8, 20), (22, 26, 44))
    d = ImageDraw.Draw(im)
    r = random.Random(3)
    d.ellipse([380, 90, 450, 160], fill=(210, 210, 190))
    d.rectangle([50, 230, 490, H], fill=(8, 8, 12))
    for gx in range(6):
        for gy in range(16):
            x, y = 75 + gx * 68, 250 + gy * 44
            d.rectangle([x, y, x + 42, y + 26], fill=(205, 190, 110) if r.random() < 0.1 else (14, 16, 24))
    return im


def bg_elevator():
    im = Image.new("RGB", (W, H), (46, 50, 46))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 130], fill=(30, 32, 30))
    d.rectangle([0, 800, W, H], fill=(24, 24, 22))
    for x in range(0, W, 90):
        d.line([(x, 130), (x, 800)], fill=(36, 40, 36), width=3)
    d.rectangle([130, 250, 410, 790], fill=(95, 98, 92))
    d.rectangle([130, 250, 410, 790], outline=(25, 25, 25), width=6)
    d.line([(270, 250), (270, 790)], fill=(20, 20, 20), width=5)
    d.rectangle([200, 175, 340, 225], fill=(8, 8, 10))
    d.polygon([(262, 210), (278, 210), (270, 190)], fill=(200, 40, 30))
    d.rounded_rectangle([450, 360, 510, 640], 8, fill=(60, 62, 60))
    for k in range(6):
        d.ellipse([465, 380 + k * 40, 495, 410 + k * 40], fill=(210, 200, 120) if k == 5 else (30, 30, 30))
    d.polygon([(110, 130), (430, 130), (520, 800), (20, 800)], fill=None)
    d.rectangle([160, 70, 380, 110], fill=(235, 235, 210))
    return glow(im, 25, 0.6)


def corridor_bg():
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    l, t, r, b = 215, 340, 325, 480
    d.polygon([(0, 0), (W, 0), (r, t), (l, t)], fill=(30, 32, 30))
    d.polygon([(0, H), (W, H), (r, b), (l, b)], fill=(20, 22, 20))
    d.polygon([(0, 0), (l, t), (l, b), (0, H)], fill=(40, 44, 40))
    d.polygon([(W, 0), (r, t), (r, b), (W, H)], fill=(34, 38, 34))
    for y in range(t, b):
        c = int(60 + 40 * (y - t) / (b - t))
        d.line([(l, y), (r, y)], fill=(c, c + 6, c + 10))
    for u in (0.25, 0.5, 0.7):  # doors on the walls
        xl = l * u; top = t * u; bot = H - (H - b) * u
        h = bot - top
        d.polygon([(xl, top + h * .2), (xl + 24 * (1 - u) + 6, top + h * .25),
                   (xl + 24 * (1 - u) + 6, bot - 6), (xl, bot)], fill=(14, 12, 12))
    return im


CORR = corridor_bg()
CITY, ELEV = bg_city(), bg_elevator()
LIGHTS = [(0.32, 80), (0.58, 45), (0.78, 22)]


def corridor(figscale, open_p, rng, lights_on=True):
    im = CORR.copy()
    d = ImageDraw.Draw(im)
    if lights_on:
        for u, hw in LIGHTS:
            y = 340 * u
            if rng.random() < 0.85:
                d.rectangle([270 - hw, y - 6, 270 + hw, y + 6 + hw * .1], fill=(225, 230, 200))
    # figure
    hf = 62 * figscale
    fy = 478 + (figscale - 1) * 85
    cx = 270
    col = (3, 3, 4)
    sh = hf * 0.2
    d.polygon([(cx - sh, fy - hf * .82), (cx + sh, fy - hf * .82), (cx + sh * .8, fy), (cx - sh * .8, fy)], fill=col)
    d.line([(cx - sh, fy - hf * .8), (cx - sh * 1.5, fy - hf * .22)], fill=col, width=max(2, int(hf * .05)))
    d.line([(cx + sh, fy - hf * .8), (cx + sh * 1.5, fy - hf * .22)], fill=col, width=max(2, int(hf * .05)))
    hr = hf * 0.11
    hx, hy = cx + hf * .03, fy - hf * .92
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=col)
    for k in range(-3, 4):
        d.line([(hx + k * hr * .3, hy - hr * .5), (hx + k * hr * .5, hy + hr * 2.2)], fill=col, width=max(1, int(hf * .02)))
    if open_p < 1:
        e = 1 - open_p
        d.rectangle([0, 0, W / 2 * e, H], fill=(0, 0, 0))
        d.rectangle([W - W / 2 * e, 0, W, H], fill=(0, 0, 0))
    return im


def center_text(im, txt, size, fill, y, rad=0):
    d = ImageDraw.Draw(im)
    f = F(size)
    w = d.textlength(txt, font=f)
    d.text(((W - w) / 2, y), txt, font=f, fill=fill)


def zoom(im, s, cx=0.5, cy=0.5):
    if s <= 1.001:
        return im
    cw, ch = W / s, H / s
    x0 = (W - cw) * cx; y0 = (H - ch) * cy
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)


def scene_frame(i, p, ts, rng):
    """returns PIL image, shake level, flicker prob"""
    if i == 0:
        im = zoom(CITY, 1 + 0.25 * p, 0.5, 0.35)
        a = min(1, ts / 1.2) * (1 - max(0, (ts - 3.2) / 1.0)) if ts < 4.2 else 0
        if a > 0:
            ov = Image.new("RGB", (W, H), (0, 0, 0))
            center_text(ov, "十三階", 150, (190, 20, 20), 360)
            ov = glow(ov, 10, 1.0)
            arr = np.clip(np.asarray(im, np.float32) + np.asarray(ov, np.float32) * a, 0, 255)
            im = Image.fromarray(arr.astype(np.uint8))
        return im, 0, 0.02
    if i == 1:
        return zoom(ELEV, 1 + 0.18 * p, 0.5, 0.45), 0, 0.05
    if i == 2:
        im = Image.new("RGB", (W, H), (6, 6, 8))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([90, 330, 450, 630], 16, fill=(10, 4, 4), outline=(50, 50, 50), width=6)
        num = min(12, 1 + int(p * 12.5))
        center_text(im, str(num), 220, (230, 40, 30), 360)
        im = glow(im, 12, 0.9)
        return im, 1, 0.08 + 0.1 * p
    if i == 3:
        im = Image.new("RGB", (W, H), (6, 4, 6))
        center_text(im, "13", 300, (255, 30, 25), 300)
        im = glow(im, 20, 1.2)
        return zoom(im, 1 + 0.15 * p), 3, 0.2
    if i == 4:
        return zoom(corridor(1.0 + 0.4 * p, min(1, ts / 0.9), rng), 1 + 0.1 * p, 0.5, 0.5), 1, 0.12
    if i == 5:
        sc = [1.5, 1.9, 2.5, 3.3][min(3, int(p * 4))]
        return corridor(sc, 1, rng), 3, 0.25
    if i == 6:
        im = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(im)
        a = min(1, 0.25 + p)
        c = int(175 * a)
        d.ellipse([170, 270, 370, 560], fill=(c, c - 3, c - 8))
        d.ellipse([205, 380, 250, 440], fill=(0, 0, 0))
        d.ellipse([290, 380, 335, 440], fill=(0, 0, 0))
        mh = 20 + 70 * min(1, p * 1.5)
        d.ellipse([240, 480, 300, 480 + mh], fill=(0, 0, 0))
        im = im.filter(ImageFilter.GaussianBlur(2.5))
        return zoom(im, 1 + 0.5 * p, 0.5, 0.45), 4, 0.3
    # i == 7 : phone
    im = Image.new("RGB", (W, H), (4, 4, 6))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([110, 160, 430, 800], 36, fill=(18, 18, 22), outline=(70, 70, 76), width=5)
    d.rounded_rectangle([122, 176, 418, 784], 28, fill=(12, 12, 18))
    pulse = 0.5 + 0.5 * math.sin(ts * 6)
    for k in range(3):
        rr = 60 + 30 * ((ts * 1.2 + k / 3) % 1) * 2
        d.ellipse([270 - rr, 380 - rr, 270 + rr, 380 + rr], outline=(150, 20, 20), width=2)
    d.ellipse([230, 340, 310, 420], fill=(70, 70, 78))
    center_text(im, "着信中", 30, (170, 170, 175), 230)
    center_text(im, "十三階", 70, (240, 240, 240), 470)
    d.ellipse([160, 660, 230, 730], fill=(190, 30, 30))
    d.ellipse([310, 660, 380, 730], fill=(40, 170, 70))
    im = glow(im, 8, 0.4 + 0.3 * pulse)
    return im, 1 + int(ts * 5) % 2, 0.1


# ---------- subtitles ----------
def wrap(seg, n=13):
    chunks, cur = [], ""
    for ch in seg:
        cur += ch
        if ch in "、。" or len(cur) >= n:
            chunks.append(cur); cur = ""
    if cur: chunks.append(cur)
    rows, row = [], ""
    for c in chunks:
        if len(row) + len(c) <= n:
            row += c
        else:
            if row: rows.append(row)
            row = c
    if row: rows.append(row)
    return rows


subs = []  # (start, end, rows)
for i, tx in enumerate(lines):
    segs = [s + "。" for s in tx.split("。") if s]
    dur = len(voices[i]) / SR
    tot = sum(len(s) for s in segs)
    acc = starts[i]
    for s in segs:
        d_ = dur * len(s) / tot
        subs.append((acc, acc + d_ + 0.15, wrap(s)))
        acc += d_
SF = F(62)
CF = F(40)
vig = np.ones((H, W), np.float32)
yy, xx = np.mgrid[0:H, 0:W]
vig = np.clip(1.15 - 1.1 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 0.75 * 0.55, 0.15, 1)[:, :, None]

# ---------- render ----------
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                       "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-", "-i", "mix.wav",
                       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "30", "-preset", "medium", "-movflags", "+faststart",
                       "-c:a", "aac", "-b:a", "192k", "-shortest", "horror_short.mp4"], stdin=subprocess.PIPE)
nf = int(TOTAL * FPS)
rng = random.Random(7)
nrng = np.random.RandomState(5)
for fidx in range(nf):
    t = fidx / FPS
    i = max(k for k in range(N) if bounds[k] <= t + 1e-9)
    ts = t - bounds[i]
    p = ts / (bounds[i + 1] - bounds[i])
    im, shake, fp = scene_frame(i, p, ts, rng)
    a = np.asarray(im, np.float32)
    if shake:
        dx, dy = rng.randint(-shake * 4, shake * 4), rng.randint(-shake * 4, shake * 4)
        a = np.roll(a, (dy, dx), (0, 1))
    f = 1.0
    if rng.random() < fp:
        f = rng.uniform(0.1, 0.55)
    if ts < 0.12 and i > 0:
        f *= 0.3
    a = a * f * vig
    a = a * np.array([0.92, 1.0, 1.05], np.float32) if i not in (3, 7) else a
    if i >= 5 and rng.random() < 0.12:  # glitch
        a[:, :, 0] = np.roll(a[:, :, 0], rng.randint(6, 18), 1)
        y0 = rng.randint(0, H - 80); hh = rng.randint(10, 70)
        a[y0:y0 + hh] = np.roll(a[y0:y0 + hh], rng.randint(-40, 40), 1)
    a += nrng.normal(0, 13, (H, W, 1)).astype(np.float32)
    # fade in / out
    if t < 0.8: a *= t / 0.8
    if t > TOTAL - 1.5: a *= max(0, (TOTAL - t) / 1.5)
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((OW, OH), Image.BICUBIC)
    d = ImageDraw.Draw(img)
    for s0, s1, rows in subs:
        if s0 <= t < s1:
            y = 1480
            for r_ in rows:
                w_ = d.textlength(r_, font=SF)
                d.text(((OW - w_) / 2, y), r_, font=SF, fill=(235, 235, 235), stroke_width=5, stroke_fill=(0, 0, 0))
                y += 82
            break
    if t > TOTAL - 4.2:
        al = min(1, (t - (TOTAL - 4.2)) / 0.8) * max(0, min(1, (TOTAL - 0.3 - t) / 0.6))
        c = int(210 * al)
        for k, txt in enumerate(["ナレーション", "VOICEVOX:四国めたん"]):
            w_ = d.textlength(txt, font=CF)
            d.text(((OW - w_) / 2, 1810 + k * 50), txt, font=CF, fill=(c, c, c))
    ff.stdin.write(img.tobytes())
ff.stdin.close(); ff.wait()
print("done")
