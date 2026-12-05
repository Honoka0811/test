# -*- coding: utf-8 -*-
"""「はい。ひとりです。」 音響ビルド。

台詞を VOICEVOX で合成し、タイムライン(timeline.json)と立体音響ミックス(output/audio.wav)を作る。
映像(render.html)は timeline.json だけを見て描くので、尺や間を変えたいときはこのファイルの SCRIPT を直して再実行する。

  python3 audio/build_audio.py            # timeline.json と output/audio.wav を書き出す
  python3 audio/build_audio.py --check    # 加えて、音声認識で各台詞が聞き取れるかを確かめる

音はすべて合成(外部素材なし)。声: アシスタント = 冥鳴ひまり、ささやき = 九州そら(ささやき)。
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from scipy import ndimage, signal
from scipy.linalg import solve_toeplitz

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import dsp  # noqa: E402
import tts  # noqa: E402

SR = dsp.SR
FPS = 30
ENV_RATE = 60

# ------------------------------------------------------------------ 台本
ASSIST = dict(style='himari', speed=1.10, intonation=0.85)
ENTITY = dict(style='sora_whisper', speed=1.0, intonation=0.8, pause_scale=0.3)

# 画面上の角度は「上 = 正面、右 = 右耳、下 = 真後ろ」。音の方位 az と同じ向き(度)。
SCRIPT = [
    dict(kind='answer', id='A1', sentences=[
        dict(say='はい。ひとりです。', chunks=['はい。', 'ひとりです。'], lines=[[0, 1]])]),
    # 1 つ目の聞き取りは、どうせ聞き取れない遠い声。点が増えるのを長く見せると離脱されるので、早口の一息(0.5 秒)にして、
    # 3 秒までに「いいえ。この人は、」の文字が出るようにする
    dict(kind='listen', id='Q2', say='ねてる？', speed=1.60, label='遠くの声を聞き取り中',
         az=-145, dist=5.0, gain_db=-38, lp=2000, wet=0.9, near=0.15,
         stages=[(0.0, '・'), (0.45, '・・'), (1.15, '……？')]),
    dict(kind='answer', id='A2', sentences=[
        # 2 つ目の答えで「この人」と言わせる: 誰かに持ち主のことを報告している、と 3 秒前後で伝わる。
        # アクセントは標準語に合わせて指定する(辞書任せだと オキ'テ、コノ'/ヒトワ' になる):
        #   「この人は」は ひと に修飾語が付くので尾高(コノヒト'ワ)、「起きて」は オ'キテ。
        #   「まだ」は頭高(マ↓ダ)だが、エンジンは次の句が続くと マ 254Hz → ダ 289Hz と上げてしまう(実測)。
        #   tune で マ を上げ ダ を下げ、「はい」「ただ」と同じ下がり方(マ 271Hz → ダ 242Hz、実測)にする。
        dict(say='いいえ。この人は、まだ起きています。', kana="イイエ'、コノ_ヒト'ワ、マ'ダ/オ'キテ/イマ'_ス",
             tune=[(2, 0, +0.12), (2, 1, -0.25)],
             chunks=['いいえ。', 'この人は、', 'まだ起きています。'], lines=[[0, 1], [2]]),
        # 「見て」は頭高(ミ↓テ)。エンジンは下がり目を 1 拍遅らせて テ→イ で下げる(実測 ミ 258 / テ 260Hz)ので、tune で テ を下げる
        dict(say='この画面を、見ています。', tune=[(2, 0, +0.04), (2, 1, -0.14)],
             chunks=['この画面を、', '見ています。'], lines=[[0], [1]], gap=0.30)]),
    dict(kind='listen', id='Q4', say='こっちみてる？', speed=1.05, label='近くの声を聞き取り中',
         az=-160, dist=3.0, gain_db=-30, lp=3000, wet=0.7, near=0.3,
         stages=[(0.0, '・'), (0.3, '・・'), (0.6, '……み…'), (1.1, '……みて…？')]),
    dict(kind='answer', id='A4', sentences=[
        # 画面の表記は状態表示「後ろの声を聞き取り中」に合わせて漢字にする(読み上げは同じ)
        dict(say='いいえ。うしろは、見ていません。', tune=[(2, 0, +0.04), (2, 1, -0.14)],
             chunks=['いいえ。', '後ろは、', '見ていません。'], lines=[[0, 1], [2]])]),
    dict(kind='listen', id='Q5', say='きこえてる？', label='後ろの声を聞き取り中',
         az=180, dist=2.0, gain_db=-26, lp=4500, wet=0.5, near=0.45,
         stages=[(0.0, '・'), (0.25, 'き…'), (0.6, 'きこ…'), (1.1, 'きこえ…？')]),
    dict(kind='answer', id='A5', tail=0.65, sentences=[
        # 文末の「せん」が下がり切らず、言いさしに聞こえる(実測 233Hz。ほかの文は 195〜215Hz で終わる)ので、tune で下げ切る
        dict(say='いいえ。この人には、聞こえていません。', kana="イイエ'、コノ_ヒト'ニワ、_キコエテ'/イマセ'ン",
             tune=[(3, 2, +0.06), (3, 3, -0.06)],
             chunks=['いいえ。', 'この人には、', '聞こえていません。'], lines=[[0, 1], [2]]),
        # 辞書任せだと「澄ませて」が ス'マセテ になる。標準語の スマ'セテ に直す。
        # 「今は」は頭高(イ↓マワ)だが、エンジンは マ まで高く保って ワ で下げる(実測 イ 270 / マ 268 / ワ 219Hz)。これは「居間は」の
        # 下がり方なので、tune で マ から下げる。「耳を」も同じ癖で「を」が高く残る(ミ 290 / オ 290Hz)ので、「を」を下げる
        dict(say='ただ、いまは、耳を澄ませています。', kana="タ'ダ、イ'マワ、ミミ'オ/スマ'セテ/イマ'_ス",
             tune=[(1, 0, +0.05), (1, 1, -0.20), (2, 1, +0.02), (2, 2, -0.18)],
             chunks=['ただ、', 'いまは、', '耳を澄ませています。'], lines=[[0, 1], [2]], gap=0.65)]),
    dict(kind='listen', id='Q6', say='どうしたらきこえる？', speed=0.95, label='すぐ後ろの声を聞き取り中',
         az=180, dist=1.2, gain_db=-18, lp=8500, wet=0.22, near=0.6,
         stages=[(0.0, '・'), (0.2, 'どう…'), (0.5, 'どうしたら…'), (0.92, 'どうしたら　きこえる？')]),
    dict(kind='answer', id='A7', sentences=[
        # 文末の「ま」が 1 半音ほど上がって終わる(言い切りに聞こえにくい)ので、わずかに下げる。-0.03 より大きくすると キコエ↓マス に聞こえ始める
        dict(say='耳元で話せば、聞こえます。', tune=[(2, 3, -0.03)], chunks=['耳元で話せば、', '聞こえます。'], lines=[[0], [1]])]),
    dict(kind='listen', id='Q7', say='どっちのみみ？', label='すぐ後ろの声を聞き取り中',
         az=180, dist=0.6, gain_db=-16, lp=9500, wet=0.15, near=0.78,
         stages=[(0.0, '・'), (0.25, 'どっち…'), (0.88, 'どっちの　みみ？')]),
    dict(kind='answer', id='A8', hush=True, lead=0.90, tail=0.60, sentences=[
        dict(say='右です。', show=['……右です。'], chunks=['右です。'], lines=[[0]])]),
    dict(kind='listen', id='Q8', hush=True, say='ないしょだよ', label='右後ろの声を聞き取り中',
         az=125, dist=0.35, gain_db=-8.5, lp=None, wet=0.08, near=0.9, notch=8687.0, onset=(0.040, 0.025),
         crest=11.0, ducks=[(0.335, 0.420, -4.0)],
         stages=[(0.0, '・'), (0.3, 'ない…'), (0.90, 'ないしょだよ')]),
    # 「ないしょだよ」への返事は、いちばん短い承諾。丁寧すぎる言い方(かしこまりました)は、初見の 4 人のうち 3 人が「執事っぽい」と笑いそうになった。
    # ためらいは「……右です。」の一度きりなので、ここは 0.33 秒で即答し、言い終えてから 1.2 秒ほど何も動かさずに画面を眠らせる。
    # 無声の「はい」は息(溜め息)に聞こえやすい: h を短く、「い」を長めにして、あ → い の移りが 110ms は聞こえるようにする
    dict(kind='answer', id='A9', hush=True, tail=1.15, sentences=[
        dict(say='はい。', lengths=[(0, 0, 'c', 0.085), (0, 1, 'v', 0.190)], chunks=['はい。'], lines=[[0]])]),
    dict(kind='standby', id='S1', dur=2.8),
    dict(kind='listen', id='Q1', say='いま、ひとり？', label='耳元の声を聞き取り中', final=True,
         az=100, dist=0.085, gain_db=-5, lp=None, wet=0.0, near=1.0, label_delay=0.50,
         onset=(0.008, 0.052), dips=[(1.2035, 1.2062, -12.0)],
         stages=[(0.0, '・'), (0.25, 'いま…'), (0.60, 'いま、ひと…'), (0.82, 'いま、ひとり？')]),
]

LEAD, TAIL = 0.08, 0.14            # 応答: 状態が変わってから声が出るまで / 声が終わってから聞き取りに戻るまで
LISTEN_PRE, LISTEN_POST = 0.18, 0.25   # 聞き取り: マイクが開いてから声まで / 声が終わってから応答まで
A_RMS = -22.0                      # アシスタントの声の実効レベル [dBFS](マスター前)
HUSH_DB = -9.5                     # 小声モードの相対レベル
BED_DB = -58.0                     # 部屋の空気音
BED_SWELL_DB = 5.0                 # 待機(真っ暗)の間だけ、空気音が少し持ち上がる(静けさが聞こえてくる)
CLOSE_DB = -6.0                    # 右耳のそばに何かが来たとき、右耳の空気音が下がる量
FINAL_PRE = 0.22                   # 最後のささやき: 吸う息が終わってから声が出るまで
TICK_DB = -31.0                    # UI 音のピーク


# ------------------------------------------------------------------ 合成の補助
def synth_timed(text, style, speed, intonation, pause_scale=1.0, kana=None, tune=None, lengths=None):
    """合成して (波形, 読点・句点で区切った各かたまりの開始時刻[秒]) を返す。

    kana を渡すと、文字ではなくその読み(アクセント記号つきのカナ)から合成する。辞書任せのアクセントが
    標準語と違う語を直すために使う(' の直前の拍でアクセントが下がる。/ はアクセント句の切れ目、、は間)。
    tune は [(アクセント句の番号, 拍の番号, 音高に足す量), ...]。アクセント記号だけでは直らない高さを、拍ごとに少しだけ動かす
    (VOICEVOX のエディタで拍の高さをつまむのと同じ。単位は自然対数の Hz: 0.06 でおよそ半音)。
    lengths は [(アクセント句の番号, 拍の番号, 'c' 子音 または 'v' 母音, 長さ[秒]), ...]。その音の長さを決め打ちにする(話速 1.0 での長さ)。
    """
    box = {}

    def tweak(q):
        for ap, mo, d in (tune or []):
            m = g(q.accent_phrases[ap], 'moras')[mo]
            tts._set(m, 'pitch', g(m, 'pitch') + d)
        for ap, mo, which, sec in (lengths or []):
            m = g(q.accent_phrases[ap], 'moras')[mo]
            tts._set(m, 'consonant_length' if which == 'c' else 'vowel_length', float(sec))
        box['q'] = q

    g = lambda o, k: o[k] if isinstance(o, dict) else getattr(o, k)
    x = tts.synth(kana or text, style, speed=speed, intonation=intonation, pause_scale=pause_scale,
                  tweak=tweak, trim=False, kana=bool(kana))
    q = box['q']
    onsets, t = [0.0], 0.0
    for ap in q.accent_phrases:
        for m in g(ap, 'moras'):
            t += (g(m, 'consonant_length') or 0.0) + g(m, 'vowel_length')
        pm = g(ap, 'pause_mora')
        if pm is not None:
            t += g(pm, 'vowel_length')
            onsets.append(t)
    body = t
    # 前後の無音が話速で縮むかどうかは実測の長さから判定する
    total = len(x) / SR
    cands = [(abs((0.2 + body) / speed - total), 0.1 / speed), (abs(0.2 + body / speed - total), 0.1)]
    err, pre = min(cands)
    on = [pre + o / speed for o in onsets[:len(onsets) if q.accent_phrases and g(q.accent_phrases[-1], 'pause_mora') is None else -1]]
    idx = np.where(np.abs(x) > 0.003)[0]
    a = max(0, idx[0] - int(0.015 * SR))
    b = min(len(x), idx[-1] + int(0.06 * SR))
    return x[a:b].astype(np.float64), [max(0.0, o - a / SR) for o in on], err


def rms_env(x, win=0.03):
    return np.sqrt(np.maximum(ndimage.uniform_filter1d(np.asarray(x, dtype=np.float64) ** 2, size=dsp.secs(win)), 0.0) + 1e-20)


def active_rms_db(x):
    x = dsp.to_mono(x)
    env = rms_env(x)
    act = env > env.max() * dsp.db2lin(-30)
    return float(dsp.lin2db(np.sqrt(np.mean(x[act] ** 2))))


def set_level(x, target_db, ref=None):
    """有音部の実効値が target_db になるようにゲインを掛ける(ref を渡すとその信号で測る)。"""
    return x * dsp.db2lin(target_db - active_rms_db(x if ref is None else ref))


def whisperize(x, order=22, seed=3, deemph=0.5):
    """有声の合成音声を、同じ口の形・同じ間合いのまま無声のささやきに変える(LPC 包絡 + 雑音励振)。

    deemph: 分析前に取り除いた傾きを半分ほど戻す。戻さないと 8kHz まで真っ平らな「サー」という雑音になり、
    人のささやき(高域ほど弱い)に聞こえない。
    """
    y = signal.resample_poly(np.asarray(x, dtype=np.float64), 1, 3)      # 16kHz
    y = np.append(y[0], y[1:] - 0.95 * y[:-1])                            # 声門の傾きを取り除く
    n, hop, nfft = 400, 80, 512
    # 前後に 1 フレーム分の無音を足す。足さないと最初と最後のフレームに窓が掛からず、声より 15ms 早く、
    # 無音からいきなり雑音が立ち上がる(2ms で +40dB の「カッ」という角になる)
    m = len(y)
    y = np.concatenate([np.zeros(n), y, np.zeros(n)])
    win = np.hanning(n)
    rng = np.random.default_rng(seed)
    out = np.zeros(len(y) + n)
    norm = np.zeros(len(y) + n)
    for i in range(0, len(y) - n, hop):
        fr = y[i:i + n] * win
        norm[i:i + n] += win ** 2                    # 無音のフレームも重みに数える(数えないと、次のフレームの頭が窓なしで出る)
        r = np.correlate(fr, fr, 'full')[n - 1:n + order]
        if r[0] < 1e-9:
            continue
        r[0] *= 1.0001
        a = solve_toeplitz(r[:order], -r[1:order + 1])
        gain = np.sqrt(max(r[0] + np.dot(r[1:order + 1], a), 1e-12) / n)
        H = gain / np.abs(np.fft.rfft(np.concatenate([[1.0], a]), nfft))
        seg = np.fft.irfft(np.fft.rfft(rng.standard_normal(n) * win, nfft) * H, nfft)[:n] * win
        out[i:i + n] += seg
    out = (out / np.maximum(norm, 1e-3))[n:n + m]
    if deemph:
        out = signal.lfilter([1.0], [1.0, -deemph], out)
    return dsp.hp(signal.resample_poly(out, 3, 1), 250)


def compress(x, over_db=2.0, ratio=3.0, attack=0.004, release=0.09):
    """声の山をならす簡単なコンプレッサ(しきい値 = 有音部の実効値 + over_db)。スマホの小さなスピーカーは必ずこれを掛けている。"""
    lev = dsp.lin2db(rms_env(x, 0.008))
    thr = active_rms_db(x) + over_db
    red = np.minimum(0.0, (thr - lev) * (1.0 - 1.0 / ratio))         # 掛けたい減衰量 [dB](0 以下)
    a_c, r_c = np.exp(-1.0 / (attack * SR)), np.exp(-1.0 / (release * SR))
    g = np.empty_like(red)
    prev = 0.0
    for i, v in enumerate(red):
        c = a_c if v < prev else r_c
        prev = c * prev + (1 - c) * v
        g[i] = prev
    return x * dsp.db2lin(g)


def phone_speaker(x):
    """手元のスマホのスピーカーらしい帯域と癖。"""
    y = dsp.hp(x, 300, order=2)
    y = dsp.peak_eq(y, 1300, 2.5, q=1.2)
    y = dsp.peak_eq(y, 3200, 2.0, q=1.6)
    y = dsp.lp(y, 7800, order=2)
    y = compress(y)
    return dsp.softclip(y / (np.max(np.abs(y)) + 1e-9), 1.3) * np.max(np.abs(y))


def louder(st):
    """ステレオのうち大きいほうのチャンネル。"""
    return st[:, int(np.argmax(np.sum(st ** 2, axis=0)))]


def air_band(x, gain_db=-9.0):
    """合成音声は 12kHz までしか無いので、6〜12kHz の息の成分を 12〜18kHz に写して「近さ」の空気感を足す。"""
    x = np.asarray(x, dtype=np.float64)
    hi = dsp.bp(x, 6000, 11800, order=4)
    up = dsp.hp(hi * np.cos(2 * np.pi * 6000.0 * dsp.tt(len(x))) * 2.0, 12000, order=6)
    return x + dsp.lp(up, 17500, order=2) * dsp.db2lin(gain_db)


def envelope(x, floor_db=-40.0):
    """表示用の音量エンベロープ(0..1, ENV_RATE Hz)。"""
    x = dsp.to_mono(x)
    e = rms_env(x)[::SR // ENV_RATE]
    pk = np.percentile(e[e > e.max() * 0.05], 95) if e.max() > 0 else 1.0
    v = np.clip((dsp.lin2db(e / (pk + 1e-12)) - floor_db) / -floor_db, 0, 1)
    out = np.zeros_like(v)
    prev = 0.0
    for i, a in enumerate(v):                       # 立ち上がりは速く、戻りはゆっくり
        prev = a if a > prev else prev + (a - prev) * 0.22
        out[i] = prev
    return out


def blip(freq, dur, decay=None):
    n = dsp.secs(dur)
    t = dsp.tt(n)
    env = np.exp(-t / decay) if decay else np.ones(n)
    env *= np.clip(t / 0.004, 0, 1) * np.clip((dur - t) / 0.012, 0, 1)
    return np.sin(2 * np.pi * freq * t) * env


def mic_open():
    x = np.zeros(dsp.secs(0.12))
    for f, t0 in ((1319.0, 0.0), (1976.0, 0.055)):
        b = blip(f, 0.05)
        x[dsp.secs(t0):dsp.secs(t0) + len(b)] += b
    return x


def got_it():
    return blip(784.0, 0.16, decay=0.045)


def inhale(ref, dur=0.62, seed=11):
    """ささやき声(ref)と同じ口・同じ息の色をした、吸う息。"""
    rng = np.random.default_rng(seed)
    n = dsp.secs(dur)
    f, psd = signal.welch(ref, SR, nperseg=4096)
    shape = np.sqrt(np.maximum(np.interp(np.fft.rfftfreq(n, 1 / SR), f, ndimage.uniform_filter1d(psd, size=25)), 0.0))
    shape *= np.clip(np.fft.rfftfreq(n, 1 / SR) / 900.0, 0.15, 1.6) ** 0.6     # 吸気は少し明るく、こもりが少ない
    y = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape, n)
    t = dsp.tt(n) / dur
    env = np.clip(t / 0.62, 0, 1) ** 1.8 * np.clip((1 - t) / 0.2, 0, 1) ** 0.8
    fl = dsp.lp(rng.standard_normal(n), 28)
    flutter = np.clip(1 + 0.12 * fl / (fl.std() + 1e-12), 0.6, 1.4)
    return dsp.hp(y * env * flutter, 300)


# ------------------------------------------------------------------ 組み立て
def build(check=False):
    rng = np.random.default_rng(20261204)
    # --- 1) 合成
    for turn in SCRIPT:
        if turn['kind'] == 'answer':
            for s in turn['sentences']:
                kw = dict(ASSIST)
                if turn.get('hush'):
                    kw['speed'] = 1.0
                x, on, err = synth_timed(s['say'], kana=s.get('kana'), tune=s.get('tune'), lengths=s.get('lengths'), **kw)
                if len(on) != len(s['chunks']):
                    print(f'  ! chunk mismatch {s["say"]}: {len(on)} onsets vs {len(s["chunks"])} chunks -> proportional')
                    tot = sum(len(c) for c in s['chunks'])
                    acc, on = 0, []
                    for c in s['chunks']:
                        on.append(len(x) / SR * acc / tot)
                        acc += len(c)
                s['dry'] = x
                s['onsets'] = on
                s['wave'] = dsp.fade(phone_speaker(whisperize(x)), t_in=0.010, t_out=0.012) if turn.get('hush') else phone_speaker(x)
                s['wave'] = set_level(s['wave'], A_RMS + (HUSH_DB if turn.get('hush') else 0.0))
        elif turn['kind'] == 'listen':
            kw = dict(ENTITY)
            kw['speed'] = turn.get('speed', kw['speed'])
            x, _, _ = synth_timed(turn['say'], **kw)
            x = dsp.hp(x, 450, order=4)                # 息だけ残す: わずかに混じる声の高さ(300Hz 前後)を落とし、誰の声でもなくする
            if turn.get('notch'):                      # 合成が歯擦音に乗せてしまう細い笛のような成分を抜く
                x = dsp.peak_eq(x, turn['notch'], -14.0, q=28.0)
            # 合成のささやきは破裂音が実効値より 20dB 以上も鋭い。耳元で「パチッ」と鳴らないよう、+13dB までに丸める。
            # 耳のすぐそばで鳴る最後の一言は +8dB まで: 驚かせる音にしない(近さは左右差と乾きで出す)。
            # 台詞ごとに crest で変えられる(右後ろの「ないしょだよ」は +11dB: 「だ」の破裂が右耳でいちばん鋭い音にならないように)
            x = dsp.limiter(x, ceiling_db=active_rms_db(x) + turn.get('crest', 8.0 if turn.get('final') else 13.0), window=0.003)
            x = dsp.fade(x, t_in=0.004, t_out=0.012)   # 尻は必ず丸める(残響の無い声は、切れ目がそのまま聞こえる)
            if turn.get('onset'):
                # onset=(始まり, 長さ): 素材のその時刻から、その長さをかけて声になる(それより前は消す)。
                #   最後の一言: 合成の声は無音からいきなり全開で立ち上がる(2ms で +40dB)。耳元ではそれが「クリック」になるので、
                #   人のささやきと同じく、息から 50ms かけて声になるようにする(声は素材の 15ms 目から始まる)。
                #   「ないしょだよ」: 声の 25ms 手前に 1ms だけの「プツッ」が入っている(素材の 33ms 目)。それを消す。
                o0, o1 = turn['onset']
                x = x * np.sin(0.5 * np.pi * np.clip((dsp.tt(len(x)) - o0) / o1, 0.0, 1.0)) ** 2
            for d0, d1, ddb in turn.get('dips', []):
                # dips=[(始まり, 終わり, dB)]: 破裂音の 10ms 手前に合成が入れてしまう 2ms の「プツッ」を下げる。
                # 台詞や話速を変えて位置がずれたときに関係ない所を削らないよう、そこが本当に前後より飛び出しているときだけ掛ける
                a, b = dsp.secs(d0), dsp.secs(d1)
                here = np.sqrt(np.mean(x[a:b] ** 2))
                around = np.sqrt(np.mean(np.concatenate([x[a - dsp.secs(0.006):a - dsp.secs(0.002)], x[b + dsp.secs(0.001):b + dsp.secs(0.003)]]) ** 2))
                if here > 2.5 * around:
                    tt_ = dsp.tt(len(x))
                    x = x * dsp.db2lin(np.interp(tt_, [d0 - 0.0015, d0, d1, d1 + 0.0015], [0.0, ddb, ddb, 0.0]))
                else:
                    print(f'  ! dip {d0}-{d1}s of {turn["id"]} not applied: nothing sticks out there ({dsp.lin2db(here / (around + 1e-12)):+.1f} dB)')
            for d0, d1, ddb in turn.get('ducks', []):
                # ducks=[(始まり, 終わり, dB)]: 1 音だけが強すぎるとき、その音を 10ms かけてなだらかに下げる。
                #   「ないしょだよ」の「しょ」: 息だけの声では歯擦音がいちばん強く、右耳では最後の一言より大きい瞬間になっていた
                x = x * dsp.db2lin(np.interp(dsp.tt(len(x)), [d0 - 0.010, d0, d1, d1 + 0.010], [0.0, ddb, ddb, 0.0]))
            turn['dry'] = x

    # --- 2) 時間割
    t = 0.0
    segments, replies = [], []
    for turn in SCRIPT:
        turn['t0'] = t
        if turn['kind'] == 'answer':
            tv = t + turn.get('lead', LEAD)
            for s in turn['sentences']:
                tv += s.get('gap', 0.0)
                s['t'] = tv
                tv += len(s['wave']) / SR
            t = tv + turn.get('tail', TAIL)
        elif turn['kind'] == 'listen':
            turn['tw'] = t + (FINAL_PRE if turn.get('final') else LISTEN_PRE)   # 最後だけ: 吸う息が終わった瞬間に画面が目を覚まし、一拍おいて声
            t = turn['tw'] + len(turn['dry']) / SR + (0.30 if turn.get('final') else LISTEN_POST)
        else:
            t += turn['dur']
        turn['t1'] = t
    frames = int(np.ceil(t * FPS - 1e-6))
    T = frames / FPS
    SCRIPT[-1]['t1'] = T
    N = dsp.secs(T)

    # --- 3) タイムライン(映像用)
    for i, turn in enumerate(SCRIPT):
        seg = dict(id=turn['id'], kind=turn['kind'], t0=round(turn['t0'], 3), t1=round(turn['t1'], 3), hush=bool(turn.get('hush')))
        if turn['kind'] == 'listen':
            dur = len(turn['dry']) / SR
            seg.update(label=turn['label'], labelDelay=turn.get('label_delay', 0.0), angle=turn['az'] % 360, near=turn['near'],
                       voice=[round(turn['tw'], 3), round(turn['tw'] + dur, 3)],
                       stages=[dict(t=round(turn['t0'] + 0.06 if k == 0 else min(turn['tw'] + 0.10 + fr * dur, turn['t1'] - 0.10), 3), text=tx)
                               for k, (fr, tx) in enumerate(turn['stages'])])
        segments.append(seg)
        if turn['kind'] == 'answer':
            for j, s in enumerate(turn['sentences']):
                nxt = turn['sentences'][j + 1]['t'] if j + 1 < len(turn['sentences']) else None
                shown = s.get('show', s['chunks'])
                lines = [dict(text=''.join(shown[k] for k in ln), t=round(s['t'] + s['onsets'][ln[0]], 3)) for ln in s['lines']]
                if turn['id'] == 'A1':
                    lines[0]['t'] = 0.0                    # 1フレーム目から答えが出ている(冒頭のフック)
                replies.append(dict(id=turn['id'] + ('' if j == 0 else 'b'), hush=bool(turn.get('hush')), lines=lines,
                                    t0=lines[0]['t'], voice=[round(s['t'], 3), round(s['t'] + len(s['wave']) / SR, 3)], next=nxt))
    for k, r in enumerate(replies):        # カードが消える時刻 = 次のカードが出る時刻(最後は待機に入る時刻)
        nxt = r.pop('next')
        if nxt is not None:
            r['t1'] = round(nxt - 0.05, 3)
        elif k + 1 < len(replies):
            r['t1'] = round(replies[k + 1]['t0'] - 0.05, 3)
        else:
            r['t1'] = round(next(s['t0'] for s in segments if s['kind'] == 'standby'), 3)

    # --- 4) ミックス
    mix = np.zeros((N + dsp.secs(3.0), 2))
    a_bus = np.zeros(N + dsp.secs(3.0))            # アシスタント(表示用エンベロープにも使う)
    e_env = np.zeros(N + dsp.secs(3.0))            # ささやきの表示用エンベロープ(48k)
    b_env = np.zeros(N + dsp.secs(3.0))
    room = dsp.make_ir(rt60=0.26, predelay=0.006, bright=6500, hf_ratio=0.5, seed=5)
    hall = dsp.make_ir(rt60=0.62, predelay=0.02, bright=2600, hf_ratio=0.4, seed=8)
    stems = {}
    for turn in SCRIPT:
        if turn['kind'] == 'answer':
            for s in turn['sentences']:
                a = dsp.secs(s['t'])
                a_bus[a:a + len(s['wave'])] += s['wave']
        elif turn['kind'] == 'listen':
            x = turn['dry']
            src = dsp.lp(x, turn['lp'], order=2) if turn['lp'] else x
            if turn['dist'] < 0.5:
                src = air_band(src)                 # 近い声ほど帯域が広く、乾いている
            y = dsp.binaural(src, az=turn['az'], dist=max(turn['dist'], 0.085), proximity_db=0.0)
            y /= dsp.db2lin(active_rms_db(louder(y)))
            if turn['wet'] > 0:
                ir = hall if turn['dist'] >= 3.0 else room
                wet = dsp.convolve(src, ir)
                wet /= dsp.db2lin(active_rms_db(louder(wet)))
                wet *= turn['wet']
                wet[:len(y)] += y * (1.0 - turn['wet'])
                y = wet
            y *= dsp.db2lin(A_RMS + turn['gain_db'] - active_rms_db(louder(y)))
            stems[turn['id']] = (turn['tw'], y)
            dsp.place(mix, y, turn['tw'])
            ev = rms_env(x)
            a = dsp.secs(turn['tw'])
            e_env[a:a + len(x)] += ev / (np.percentile(ev[ev > ev.max() * 0.05], 95) + 1e-12) * (0.35 + 0.65 * turn['near'])
            # UI 音
            quiet = -9.0 if turn.get('hush') else 0.0
            if not turn.get('final'):
                dsp.place(mix, mic_open() * dsp.db2lin(TICK_DB + quiet), turn['t0'] + 0.03)
                dsp.place(mix, got_it() * dsp.db2lin(TICK_DB + 2 + quiet), turn['t1'] - 0.13)
            else:
                dsp.place(mix, got_it() * dsp.db2lin(TICK_DB + 2), turn['t1'] - 0.15)
                br = air_band(inhale(x))
                tb = turn['t0'] - len(br) / SR                    # 息は待機(真っ暗)の間に吸い終わる
                brs = dsp.binaural(br, az=turn['az'] + 6, dist=0.11, proximity_db=0.0)
                brs *= dsp.db2lin(A_RMS + turn['gain_db'] - 9.0 - active_rms_db(brs[:, 1]))
                dsp.place(mix, brs, tb)
                stems['breath'] = (tb, brs)
                bv = rms_env(br, 0.04)
                a = dsp.secs(tb)
                b_env[a:a + len(br)] += bv / (bv.max() + 1e-12)
    # アシスタント: 正面中央 + ごく短い部屋の響き
    # (左右で別々の響きを足すと、言葉ごとに像が 1〜2dB ふらつく。スマホは一点から鳴るので、左右同じ響きにする)
    room_c = room.mean(axis=1)
    room_c /= np.sqrt(np.sum(room_c ** 2)) + 1e-12
    a_st = dsp.reverb(a_bus, np.stack([room_c, room_c], axis=1), wet=0.07, dry=1.0)[:len(a_bus)]
    mix += a_st

    # 部屋の空気音(ループしても継ぎ目が出ないよう、長さ N で周期的に作る)
    c = dsp.colored(N, rng, exponent=1.15)
    bed = np.stack([dsp.colored(N, rng, exponent=1.15) + 0.45 * c, dsp.colored(N, rng, exponent=1.15) + 0.45 * c], axis=1)
    bed = np.stack([np.fft.irfft(np.fft.rfft(bed[:, k]) * _band(N, 90, 5200), N) for k in range(2)], axis=1)
    tt_ = np.arange(N) / N
    bed *= (1 + 0.10 * np.sin(2 * np.pi * 3 * tt_ + 0.7) + 0.06 * np.sin(2 * np.pi * 7 * tt_))[:, None]
    bed *= dsp.db2lin(BED_DB) / np.sqrt(np.mean(bed ** 2))
    q1 = SCRIPT[-1]
    s1 = next(tn for tn in SCRIPT if tn['kind'] == 'standby')
    tsec = np.arange(N) / SR
    # 画面が眠ると、静けさそのものが聞こえてくる(0.8 秒で持ち上がり、ささやきの間に元へ戻る。継ぎ目では必ず元の大きさ)。
    # 右耳が閉じ始める前に、開いた部屋の音を 0.45 秒ほど聞かせる(比べる相手が無いと、閉じたことに気づけない)
    swell = np.interp(tsec, [0.0, s1['t0'] + 0.1, s1['t0'] + 0.9, q1['tw'], min(q1['tw'] + 1.0, T - 0.05), T],
                      [0.0, 0.0, BED_SWELL_DB, BED_SWELL_DB, 0.0, 0.0])
    bed *= dsp.db2lin(swell)[:, None]
    # 右耳のすぐそばに何かが来ると、右耳だけ部屋の音がこもる。0.6 秒で閉じ、吸う息の少し前に閉じ終わる
    # (次の周の頭でゆっくり戻る)
    close = np.interp(tsec, [0.0, 1.5, q1['t0'] - 1.45, q1['t0'] - 0.85, T], [1.0, 0.0, 0.0, 1.0, 1.0])
    fb = np.fft.rfftfreq(N, 1 / SR)
    r_closed = np.fft.irfft(np.fft.rfft(bed[:, 1]) / np.sqrt(1 + (fb / 1400.0) ** 4), N) * dsp.db2lin(CLOSE_DB)
    bed[:, 1] = bed[:, 1] * (1 - close) + r_closed * close
    mix[:N] += bed

    # ループ: 尺からはみ出した余韻は先頭に折り返す
    mix[:len(mix) - N] += mix[N:]
    mix = mix[:N]
    a_loop = a_bus[:N].copy()
    a_loop[:len(a_bus) - N] += a_bus[N:]

    # --- 5) マスター
    mix = dsp.hp(mix, 55, order=2)
    os.makedirs(os.path.join(ROOT, 'output'), exist_ok=True)
    tmp = os.path.join(ROOT, 'output', '_premaster.wav')
    dsp.write_wav(tmp, mix * 0.5)
    lufs = _lufs(tmp) + 6.02
    gain = dsp.db2lin(-14.0 - lufs)
    over = dsp.lin2db(np.max(np.abs(mix * gain))) + 2.0
    out = dsp.limiter(mix * gain, ceiling_db=-2.0)
    pk = np.max(np.abs(mix * gain), axis=1)
    hot = np.where(pk > dsp.db2lin(-2.0))[0]
    spans = sorted({round(i / SR, 1) for i in hot})
    print(f'limiter: peaks held down by up to {max(over, 0):.1f} dB (ceiling -2.0 dBFS); loudest at {np.argmax(pk) / SR:.2f}s; '
          f'{len(hot) / SR * 1000:.0f} ms over the ceiling, around t = {spans[:12]}')
    os.remove(tmp)
    path = os.path.join(ROOT, 'output', 'audio.wav')
    dsp.write_wav(path, out)

    # --- 6) タイムライン書き出し
    n_env = int(round(T * ENV_RATE))
    tl = dict(title='はい。ひとりです。', fps=FPS, frames=frames, duration=round(T, 4), envRate=ENV_RATE,
              segments=segments, replies=replies,
              env=dict(assistant=[round(float(v), 3) for v in envelope(a_loop)[:n_env]],
                       entity=[round(float(v), 3) for v in np.clip(e_env[:N:SR // ENV_RATE], 0, 1)[:n_env]],
                       breath=[round(float(v), 3) for v in np.clip(b_env[:N:SR // ENV_RATE], 0, 1)[:n_env]]))
    body = json.dumps(tl, ensure_ascii=False, separators=(',', ':'))
    for name, text in (('timeline.json', body), ('timeline.js', 'window.TIMELINE=' + body + ';\n')):   # .js は file:// 用
        dst = os.path.join(ROOT, name)
        if not os.path.exists(dst) or open(dst).read() != text:
            with open(dst, 'w') as fp:
                fp.write(text)
            print('updated', name)

    print(f'duration {T:.3f}s ({frames} frames)  premaster {lufs:.1f} LUFS -> gain {dsp.lin2db(gain):+.1f} dB')
    for s in segments:
        extra = s.get('label', '')
        print(f"  {s['t0']:6.2f}-{s['t1']:6.2f}  {s['kind']:8s}{' hush' if s['hush'] else '     '} {s['id']:3s} {extra}")
    for r in replies:
        print(f"  reply {r['id']:4s} {r['t0']:6.2f}-{r['t1']:6.2f} voice {r['voice']} " + ' / '.join(f"{ln['text']}@{ln['t']}" for ln in r['lines']))
    print('wrote', path, 'and timeline.json')

    if check:
        from asr import transcribe
        print('--- 音声認識チェック(完成ミックスから切り出し) ---')
        for turn in SCRIPT:
            if turn['kind'] == 'answer':
                for s in turn['sentences']:
                    a, b = dsp.secs(s['t'] - 0.05), dsp.secs(s['t'] + len(s['wave']) / SR + 0.1)
                    print(f"  {turn['id']:3s} [{s['say']}] -> [{transcribe(out[a:b])[0]}]")
            elif turn['kind'] == 'listen':
                a, b = dsp.secs(turn['tw'] - 0.05), dsp.secs(turn['tw'] + len(turn['dry']) / SR + 0.1)
                seg = out[max(a, 0):min(b, N)]
                ch = seg[:, int(np.argmax(np.sum(seg ** 2, axis=0)))]
                lvl = dsp.rms_db(ch) - dsp.rms_db(out[dsp.secs(SCRIPT[0]['sentences'][0]['t']):dsp.secs(SCRIPT[0]['t1']), 0])
                st = stems[turn['id']][1]
                ild = dsp.rms_db(st[:, 1]) - dsp.rms_db(st[:, 0])
                print(f"  {turn['id']:3s} [{turn['say']}] mix -> [{transcribe(seg)[0]}]   stem -> [{transcribe(st)[0]}]   "
                      f"stem {active_rms_db(louder(st)) - A_RMS:+.1f} dB re assistant, R-L {ild:+.1f} dB, in-mix {lvl:+.1f} dB re A1")
    return tl


def _band(n, lo, hi):
    f = np.fft.rfftfreq(n, 1 / SR)
    return 1.0 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4) / np.sqrt(1 + (f / hi) ** 4)


def _lufs(path):
    err = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    tail = err[err.rfind('Summary:'):]
    import re
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', tail).group(1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    build(check=ap.parse_args().check)
