import json, os, subprocess, urllib.request, urllib.parse, wave, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = "/tmp/claude-0/s/396497413467/scratchpad/build"
os.makedirs(OUT, exist_ok=True)
FONT = "/usr/share/fonts/truetype/ipafont-gothic/ipag.ttf"
if not os.path.exists(FONT):
    FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
W, H, FPS, SR = 1080, 1920, 30, 24000
ZUNDA = 3  # ずんだもん ノーマル

scenes = [
    dict(kind="title", text="社会的地位が高い職業ランキング、トップ10を発表するのだ！"),
    dict(kind="rank", n=10, job="歯科医師・薬剤師\n建築士", why="国家資格のプロ", text="第10位は、歯科医師や薬剤師、建築士なのだ。国家資格のプロなのだ。"),
    dict(kind="rank", n=9, job="パイロット", why="高度な技能と高収入", text="第9位、パイロット。高い技能と高収入なのだ！"),
    dict(kind="rank", n=8, job="公認会計士\n弁理士", why="難関資格の専門職", text="第8位、公認会計士と弁理士。難関資格の専門職なのだ。"),
    dict(kind="rank", n=7, job="キャリア官僚", why="国の政策を動かす", text="第7位、キャリア官僚。国の政策を動かすのだ。"),
    dict(kind="rank", n=6, job="国会議員", why="政治的な権力", text="第6位、国会議員。政治の力を持っているのだ。"),
    dict(kind="rank", n=5, job="大学教授", why="学術的な権威", text="第5位、大学教授。学問の権威なのだ。"),
    dict(kind="rank", n=4, job="弁護士・検察官", why="法律のスペシャリスト", text="第4位、弁護士と検察官。法律のスペシャリストなのだ。"),
    dict(kind="rank", n=3, job="大企業の\n社長・役員", why="経済への影響力", text="第3位、大企業の社長や役員。経済への影響力がすごいのだ！"),
    dict(kind="rank", n=2, job="医師", why="命を救う高度専門職", text="第2位、医師。人の命を救う、尊敬される仕事なのだ。"),
    dict(kind="rank", n=1, job="裁判官", why="国の司法を担う最高峰", text="そして第1位は……裁判官なのだ！国の司法を担う、最高峰の職業なのだ！"),
    dict(kind="outro", text="共通点は、難しい資格と、高い専門性なのだ。参考になったら、フォローしてほしいのだ！"),
]

def tts(text, path):
    q = urllib.parse.urlencode({"text": text, "speaker": ZUNDA})
    req = urllib.request.Request(f"http://127.0.0.1:50021/audio_query?{q}", method="POST")
    aq = json.load(urllib.request.urlopen(req))
    aq["speedScale"] = 1.15; aq["outputSamplingRate"] = SR
    aq["prePhonemeLength"] = 0.05; aq["postPhonemeLength"] = 0.1
    req = urllib.request.Request(f"http://127.0.0.1:50021/synthesis?speaker={ZUNDA}",
                                 data=json.dumps(aq).encode(), headers={"Content-Type": "application/json"})
    open(path, "wb").write(urllib.request.urlopen(req).read())
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768

# ---- voice track ----
GAP = 0.35
voice, t = [], 0.0
for i, s in enumerate(scenes):
    a = tts(s["text"], f"{OUT}/v{i}.wav")
    s["start"] = t
    s["dur"] = len(a) / SR + GAP
    voice.append(np.concatenate([a, np.zeros(int(GAP * SR), np.float32)]))
    t += s["dur"]
voice = np.concatenate(voice)
total = len(voice) / SR + 1.0
voice = np.concatenate([voice, np.zeros(int(1.0 * SR), np.float32)])
print("total sec", total)

# ---- original BGM (synthesized) ----
bpm = 128; beat = 60 / bpm
n = len(voice); tt = np.arange(n) / SR
def note(f): return 440 * 2 ** ((f - 69) / 12)
prog = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]  # C G Am F
bgm = np.zeros(n, np.float32)
step = beat / 2  # 8th notes
for k in range(int(total / step) + 1):
    st = k * step; i0 = int(st * SR); i1 = min(n, int((st + step) * SR))
    if i0 >= n: break
    seg = np.arange(i1 - i0) / SR
    chord = prog[(k // 8) % 4]
    # arpeggio (soft square-ish)
    f = note(chord[k % 3] + 12)
    env = np.exp(-seg * 9)
    bgm[i0:i1] += 0.10 * np.tanh(3 * np.sin(2 * np.pi * f * seg)) * env
    # bass on each 8th
    fb = note(chord[0] - 24)
    bgm[i0:i1] += 0.16 * np.sin(2 * np.pi * fb * seg) * np.exp(-seg * 4)
    # kick on beats, hat on offbeats
    if k % 2 == 0:
        kf = 50 + 90 * np.exp(-seg * 30)
        bgm[i0:i1] += 0.35 * np.sin(2 * np.pi * np.cumsum(kf) / SR) * np.exp(-seg * 12)
    else:
        rng = np.random.default_rng(k)
        bgm[i0:i1] += 0.05 * rng.standard_normal(i1 - i0) * np.exp(-seg * 60)
# pad
for k in range(int(total / (beat * 4)) + 1):
    st = k * beat * 4; i0 = int(st * SR); i1 = min(n, int((st + beat * 4) * SR))
    if i0 >= n: break
    seg = np.arange(i1 - i0) / SR
    for m in prog[k % 4]:
        bgm[i0:i1] += 0.035 * np.sin(2 * np.pi * note(m) * seg) * np.minimum(1, seg * 4)
fade = np.ones(n); fl = int(1.5 * SR); fade[-fl:] = np.linspace(1, 0, fl); fade[:int(0.3*SR)] = np.linspace(0, 1, int(0.3*SR))
bgm *= fade
# ducking under voice
envv = np.convolve(np.abs(voice), np.ones(2400) / 2400, mode="same")
duck = np.where(envv > 0.01, 0.45, 1.0)
duck = np.convolve(duck, np.ones(4800) / 4800, mode="same")
mix = voice * 1.0 + bgm * 0.55 * duck
mix = mix / max(1e-6, np.abs(mix).max()) * 0.92
with wave.open(f"{OUT}/mix.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())

# ---- visuals ----
def F(sz): return ImageFont.truetype(FONT, sz)
BG = Image.new("RGB", (W, H))
d = ImageDraw.Draw(BG)
for y in range(H):
    r = y / H
    d.line([(0, y), (W, y)], fill=(int(20 + 15 * r), int(60 + 70 * r), int(40 + 30 * r)))
for x in range(-H, W, 90):
    d.line([(x, 0), (x + H, H)], fill=(255, 255, 255, 0), width=1)
BG = Image.blend(BG, Image.new("RGB", (W, H), (30, 90, 50)), 0.15)

def ctext(d, y, txt, font, fill, stroke=8, sc=(20, 40, 20)):
    for j, line in enumerate(txt.split("\n")):
        bb = d.textbbox((0, 0), line, font=font, stroke_width=stroke)
        x = (W - (bb[2] - bb[0])) / 2
        d.text((x, y + j * (font.size * 1.2)), line, font=font, fill=fill, stroke_width=stroke, stroke_fill=sc)

def wrap(txt, per=14):
    out, cur = [], ""
    for ch in txt:
        cur += ch
        if len(cur) >= per and ch in "、。！…":
            out.append(cur); cur = ""
        elif len(cur) >= per + 4:
            out.append(cur); cur = ""
    if cur: out.append(cur)
    return "\n".join(out)

def ease(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3

def frame(t):
    s = next((s for s in reversed(scenes) if t >= s["start"]), scenes[0])
    lt = t - s["start"]
    im = BG.copy(); d = ImageDraw.Draw(im)
    # header
    d.rectangle([0, 0, W, 210], fill=(15, 40, 20))
    ctext(d, 50, "社会的地位が高い職業", F(64), (255, 255, 255), 4)
    ctext(d, 130, "ランキング TOP10", F(50), (150, 230, 120), 3)
    if s["kind"] == "title":
        p = ease(lt / 0.6)
        ctext(d, 650 - 80 * (1 - p), "社会的地位が\n高い職業", F(120), (255, 255, 255), 10)
        ctext(d, 1000, "ランキング", F(140), (255, 230, 80), 12, (120, 60, 0))
        ctext(d, 1220, "TOP 10", F(160), (150, 240, 120), 12)
    elif s["kind"] == "rank":
        nn = s["n"]
        col = {1: (255, 215, 60), 2: (220, 225, 235), 3: (230, 150, 80)}.get(nn, (150, 240, 120))
        p = ease(lt / 0.35)
        sz = int(260 * (0.5 + 0.5 * p))
        ctext(d, 420 - sz // 2 + 130, f"第{nn}位", F(sz), col, 14, (30, 30, 30))
        p2 = ease((lt - 0.25) / 0.4)
        if p2 > 0:
            box = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(box)
            bd.rounded_rectangle([70, 780, W - 70, 1250], 40, fill=(255, 255, 255, int(235 * p2)))
            im.paste(box, (0, 0), box); d = ImageDraw.Draw(im)
            lines = s["job"].count("\n") + 1
            fs = 120 if lines == 1 and len(s["job"]) <= 6 else 96
            y0 = 1015 - (lines * fs * 1.2) / 2
            ctext(d, y0 + 40 * (1 - p2), s["job"], F(fs), (25, 70, 30), 0)
        p3 = ease((lt - 0.6) / 0.4)
        if p3 > 0:
            ctext(d, 1300 + 30 * (1 - p3), "▶ " + s["why"], F(66), (255, 255, 255), 6)
        # progress dots
        for k in range(10):
            x = 140 + k * 89; filled = (10 - k) >= nn
            d.ellipse([x - 18, 1790 - 18, x + 18, 1790 + 18], fill=(150, 240, 120) if filled else (60, 90, 60))
    else:
        ctext(d, 520, "共通点", F(110), (255, 230, 80), 10, (120, 60, 0))
        items = ["難関の資格・学歴", "高い専門性", "高い収入", "社会への影響力"]
        for k, it in enumerate(items):
            p = ease((lt - 0.3 * k) / 0.4)
            if p > 0: ctext(d, 720 + k * 150 + 30 * (1 - p), "◎ " + it, F(80), (255, 255, 255), 6)
        if lt > 3.2: ctext(d, 1380, "フォローしてね！", F(100), (150, 240, 120), 10)
    # subtitle
    sub = wrap(s["text"])
    nl = sub.count("\n") + 1
    d.rounded_rectangle([40, 1500, W - 40, 1500 + 40 + nl * 66], 24, fill=(0, 0, 0))
    ctext(d, 1520, sub, F(54), (255, 255, 255), 0)
    d.text((W - 360, H - 60), "VOICEVOX:ずんだもん", font=F(34), fill=(220, 240, 220))
    return im

nf = int(total * FPS)
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-i", f"{OUT}/mix.wav", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
                       "/home/user/test/shokugyo_ranking_short.mp4"], stdin=subprocess.PIPE)
for fi in range(nf):
    ff.stdin.write(frame(fi / FPS).tobytes())
ff.stdin.close(); ff.wait()
print("done", nf)
