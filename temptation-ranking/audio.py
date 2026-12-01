# -*- coding: utf-8 -*-
"""音声トラックを丸ごと合成する:ナレーション(VOICEVOX:ずんだもん)+ 自作BGM + 効果音。
timeline.js を読み、映像と同じ小節割り(140BPM)で音を置くので、発表の瞬間と音がぴったり揃う。
BGM と効果音は numpy だけで合成している(外部音源なし)。
使い方: python3 audio.py            → output/mix.wav と output/subtitles_ja.srt を書き出す
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  *.vvm を置いたディレクトリ(ずんだもんは 0.vvm)
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ(省略時は pyopenjtalk 同梱のもの)
  VOICEVOX_STYLE スタイルID(既定 3 = ずんだもん ノーマル)
"""
import os, io, json, wave, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
SR = 48000

src = open(os.path.join(HERE, 'timeline.js'), encoding='utf-8').read()
TL = json.loads(src[src.index('{'):src.rindex('}') + 1])
BEAT = 60.0 / TL['bpm']
BAR = BEAT * 4
SCENES = []
_t = 0.0
for sc in TL['scenes']:
    SCENES.append(dict(sc, start=_t, reveal=sc.get('revealBars', 0) * BAR))
    _t += sc['bars'] * BAR
TOTAL = _t
N = int(TOTAL * SR)
rng = np.random.default_rng(5)


def midi(n): return 440.0 * 2 ** ((n - 69) / 12)

def place(buf, t, sig, g=1.0):
    s = int(round(t * SR))
    if s < 0: sig = sig[-s:]; s = 0
    e = min(s + len(sig), len(buf))
    if e > s: buf[s:e] += sig[:e - s] * g

def tarr(dur): return np.arange(int(dur * SR)) / SR

def fade(x, a=0.003, r=0.02):
    na, nr = min(int(a * SR), len(x) // 2), min(int(r * SR), len(x) // 2)
    x = x.copy(); x[:na] *= np.linspace(0, 1, na); x[len(x) - nr:] *= np.linspace(1, 0, nr)
    return x

def hp(x, k=1):
    """1 次差分によるハイパス(k 回)"""
    for _ in range(k): x = np.diff(x, prepend=0.0)
    return x

def lp(x, n):
    return np.convolve(x, np.ones(n) / n, mode='same')

def norm(x, peak=1.0): return x / (np.max(np.abs(x)) + 1e-9) * peak


# ============================================================ 楽器
def harmonic(freq, dur, weights, vib=0.0):
    """倍音加算(帯域制限つき)。weights(h) が h 次倍音の振幅を返す"""
    t = tarr(dur)
    ph = 2 * np.pi * freq * t
    if vib: ph = 2 * np.pi * freq * np.cumsum(1 + vib * np.sin(2 * np.pi * 6 * t) * np.clip((t - 0.08) / 0.1, 0, 1)) / SR
    sig = np.zeros(len(t))
    h = 1
    while h * freq < 15000 and h <= 40:
        w = weights(h, h * freq)
        if w: sig += w * np.sin(h * ph)
        h += 1
    return sig

_cache = {}
def cached(fn):
    def w(*a):
        k = (fn.__name__,) + a
        if k not in _cache: _cache[k] = fn(*a)
        return _cache[k]
    return w

@cached
def lead(m, dur):   # チップチューン風のパルス波リード
    x = harmonic(midi(m), dur, lambda h, f: (2 / (h * np.pi)) * np.sin(np.pi * h * 0.25) / (1 + (f / 9000) ** 2), vib=0.004)
    t = tarr(dur)[:len(x)]
    env = 0.62 + 0.38 * np.exp(-t / 0.05)
    return fade(x * env, 0.004, 0.04)

@cached
def bass(m, dur):
    f = midi(m)
    x = harmonic(f, dur, lambda h, fr: (1 / h) / (1 + (fr / 700) ** 2)) + 0.6 * np.sin(2 * np.pi * f * tarr(dur))
    return fade(x * np.exp(-tarr(dur) / 0.22), 0.004, 0.03)

@cached
def stab(notes, dur=0.16):   # 裏拍のコード
    x = sum(harmonic(midi(m), dur, lambda h, f: (1 / h if h % 2 else 0) / (1 + (f / 5000) ** 2)) for m in notes)
    return fade(x * np.exp(-tarr(dur) / 0.06), 0.003, 0.02)

@cached
def brass(m, dur):   # ファンファーレ用
    x = harmonic(midi(m), dur, lambda h, f: (1 / h) / (1 + (f / 3200) ** 2), vib=0.003)
    t = tarr(dur)[:len(x)]
    return fade(x * (0.75 + 0.25 * np.exp(-t / 0.12)), 0.018, 0.08)

@cached
def bell(m, dur=0.7):
    f = midi(m); t = tarr(dur)
    x = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t / 0.08) + 0.2 * np.sin(2 * np.pi * 4.1 * f * t) * np.exp(-t / 0.04)
    return fade(x * np.exp(-t / 0.18), 0.002, 0.05)

def kick(f0=165.0, f1=46.0, dur=0.32, decay=0.13):
    t = tarr(dur)
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / decay)
    x[:200] += lp(rng.standard_normal(200), 4) * np.linspace(0.5, 0, 200)
    return fade(x, 0.001, 0.03)

def snare(dur=0.2):
    t = tarr(dur)
    nz = hp(rng.standard_normal(len(t))) * 0.5 * np.exp(-t / 0.055)
    return fade(nz + 0.7 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04), 0.001, 0.02)

def clap(dur=0.18):
    t = tarr(dur); x = np.zeros(len(t))
    for d in (0.0, 0.011, 0.022):
        s = int(d * SR); tt = t[:len(t) - s]
        x[s:] += hp(lp(rng.standard_normal(len(tt)), 3)) * np.exp(-tt / (0.012 if d < 0.02 else 0.06))
    return fade(x, 0.001, 0.02)

def hat(decay=0.022, dur=0.09):
    t = tarr(dur)
    return fade(hp(rng.standard_normal(len(t)), 2) * 0.25 * np.exp(-t / decay), 0.0005, 0.01)

def crash(dur=1.9):
    t = tarr(dur)
    x = hp(rng.standard_normal(len(t))) * (0.8 * np.exp(-t / 0.45) + 0.2 * np.exp(-t / 0.05))
    return fade(x, 0.001, 0.2)

def riser(dur):   # 盛り上げ用の上昇ノイズ
    t = tarr(dur); k = t / dur
    nz = hp(rng.standard_normal(len(t))) * 0.35 * k ** 2.2
    sw = np.sin(2 * np.pi * np.cumsum(260 * 2 ** (2.6 * k)) / SR) * 0.3 * k ** 1.5
    return fade(nz + sw, 0.01, 0.012)

def timpani(m, dur=0.9):
    f = midi(m); t = tarr(dur)
    x = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.25 * np.exp(-t / 0.03))) / SR) + 0.35 * np.sin(2 * np.pi * 1.5 * f * t) * np.exp(-t / 0.15)
    return fade(x * np.exp(-t / 0.3), 0.002, 0.05)

# ---- 効果音
def sfx_pop(f0=320.0, f1=1150.0, dur=0.085):
    t = tarr(dur)
    f = f0 * (f1 / f0) ** (t / dur)
    return fade(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.05), 0.002, 0.02)

def sfx_slam():   # テロップを叩きつける「ドン」
    x = kick(120, 36, 0.4, 0.16) * 1.0
    t = tarr(0.12)
    x[:len(t)] += lp(rng.standard_normal(len(t)), 24) * 1.6 * np.exp(-t / 0.03)
    return x

def sfx_whoosh(dur=0.32):
    t = tarr(dur); k = t / dur
    nz = lp(hp(rng.standard_normal(len(t))), 6)
    return nz * np.sin(np.pi * k) ** 2 * (0.4 + 0.6 * k)

def sfx_tick(f):
    t = tarr(0.035)
    return fade(np.sin(2 * np.pi * f * t) * np.exp(-t / 0.012), 0.001, 0.008)

def sfx_ding():
    return bell(91, 1.0) + 0.7 * bell(96, 1.0)

def comb(x, delay, g):
    y = x.copy()
    for s in range(delay, len(y), delay):
        e = min(s + delay, len(y)); y[s:e] += g * y[s - delay:e - delay]
    return y

def reverb(x, mix=0.2):
    wet = sum(comb(x, d, g) for d, g in ((1687, 0.62), (2053, 0.6), (2411, 0.58))) / 3
    return (1 - mix) * x + mix * wet


# ============================================================ BGM(Cメジャー → 1位発表から Dメジャーに転調)
# コード = (ベース音, 裏拍の和音)
C_ = (36, (60, 64, 67)); Am = (33, (57, 60, 64)); F_ = (41, (57, 60, 65)); G_ = (43, (59, 62, 67))
MEL_A = [[76, 76, 79, 76, 84, 0, 81, 79], [81, 81, 84, 81, 88, 0, 86, 84], [81, 84, 89, 0, 91, 0, 86, 83]]
MEL_B = [[84, 0, 79, 84, 0, 79, 84, 88], [81, 0, 76, 81, 0, 76, 81, 84], [89, 88, 86, 84, 86, 0, 91, 0]]
PROG3 = [[C_] * 4, [Am] * 4, [F_, F_, G_, G_]]

drm = np.zeros(N); bas = np.zeros(N); chd = np.zeros(N); led = np.zeros(N); fx = np.zeros(N)
KICK, SNARE, CLAP, HAT, OHAT, CRASH = kick(), snare(), clap(), hat(), hat(0.07, 0.2), crash()

def groove_bar(t0, chords, mel, key=0, fill=False):
    for b in range(4):
        tb = t0 + b * BEAT; root, triad = chords[b]
        place(drm, tb, KICK, 1.0)
        if b in (1, 3): place(drm, tb, SNARE, 0.75); place(drm, tb, CLAP, 0.35)
        for s in range(4):
            place(drm, tb + s * BEAT / 4, OHAT if s == 2 else HAT, 0.55 if s == 2 else (0.5 if s == 0 else 0.28))
        place(bas, tb, bass(root + key, BEAT * 0.46), 1.0)
        place(bas, tb + BEAT / 2, bass(root + 12 + key, BEAT * 0.42), 0.8)
        place(chd, tb + BEAT / 2, stab(tuple(m + key for m in triad)), 1.0)
    if fill:   # 小節の後半にスネアのフィル
        for s in range(8): place(drm, t0 + 2 * BEAT + s * BEAT / 4, SNARE, 0.35 + 0.06 * s)
    for i, m in enumerate(mel):
        if m: place(led, t0 + i * BEAT / 2, lead(m + key, BEAT * 0.46), 1.0)

def roll(t0, dur, silence=0.0):
    """スネアロール(前半 16 分 → 後半 32 分、だんだん強く)+ 上昇ノイズ。silence 秒ぶんだけ直前を無音にする"""
    end = t0 + dur - silence
    t = t0
    while t < end - 0.01:
        k = (t - t0) / dur
        place(drm, t, SNARE, 0.16 + 0.62 * k ** 1.4)
        t += BEAT / 4 if k < 0.5 else BEAT / 8
    place(fx, t0, riser(dur - silence), 0.9)

def hit(t, key=0, big=False):
    """発表の瞬間:シンバル+和音+きらきら上昇"""
    place(drm, t, CRASH, 0.9 if big else 0.7)
    place(chd, t, stab(tuple(m + key for m in (48, 60, 64, 67, 72)), 0.5), 1.6)
    for i, m in enumerate((84, 88, 91, 96, 100) if big else (84, 88, 91, 96)):
        place(fx, t + i * BEAT / 8, bell(m + key), 0.5)

for sc in SCENES:
    t0 = sc['start']
    if sc['id'] == 'intro':
        place(drm, t0, CRASH, 0.6)
        groove_bar(t0, [C_] * 4, MEL_A[0])
        groove_bar(t0 + BAR, [G_] * 4, [83, 83, 86, 83, 91, 0, 0, 0], fill=True)
    elif sc['id'] == 'rank' and sc['rank'] != 1:
        place(drm, t0, KICK, 1.0); place(bas, t0, bass(31, BEAT * 1.8), 1.0)   # ドラムロールの小節
        roll(t0, BAR)
        mel = MEL_A if sc['rank'] % 2 else MEL_B
        hit(t0 + BAR)
        for b in range(3): groove_bar(t0 + (1 + b) * BAR, PROG3[b], mel[b], fill=(b == 2 and sc['rank'] == 2))
    elif sc['id'] == 'rank':
        # 1位:2 小節ためる(ティンパニ+長いロール)→ 一瞬の無音 → 転調してファンファーレ
        for b in range(8):
            if t0 + b * BEAT < t0 + 2 * BAR - 0.4: place(bas, t0 + b * BEAT, timpani(33 if b % 2 == 0 else 45), 0.9)
        roll(t0, 2 * BAR, silence=0.3)
        r = t0 + 2 * BAR; key = 2
        hit(r, key, big=True)
        prog = [[C_] * 4, [Am] * 4, [F_] * 4, [G_] * 4]
        mel = [MEL_A[0], MEL_A[1], [81, 84, 89, 84, 81, 84, 89, 0], [83, 86, 91, 86, 83, 86, 91, 93]]
        for b in range(4): groove_bar(r + b * BAR, prog[b], mel[b], key, fill=(b == 3))
        for dt, m, d in ((0, 74, 0.2), (BEAT * 0.5, 74, 0.1), (BEAT * 0.75, 74, 0.1), (BEAT, 78, 0.2), (BEAT * 1.5, 81, 0.2), (BEAT * 2, 86, BEAT * 1.9)):
            for o, g in ((0, 1.0), (-12, 0.6)): place(fx, r + dt, brass(m + o, d), 0.42 * g)
    else:
        key = 2
        place(drm, t0, CRASH, 0.6)
        groove_bar(t0, [C_] * 4, MEL_B[0], key)
        groove_bar(t0 + BAR, [F_, F_, G_, G_], MEL_B[2], key, fill=True)
        e = t0 + 2 * BAR   # 最後の「ジャン!」
        place(drm, e, KICK, 1.2); place(drm, e, CRASH, 1.0); place(drm, e, SNARE, 0.8)
        place(bas, e, bass(38, 1.4), 1.2)
        for m in (62, 66, 69, 74, 78, 81, 86): place(fx, e, brass(m, 1.5) * np.exp(-tarr(1.5)[:len(brass(m, 1.5))] / 0.7), 0.2)
        for i, m in enumerate((86, 90, 93, 98, 102)): place(fx, e + i * BEAT / 8, bell(m, 1.0), 0.5)

# ============================================================ 効果音(render.html の演出タイミングと対応)
sfx = np.zeros(N)
POP, SLAM, WHOOSH, DING = sfx_pop(), sfx_slam(), sfx_whoosh(), sfx_ding()
for sc in SCENES:
    t0 = sc['start']
    if t0 > 0: place(sfx, t0 - 0.06, WHOOSH, 0.5)
    if sc['id'] == 'intro':
        for dt in (0.3, 0.6, 1.3): place(sfx, t0 + dt, SLAM, 0.8)
        place(sfx, t0 + 0.9, WHOOSH, 0.5)
        for i in range(5): place(sfx, t0 + 1.5 + i * 0.1, sfx_pop(300 + i * 60, 1000 + i * 150), 0.5)
    elif sc['id'] == 'rank':
        first = sc['rank'] == 1
        call = 1.0 if first else 0.08
        place(sfx, t0 + call, SLAM, 0.9); place(sfx, t0 + call + 0.25, POP, 0.45)
        r = t0 + sc['reveal']
        place(sfx, r + 0.02, POP, 0.6); place(sfx, r + 0.24, SLAM, 1.0); place(sfx, r + 1.5, POP, 0.6)
        for i in range(15):   # ゲージが伸びる音
            place(sfx, r + 3.0 + 0.9 * (1 - (1 - i / 15) ** 1.6), sfx_tick(700 * 2 ** (i / 15 * (1.3 if first else 1.0))), 0.4)
        place(sfx, r + 3.9, DING, 0.5)
        if first:
            place(sfx, r + 0.45, sfx_pop(900, 300, 0.4), 0.3)   # 王冠が落ちてくる
            place(sfx, r + 0.82, bell(98, 0.6), 0.45)
            place(sfx, r + 4.0, sfx_pop(500, 2400, 0.28), 0.5)  # ゲージ振り切れ
            place(sfx, r + 4.25, SLAM, 1.1); place(sfx, r + 4.25, CRASH, 0.35)
    else:
        place(sfx, t0 + 0.2, SLAM, 0.8)
        for i in range(5): place(sfx, t0 + 0.55 + i * 0.1, sfx_pop(360 + i * 70, 1000 + i * 180), 0.45)
        place(sfx, t0 + 1.75, POP, 0.6)


# ============================================================ ナレーション
class VoicevoxEngine:
    def __init__(self):
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        d = os.environ.get('VOICEVOX_DICT')
        if not d:
            import pyopenjtalk
            pyopenjtalk.g2p('あ')   # 辞書が無ければここでダウンロードされる
            d = os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')
        ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
            '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
        self.synth = Synthesizer(ort, OpenJtalk(d))
        for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
            with VoiceModelFile.open(f) as m: self.synth.load_voice_model(m)
        self.style = int(os.environ.get('VOICEVOX_STYLE', '3'))
        print('engine: VOICEVOX', next((c.name + '/' + st.name) for c in self.synth.metas() for st in c.styles if st.id == self.style))
    def __call__(self, text, speed):
        q = self.synth.create_audio_query(text, self.style)
        q.speed_scale = speed; q.intonation_scale = 1.35; q.pre_phoneme_length = 0.03; q.post_phoneme_length = 0.08
        with wave.open(io.BytesIO(self.synth.synthesis(q, self.style))) as w:
            sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
        n = int(len(x) * SR / sr)
        return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)

# (開始秒, この時刻までに言い終える, 読み上げ文, 字幕用の表記)
SUB = {'ゼロ円': '0円', '二倍': '2倍', '一本': '1本', '一時間': '1時間', '五分': '5分', '第1位は!': '第1位は…', 'そして': 'そして…'}
def sub(text):
    for a, b in SUB.items(): text = text.replace(a, b)
    return text
LINES = []
for sc in SCENES:
    t0, end = sc['start'], sc['start'] + sc['bars'] * BAR
    if sc['id'] == 'rank':
        it = TL['items'][str(sc['rank'])]; r = t0 + sc['reveal']
        calls = it['call']
        for i, (dt, text) in enumerate(calls):
            LINES.append((t0 + dt, t0 + calls[i + 1][0] if i + 1 < len(calls) else r - 0.1, text))
        LINES.append((r + it['line'][0], end - 0.15, it['line'][1]))
    else:
        for dt, text in sc['voice']: LINES.append((t0 + dt, end - 0.05 if sc['id'] == 'intro' else t0 + 2 * BAR - 0.3, text))   # 最後の「ジャン!」の前に言い終える

engine = VoicevoxEngine()
voice = np.zeros(N); cues = []
for start, limit, text in LINES:
    speed = 1.15
    for _ in range(5):
        x = engine(text, speed)
        idx = np.where(np.abs(x) > 0.004)[0]
        x = x[max(0, idx[0] - 600): idx[-1] + 2400]
        if start + len(x) / SR <= limit + 0.25: break
        speed = min(speed * 1.06, 1.45)
    x = fade(x / (np.max(np.abs(x)) + 1e-9) * 0.9, 0.005, 0.03)
    place(voice, start, x)
    cues.append((start, start + len(x) / SR, sub(text)))
    print(f'{start:6.2f}–{start + len(x) / SR:6.2f}s (limit {limit:6.2f})  speed={speed:.2f}  {text}')

def ts(t):
    return f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(round(t % 1 * 1000)) % 1000:03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, (a, b, text) in enumerate(cues, 1): f.write(f'{i}\n{ts(a)} --> {ts(min(b + 0.15, TOTAL))}\n{text}\n\n')


# ============================================================ ミックス
music = 0.95 * norm(drm) + 0.62 * norm(bas) + 0.26 * norm(chd) + 0.34 * reverb(norm(led), 0.18) + 0.5 * reverb(norm(fx), 0.25)
music = norm(music, 0.9)
# ナレーション中は BGM を下げる(ダッキング)
hop = SR // 50
rms = np.sqrt(np.mean(voice[:N // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms): envl[i] = max(v, (envl[i - 1] if i else 0.0) * 0.93)
speech = np.clip(np.pad(np.repeat(envl, hop), (0, N - len(envl) * hop)) / 0.05, 0, 1)
gain = lp(0.62 - 0.45 * speech, SR // 12)
mix = 1.0 * voice + music * gain + 0.42 * norm(sfx)
mix = np.tanh(mix * 1.1) / np.tanh(1.1)            # やわらかいリミッター
mix[-int(0.25 * SR):] *= np.linspace(1, 0, int(0.25 * SR))
mix = norm(mix, 0.95)

def db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
sp = speech > 0.5
print(f'RMS  voice(発話中) {db(voice[sp]):.1f} dB / BGM(発話中) {db((music * gain)[sp]):.1f} dB / BGM(それ以外) {db((music * gain)[~sp]):.1f} dB')

def write(name, x):
    with wave.open(os.path.join(OUT, name), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    print('wrote', os.path.join(OUT, name))
write('mix.wav', mix); write('bgm.wav', norm(music, 0.9)); write('narration.wav', voice)
print(f'total {TOTAL:.2f}s')
