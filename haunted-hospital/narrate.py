# -*- coding: utf-8 -*-
"""探索者のナレーション(小声)を合成し、output/narration.wav と字幕タイミング output/cues.json を書き出す。
既定は Kokoro-82M(hexgrad/Kokoro-82M, Apache-2.0)の日本語男性ボイス jm_kumo。
深夜の探索動画らしく、元の声に「息」の成分(スペクトル包絡 × 雑音)を少し重ねて小声にする。
Kokoro が使えない環境では Open JTalk(pyopenjtalk-plus)にフォールバックし、強めのささやき声に加工する。
使い方: python3 narrate.py
環境変数:
  NARRATOR_VOICE  Kokoro のボイス(既定 jm_kumo。女性: jf_alpha / jf_gongitsune / jf_nezumi / jf_tebukuro)
  NARRATOR_BREATH 息の成分の割合 0〜1(既定 0.3。0 で通常の声、1 で完全なささやき声)
  NARRATOR_ENGINE kokoro / openjtalk(既定 kokoro)
"""
import os, sys, json, wave, types, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
SR = 48000
TOTAL = 77.0

# (開始秒, 使える長さ秒, 読み上げ用テキスト, 字幕, 大声フラグ)  render.html のタイムラインと対応
SCRIPT = [
    (1.0, 5.4, '午前二時。山奥の、閉鎖された病院に来ています。',
     '午前2時。山奥の、閉鎖された病院に来ています。', False),
    (8.0, 7.8, '三十年前に閉鎖された療養所で、夜になると、廊下の奥から足音が聞こえるそうです。',
     '30年前に閉鎖された療養所で、夜になると、廊下の奥から足音が聞こえるそうです。', False),
    (16.4, 8.6, '中、かなり荒れてますね。カルテが散らばってる。あれ、車椅子が、そのまま残ってる。',
     '中、かなり荒れてますね。カルテが散らばってる…。あれ、車椅子がそのまま残ってる。', False),
    (27.6, 4.6, '今の、聞こえました?奥から、ノックの音。',
     '…今の、聞こえました? 奥から、ノックの音。', False),
    (35.2, 7.4, 'うわさの、ニーマルサン号室です。ここで亡くなった患者さんが、今も、出るって。',
     '噂の203号室です。ここで亡くなった患者さんが、今も出るって…。', False),
    (47.2, 3.6, 'ライト、消えた。暗視カメラに、切り替えます。',
     'ライト、消えた…。暗視カメラに切り替えます。', False),
    (52.3, 3.4, '奥に、誰か、立ってる。',
     '…奥に、誰か、立ってる。', False),
    (58.8, 0.9, 'うわっ!',
     'うわっ!', True),
]

class KokoroEngine:
    name = 'Kokoro-82M'
    def __init__(self, voice):
        # kokoro パッケージの __init__ は英語用の依存(spacy 等)を読み込むため、モデル本体だけを読み込む
        spec = importlib.util.find_spec('kokoro')
        pkg = types.ModuleType('kokoro'); pkg.__path__ = list(spec.submodule_search_locations)
        sys.modules['kokoro'] = pkg
        import logging, torch
        from loguru import logger; logger.remove()
        from kokoro.model import KModel
        from misaki import ja
        from huggingface_hub import hf_hub_download
        self.torch = torch
        self.g2p = ja.JAG2P()
        self.model = KModel().eval()
        self.pack = torch.load(hf_hub_download('hexgrad/Kokoro-82M', f'voices/{voice}.pt'), weights_only=True)
        self.voice = voice
    def __call__(self, text, speed):
        ph = self.g2p(text)
        ph = ph[0] if isinstance(ph, tuple) else ph
        with self.torch.no_grad():
            a = self.model(ph, self.pack[len(ph) - 1], speed).numpy().astype(np.float64)
        return a, 24000

class OpenJtalkEngine:
    name = 'Open JTalk'
    voice = 'nitech_jp_atr503_m001'
    def __init__(self):
        import pyopenjtalk
        self.tts = pyopenjtalk.tts
    def __call__(self, text, speed):
        x, sr = self.tts(text, speed=speed, half_tone=-2.0)
        return x.astype(np.float64) / 32768.0, sr

VOICE = os.environ.get('NARRATOR_VOICE', 'jm_kumo')
engine = None
if os.environ.get('NARRATOR_ENGINE', 'kokoro') == 'kokoro':
    try:
        engine = KokoroEngine(VOICE)
    except Exception as e:  # noqa
        print('Kokoro unavailable:', e)
if engine is None:
    engine = OpenJtalkEngine()
BREATH = float(os.environ.get('NARRATOR_BREATH', '0.3' if isinstance(engine, KokoroEngine) else '0.75'))
print('engine:', engine.name, engine.voice, ' breath:', BREATH)

def tts(text, speed):
    x, sr = engine(text, speed)
    if sr != SR:
        n = int(len(x) * SR / sr)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    idx = np.where(np.abs(x) > 0.003)[0]
    return x[max(0, idx[0] - 600): idx[-1] + 1800] if len(idx) else x

def stft(x, n=1024, hop=256):
    win = np.hanning(n)
    pad = np.pad(x, (n, n))
    frames = np.lib.stride_tricks.sliding_window_view(pad, n)[::hop] * win
    return np.fft.rfft(frames, axis=1), win

def istft(S, length, n=1024, hop=256):
    win = np.hanning(n)
    frames = np.fft.irfft(S, n=n, axis=1) * win
    out = np.zeros(length + 2 * n + n)
    norm = np.zeros_like(out)
    for i, fr in enumerate(frames):
        out[i * hop: i * hop + n] += fr
        norm[i * hop: i * hop + n] += win ** 2
    out = out / np.maximum(norm, 1e-6)
    return out[n: n + length]

rng = np.random.default_rng(7)

def whisperize(x, voiced_mix=0.18):
    """スペクトル包絡(ケプストラムで平滑化)× 雑音 = ささやき声。明瞭さのため元の声を少し混ぜる。"""
    n = 1024
    S, _ = stft(x, n)
    logm = np.log(np.abs(S) + 1e-7)
    cep = np.fft.irfft(logm, axis=1)
    L = 56  # 約1.2ms より短いケフレンシーだけ残す(声の高さの成分を取り除く)
    cep[:, L:-L] = 0
    env = np.exp(np.fft.rfft(cep, axis=1).real)
    N, _ = stft(rng.standard_normal(len(x)), n)
    N = N / (np.abs(N) + 1e-9)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    tilt = np.clip((freqs - 250) / 600, 0, 1) * (1 + 0.6 * np.exp(-((freqs - 3500) / 1800) ** 2))  # 低域を削り、子音帯域を少し持ち上げる
    y = istft(env * N * tilt, len(x), n)
    y = y / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    v = x / (np.sqrt(np.mean(x ** 2)) + 1e-9)
    # 元の声を薄く混ぜるときは低域寄りに丸める(機械っぽさを目立たせない)
    if voiced_mix < 0.5:
        k = 24
        v = np.convolve(v, np.ones(k) / k, mode='same')
    out = (1 - voiced_mix) * y + voiced_mix * v
    return out / (np.max(np.abs(out)) + 1e-9)

track = np.zeros(int(TOTAL * SR))
cues = []
for start, slot, text, sub, loud in SCRIPT:
    limit = slot - 0.2
    speed = 0.95 if isinstance(engine, KokoroEngine) else 0.92
    for _ in range(8):
        x = tts(text, speed)
        if len(x) / SR <= limit: break
        speed = min(speed * (len(x) / SR) / limit * 1.03, 1.45)
    if not loud and len(x) / SR < 0.65 * limit:  # 時間に余裕がある台詞は、ためを作ってゆっくり読む
        speed = max(0.75, speed * (len(x) / SR) / (0.8 * limit))
        x = tts(text, speed)
    y = whisperize(x, voiced_mix=1 - BREATH * (0.4 if loud else 1.0))
    gain = 0.95 if loud else 0.62
    f = min(800, len(y) // 4)
    y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
    s = int(start * SR)
    track[s: s + len(y)] += y[: len(track) - s] * gain
    dur = len(y) / SR
    print(f'{start:5.1f}s  {dur:4.1f}s / {limit:4.1f}s  speed={speed:.2f}  {sub}')
    cues.append({'a': round(start, 2), 'b': round(start + dur + 0.35, 2), 'text': sub, 'loud': loud})

with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(track, -1, 1) * 32767).astype(np.int16).tobytes())
json.dump(cues, open(os.path.join(OUT, 'cues.json'), 'w'), ensure_ascii=False, indent=1)

def ts(t):
    return f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(round((t % 1) * 1000)):03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, c in enumerate(cues, 1):
        f.write(f"{i}\n{ts(c['a'])} --> {ts(c['b'])}\n{c['text']}\n\n")
print('wrote output/narration.wav, output/cues.json, output/subtitles_ja.srt')
