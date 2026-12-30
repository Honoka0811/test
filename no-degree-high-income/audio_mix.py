# -*- coding: utf-8 -*-
"""ナレーション + BGM + 効果音をミックスして output/mix.wav を書き出す。
BGM はナレーション中に自動で音量を下げ(ダッキング)、1位発表の直前はドラムロールに切り替える。
使い方: python3 audio_mix.py   (先に narrate.py を実行しておく)
"""
import os, json, wave
import numpy as np
import bgm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = bgm.SR
BGM_SILENT, BGM_SPEECH = 0.12, 0.05   # 無音時 / 発話時の BGM ゲイン(線形)


def read_wav(p):
    with wave.open(p) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def write_wav(p, x):
    with wave.open(p, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def main():
    tl = json.load(open(os.path.join(OUT, 'timeline.json'), encoding='utf-8'))
    total = tl['duration']
    n = int(total * SR)
    voice = read_wav(os.path.join(OUT, 'narration.wav'))
    voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]
    music = bgm.generate(total)[:n]
    rng = np.random.default_rng(11)

    # 効果音
    sfx = np.zeros(n, np.float32)
    mute = np.ones(n, np.float32)       # 1位発表前に BGM を絞るためのゲイン
    HIT, WHOOSH, POP = bgm.sfx_hit(rng), bgm.sfx_whoosh(rng), bgm.sfx_pop()
    for sc in tl['scenes']:
        if sc['type'] != 'rank':
            continue
        tease = next((l for l in sc['lines'] if l['tease']), None)
        if tease:
            a, b = sc['start'] + 0.1, sc['reveal']
            bgm.add(sfx, a, bgm.sfx_roll(b - a, rng), 0.22)
            bgm.add(sfx, b - 0.02, bgm.sfx_fanfare(rng), 0.42)
            i0, i1 = int((a - 0.25) * SR), int(b * SR)
            mute[i0:i1] = 0.0
        else:
            bgm.add(sfx, sc['start'] - 0.22, WHOOSH, 0.12)
            bgm.add(sfx, sc['start'] + 0.06, HIT, 0.34)
        bgm.add(sfx, sc['tIncome'] - 0.05, POP, 0.16)
    k = int(0.12 * SR)
    mute = np.convolve(mute, np.ones(k) / k, mode='same')

    # ダッキング: ナレーションの包絡(50ms RMS、リリース約0.4秒)
    hop = SR // 20
    rms = np.sqrt(np.mean(voice[:n // hop * hop].reshape(-1, hop) ** 2, axis=1))
    env = np.zeros_like(rms)
    for i, v in enumerate(rms):
        env[i] = max(v, (env[i - 1] if i else 0.0) * 0.88)
    env = np.pad(np.repeat(env, hop), (0, n))[:n]
    speech = np.clip(env / 0.1, 0, 1)
    gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
    k = SR // 10
    gain = np.convolve(gain, np.ones(k) / k, mode='same') * mute
    # 全体のフェード: 冒頭0.4秒、最後2.2秒
    fade = np.ones(n, np.float32)
    fi, fo = int(0.4 * SR), int(2.2 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo) ** 1.5

    write_wav(os.path.join(OUT, 'bgm.wav'), music * fade)
    mixed = voice + (music * gain + sfx) * fade
    mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.97)
    write_wav(os.path.join(OUT, 'mix.wav'), mixed)
    print(f'wrote output/mix.wav ({total:.2f}s), output/bgm.wav')


if __name__ == '__main__':
    main()
