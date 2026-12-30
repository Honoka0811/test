"""ナレーション(VOICEVOX:ずんだもん)・BGM・効果音を生成して 1 本の音声と timeline.json を作る。

出力:
  build/audio.wav      ナレーション + BGM + 効果音 (48kHz stereo)
  build/timeline.json  シーン/字幕チャンクの時刻、フレームごとの声の大きさ
BGM と効果音はすべてこのスクリプト内で波形合成しているオリジナル音源。
"""
import io
import json
import os
import wave

import numpy as np
from scipy import signal
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile

HERE = os.path.dirname(os.path.abspath(__file__))
V = f"{HERE}/.cache/vv"
OUT = f"{HERE}/build"
SR = 48000
FPS = 30
LEAD_IN = 0.35      # 冒頭の無音(BGMのみ)
GAP_CHUNK = 0.06    # 同一シーン内のチャンク間
GAP_SCENE = 0.27    # シーン間
rng = np.random.default_rng(7)


# ---------------------------------------------------------------- ナレーション
def load_synth():
    ort = Onnxruntime.load_once(
        filename=f"{V}/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so.1.17.3")
    syn = Synthesizer(ort, OpenJtalk(f"{V}/open_jtalk_dic_utf_8-1.11"))
    with VoiceModelFile.open(f"{V}/0.vvm") as m:
        syn.load_voice_model(m)
    return syn


def tts(syn, chunk, style_id, speed):
    if chunk.get("kana"):
        q = syn.create_audio_query_from_kana(chunk["kana"], style_id)
    else:
        q = syn.create_audio_query(chunk["read"], style_id)
    q.speed_scale = speed
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.03
    q.post_phoneme_length = 0.03
    data = syn.synthesis(q, style_id)
    with wave.open(io.BytesIO(data)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
    x = signal.resample_poly(x, SR, sr)
    # 前後の無音を詰める
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        a = max(idx[0] - int(0.015 * SR), 0)
        b = min(idx[-1] + int(0.04 * SR), len(x))
        x = x[a:b]
    return x


# ---------------------------------------------------------------- 合成の部品
def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def tarr(dur):
    return np.arange(int(dur * SR)) / SR


def butter(x, kind, fc, order=2):
    sos = signal.butter(order, fc, kind, fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def pluck(freq, dur, bright=1.0):
    """倍音ごとに減衰の速さを変えたノコギリ波風プラック。"""
    t = tarr(dur)
    out = np.zeros_like(t)
    nh = int(min(14, (SR * 0.45) // freq))
    for h in range(1, nh + 1):
        out += np.sin(2 * np.pi * freq * h * t + h * 0.7) / h * np.exp(-t * (3.5 + h * 2.4 / bright))
    return out * np.minimum(t / 0.004, 1)


def bell(freq, dur):
    t = tarr(dur)
    x = (np.sin(2 * np.pi * freq * t)
         + 0.45 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 9)
         + 0.22 * np.sin(2 * np.pi * freq * 4.02 * t) * np.exp(-t * 16))
    return x * np.exp(-t * 6.5) * np.minimum(t / 0.003, 1)


def pad(freq, dur):
    t = tarr(dur)
    x = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2.005 * t) + 0.5 * np.sin(2 * np.pi * freq * 0.998 * t)
    env = np.minimum(t / 0.25, 1) * np.minimum((dur - t) / 0.3, 1)
    return x * env


def bass_note(freq, dur):
    t = tarr(dur)
    x = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 8) \
        + 0.15 * np.sin(2 * np.pi * freq * 3 * t) * np.exp(-t * 14)
    return x * np.minimum(t / 0.006, 1) * np.exp(-t * 5.5) * np.minimum((dur - t) / 0.02, 1)


def make_kick():
    t = tarr(0.32)
    f = 46 + 120 * np.exp(-t * 38)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 11) + 0.25 * butter(rng.standard_normal(len(t)), "high", 3000) * np.exp(-t * 300)


def make_clap():
    t = tarr(0.28)
    n = butter(butter(rng.standard_normal(len(t)), "high", 900), "low", 5200)
    env = np.zeros_like(t)
    for d in (0.0, 0.011, 0.023):
        m = t >= d
        env[m] += np.exp(-(t[m] - d) * 120)
    env += np.exp(-np.maximum(t - 0.03, 0) * 26) * (t >= 0.03)
    return n * env * 0.5


def make_hat(decay):
    t = tarr(0.3)
    return butter(rng.standard_normal(len(t)), "high", 7500, 4) * np.exp(-t * decay)


def make_snare():
    t = tarr(0.16)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    n = butter(rng.standard_normal(len(t)), "high", 1500) * np.exp(-t * 34)
    return 0.5 * body + 0.6 * n


class Bus:
    def __init__(self, dur):
        self.b = np.zeros((int(dur * SR) + SR, 2))

    def add(self, t0, x, gain=1.0, pan=0.0):
        i = int(round(t0 * SR))
        if i < 0:
            x = x[-i:]
            i = 0
        n = min(len(x), len(self.b) - i)
        if n <= 0:
            return
        l = np.cos((pan + 1) * np.pi / 4)
        r = np.sin((pan + 1) * np.pi / 4)
        self.b[i:i + n, 0] += x[:n] * gain * l
        self.b[i:i + n, 1] += x[:n] * gain * r


# ---------------------------------------------------------------- BGM
BPM = 126
BEAT = 60 / BPM
STEP = BEAT / 4
BAR = BEAT * 4
# 王道進行ベースの 8 小節ループ (Key=C)
CHORDS = [
    ([53, 57, 60, 64], 41),  # Fmaj7
    ([55, 59, 62, 67], 43),  # G
    ([52, 55, 59, 62], 40),  # Em7
    ([57, 60, 64, 67], 45),  # Am7
    ([53, 57, 60, 64], 41),  # Fmaj7
    ([55, 59, 62, 67], 43),  # G
    ([55, 60, 64, 67], 36),  # C
    ([55, 60, 64, 72], 36),  # C
]
STAB_STEPS = [0, 3, 6, 10, 12]
ARP_ORDER = [0, 2, 1, 3, 2, 3, 1, 2]


def make_bgm(dur, intro_end):
    """music: コード/アルペジオ/ベース、drums: ドラム。intro_end まではドラムを薄くする。"""
    music, drums = Bus(dur), Bus(dur)
    kick, clap, hat, ohat, snare = make_kick(), make_clap(), make_hat(75), make_hat(20), make_snare()
    nbars = int(np.ceil(dur / BAR)) + 1
    full_from_bar = int(np.ceil(intro_end / BAR - 0.25))  # このあたりの小節頭からフルで鳴らす
    kick_times = []
    for bar in range(nbars):
        t0 = bar * BAR
        notes, root = CHORDS[bar % 8]
        full = bar >= full_from_bar
        # パッド
        for n in notes:
            music.add(t0, pad(midi(n), BAR + 0.1), 0.035, pan=(n % 5 - 2) * 0.2)
        # コードスタブ
        for s in STAB_STEPS:
            for k, n in enumerate(notes):
                music.add(t0 + s * STEP, pluck(midi(n), 0.5, 1.2), 0.10, pan=-0.5 + k * 0.33)
        # アルペジオ (8分)
        for k in range(8):
            n = notes[ARP_ORDER[(k + bar * 3) % 8]] + 12
            music.add(t0 + k * 2 * STEP, bell(midi(n), 0.6), 0.10 if full else 0.075, pan=0.45 if k % 2 else -0.45)
        # ベース (裏拍)
        if full:
            for s in (2, 6, 10, 14):
                music.add(t0 + s * STEP, bass_note(midi(root), 0.26), 0.42)
            music.add(t0, bass_note(midi(root), 0.2), 0.25)
        # ドラム
        for s in range(16):
            ts = t0 + s * STEP
            if full and s % 4 == 0:
                drums.add(ts, kick, 0.85)
                kick_times.append(ts)
            if full and s in (4, 12):
                drums.add(ts, clap, 0.5)
            if s % 4 == 2:
                drums.add(ts, ohat if full else hat, 0.10, pan=0.2)
            elif s % 2 == 0 or full:
                drums.add(ts, hat, 0.05 if s % 2 else 0.07, pan=0.2)
        if full and bar % 8 == 7:  # フィル
            for s, g in ((12, 0.3), (13, 0.35), (14, 0.45), (15, 0.55)):
                drums.add(t0 + s * STEP, snare, g)
        if not full and bar == full_from_bar - 1:  # フルに入る直前のフィル
            for s, g in ((8, 0.25), (10, 0.3), (12, 0.35), (13, 0.4), (14, 0.45), (15, 0.55)):
                drums.add(t0 + s * STEP, snare, g)
    # キックに合わせたサイドチェイン風ダッキング
    sc = np.ones(len(music.b))
    for kt in kick_times:
        i = int(kt * SR)
        n = min(int(0.3 * SR), len(sc) - i)
        if n > 0:
            sc[i:i + n] = np.minimum(sc[i:i + n], 1 - 0.5 * np.exp(-np.arange(n) / SR * 11))
    music.b *= sc[:, None]
    return music.b, drums.b


# ---------------------------------------------------------------- 効果音
def sfx_whoosh(dur=0.32):
    t = tarr(dur)
    n = rng.standard_normal(len(t))
    out = np.zeros_like(t)
    # 帯域を時間で上げていく簡易スイープ
    for k, fc in enumerate(np.geomspace(500, 5000, 8)):
        seg = signal.sosfilt(signal.butter(2, [fc * 0.7, fc * 1.4], "band", fs=SR, output="sos"), n)
        c = (k + 0.5) / 8 * dur
        out += seg * np.exp(-((t - c) / (dur / 6)) ** 2)
    return out * (t / dur) ** 1.5


def sfx_ding(notes=(88, 95)):
    x = np.zeros(int(0.9 * SR))
    for k, n in enumerate(notes):
        b = bell(midi(n), 0.7)
        i = int(k * 0.085 * SR)
        x[i:i + len(b)] += b
    return x


def sfx_coin():
    x = np.zeros(int(0.6 * SR))
    for k, n in enumerate((83, 88)):
        t = tarr(0.45)
        b = (np.sin(2 * np.pi * midi(n) * t) + 0.3 * np.sin(2 * np.pi * midi(n) * 3 * t)) * np.exp(-t * 11)
        i = int(k * 0.07 * SR)
        x[i:i + len(b)] += b
    return x


def sfx_pop():
    t = tarr(0.09)
    f = 520 + 900 * t / 0.09
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 30) * np.minimum(t / 0.003, 1)


def sfx_drumroll(dur):
    out = np.zeros(int(dur * SR) + SR // 2)
    snare = make_snare()
    t = 0.0
    while t < dur:
        p = t / dur
        out_i = int(t * SR)
        g = 0.18 + 0.55 * p ** 1.5
        out[out_i:out_i + len(snare)] += snare * g * (0.85 + 0.3 * rng.random())
        t += 0.062 - 0.022 * p
    return out[:int(dur * SR) + int(0.1 * SR)]


def sfx_fanfare():
    """1位発表: クラッシュ + ブラス風コード + サブ。"""
    t = tarr(1.8)
    crash = butter(rng.standard_normal(len(t)), "high", 4500, 4) * np.exp(-t * 3.2) * 0.35
    chord = np.zeros_like(t)
    for n in (48, 60, 64, 67, 72, 76):
        f = midi(n)
        for h in range(1, 9):
            chord += np.sin(2 * np.pi * f * h * t + h) / h * np.exp(-t * (1.6 + h * 0.5))
    chord *= np.minimum(t / 0.012, 1) * 0.09
    boom = np.sin(2 * np.pi * np.cumsum(40 + 60 * np.exp(-t * 20)) / SR) * np.exp(-t * 5) * 0.6
    return crash + chord + boom


# ---------------------------------------------------------------- メイン
def main():
    os.makedirs(OUT, exist_ok=True)
    sc = json.load(open(f"{HERE}/script.json", encoding="utf-8"))
    syn = load_synth()

    # 1) ナレーション合成とタイムライン
    t = LEAD_IN
    clips = []
    scenes = []
    for s in sc["scenes"]:
        s_out = {"id": s["id"], "start": t, "chunks": []}
        for c in s["chunks"]:
            x = tts(syn, c, sc["styleId"], sc["speedScale"])
            d = len(x) / SR
            clips.append((t, x))
            s_out["chunks"].append({"start": round(t, 4), "end": round(t + d, 4), "cap": c["cap"], "cue": c.get("cue")})
            t += d + GAP_CHUNK + c.get("padAfter", 0.0)
        t += GAP_SCENE - GAP_CHUNK
        s_out["end"] = t
        scenes.append(s_out)
    total = np.ceil(t * FPS) / FPS
    for i, s in enumerate(scenes):
        s["start"] = round(s["start"] if i else 0.0, 4)
        s["end"] = round(s["end"] if i < len(scenes) - 1 else total, 4)

    n = int(total * SR)
    voice = np.zeros(n + SR)
    for t0, x in clips:
        i = int(t0 * SR)
        voice[i:i + len(x)] += x
    voice = voice[:n]
    voice *= 0.89 / np.max(np.abs(voice))
    # 少しだけ明るく
    voice = voice + 0.25 * butter(voice, "high", 3500)
    voice *= 0.89 / np.max(np.abs(voice))

    # 2) BGM
    cue_t = {}
    for s in scenes:
        for c in s["chunks"]:
            if c["cue"]:
                cue_t[(s["id"], c["cue"])] = c["start"]
    music, drums = make_bgm(total, intro_end=scenes[1]["start"])
    music, drums = music[:n], drums[:n]
    bgm = music * 1.0 + drums * 0.8
    env = np.ones(n)
    tt = np.arange(n) / SR
    # 1位発表前はBGMを引っ込める
    d0, d1 = cue_t[("r1", "drumroll")], cue_t[("r1", "name")]
    env *= 1 - 0.9 * np.clip((tt - d0) / 0.2, 0, 1) * (tt < d1)
    env *= np.clip(tt / 0.25, 0, 1)                       # フェードイン
    env *= np.clip((total - tt) / 1.3, 0, 1) ** 1.5       # フェードアウト
    bgm *= env[:, None]

    # 3) 効果音
    fx = Bus(total)
    whoosh, ding, coin, pop = sfx_whoosh(), sfx_ding(), sfx_coin(), sfx_pop()
    for s in scenes:
        if s["id"] != "hook":
            fx.add(s["start"] - 0.30, whoosh, 0.20)
        for c in s["chunks"]:
            cue = c["cue"]
            if cue == "name" and s["id"] != "r1":
                fx.add(c["start"] + 0.5, ding, 0.10)
            elif cue == "income":
                fx.add(c["start"] + 0.05, coin, 0.07)
            elif cue in ("p0", "p1", "o0", "o1", "o2", "title"):
                fx.add(c["start"], pop, 0.10)
            elif cue == "top5":
                fx.add(c["start"], sfx_ding((84, 88, 91)), 0.09)
    fx.add(d0 + 0.15, sfx_drumroll(d1 - d0 - 0.15), 0.38)
    fx.add(d1 - 0.02, sfx_fanfare(), 0.55)
    fxb = fx.b[:n]

    # 4) ミックス (BGMは声より約15dB下)
    def rms(x):
        return np.sqrt(np.mean(x ** 2))
    v_active = voice[np.abs(voice) > 0.02]
    target = rms(v_active) * 10 ** (-15.5 / 20)
    bgm *= target / rms(bgm[int(8 * SR):int(20 * SR)])
    mix = bgm + fxb + voice[:, None]
    peak = np.max(np.abs(mix))
    mix = np.tanh(mix / max(peak, 1e-9) * 1.05) * 0.95
    with wave.open(f"{OUT}/audio.wav", "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    # 5) フレームごとの声の大きさ(口パク風インジケーター用)
    nf = int(round(total * FPS))
    hop = SR // FPS
    level = [float(np.sqrt(np.mean(voice[i * hop:(i + 1) * hop] ** 2))) for i in range(nf)]
    mx = max(level) or 1
    level = [round(min(1.0, (v / mx) ** 0.6), 3) for v in level]

    json.dump({"fps": FPS, "duration": float(total), "frames": nf, "bpm": BPM,
               "scenes": scenes, "level": level},
              open(f"{OUT}/timeline.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"duration: {total:.2f}s  frames: {nf}")
    for s in scenes:
        print(f'  {s["id"]:6s} {s["start"]:6.2f} - {s["end"]:6.2f}')


if __name__ == "__main__":
    main()
