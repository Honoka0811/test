# -*- coding: utf-8 -*-
"""音作りの共通部品(numpy + scipy)。外部音源は一切使わず、すべて合成する。

規約: サンプリング周波数 48kHz、float64、振幅 -1..1。モノラルは shape (n,)、ステレオは shape (n, 2) [L, R]。
方位 az は度: 0 = 正面, +90 = 右, 180 = 真後ろ, -90 = 左。
"""
import wave

import numpy as np
from scipy import ndimage, signal

SR = 48000
HEAD_A = 0.0875      # 頭の半径 [m]
C_SOUND = 343.0      # 音速 [m/s]


# ---------------------------------------------------------------- 基本
def secs(d):
    return int(round(d * SR))


def tt(n):
    return np.arange(n) / SR


def db2lin(db):
    return 10.0 ** (db / 20.0)


def lin2db(x):
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-12))


def rms_db(x):
    return float(lin2db(np.sqrt(np.mean(np.square(x)) + 1e-24)))


def to_stereo(x):
    x = np.asarray(x, dtype=np.float64)
    return x if x.ndim == 2 else np.stack([x, x], axis=1)


def to_mono(x):
    x = np.asarray(x, dtype=np.float64)
    return x.mean(axis=1) if x.ndim == 2 else x


def place(buf, x, t0, gain=1.0):
    """ステレオのバッファ buf の時刻 t0[秒] に x(モノラル or ステレオ)を加算する。はみ出しは切り捨て。"""
    x = to_stereo(x)
    s = secs(t0)
    if s < 0:
        x = x[-s:]
        s = 0
    e = min(s + len(x), len(buf))
    if e > s:
        buf[s:e] += x[:e - s] * gain
    return buf


def fade(x, t_in=0.0, t_out=0.0, shape='cos'):
    """先頭 t_in 秒でフェードイン、末尾 t_out 秒でフェードアウト。"""
    x = np.array(x, dtype=np.float64)
    n = len(x)
    def ramp(k):
        r = np.linspace(0.0, 1.0, k)
        return 0.5 - 0.5 * np.cos(np.pi * r) if shape == 'cos' else r
    a, b = min(secs(t_in), n), min(secs(t_out), n)
    env = np.ones(n)
    if a > 0:
        env[:a] = ramp(a)
    if b > 0:
        env[n - b:] *= ramp(b)[::-1]
    return x * (env[:, None] if x.ndim == 2 else env)


def env_points(n, points):
    """[(秒, 値), ...] の折れ線エンベロープを長さ n サンプルで返す。"""
    ts = np.array([p[0] for p in points], dtype=np.float64)
    vs = np.array([p[1] for p in points], dtype=np.float64)
    return np.interp(tt(n), ts, vs)


def adsr(n, a=0.01, d=0.1, s=0.7, r=0.2):
    na, nd, nr = secs(a), secs(d), secs(r)
    ns = max(0, n - na - nd - nr)
    env = np.concatenate([np.linspace(0, 1, na, endpoint=False), np.linspace(1, s, nd, endpoint=False),
                          np.full(ns, s), np.linspace(s, 0, nr)])
    return np.pad(env, (0, max(0, n - len(env))))[:n]


# ---------------------------------------------------------------- ノイズ・発振
def white(n, rng):
    return rng.standard_normal(n)


def colored(n, rng, exponent=1.0, fmin=15.0):
    """パワーが 1/f^exponent のノイズ(1 = ピンク, 2 = ブラウン)。RMS = 1 に正規化。"""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f[0] = f[1] if len(f) > 1 else 1.0
    spec = spec * f ** (-exponent / 2.0)
    spec[f < fmin] = 0
    y = np.fft.irfft(spec, n)
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-12)


def sine(freq, dur, phase=0.0):
    """freq はスカラーまたは長さ n の配列(周波数変調可)。"""
    n = secs(dur)
    f = np.broadcast_to(np.asarray(freq, dtype=np.float64), (n,))
    return np.sin(2 * np.pi * np.cumsum(f) / SR + phase)


def chirp(f0, f1, dur, curve='exp'):
    n = secs(dur)
    x = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** x if curve == 'exp' else f0 + (f1 - f0) * x
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def modal(freqs, decays, amps, dur, rng=None, strike=0.004, noise=0.3):
    """減衰正弦波の和による打撃音(ノック・鐘・金属・ガラス)。decays は各モードの 60dB 減衰時間[秒]。"""
    n = secs(dur)
    t = tt(n)
    y = np.zeros(n)
    for f, d, a in zip(freqs, decays, amps):
        y += a * np.sin(2 * np.pi * f * t) * np.exp(-6.91 * t / d)
    if rng is not None and noise > 0:
        k = min(n, secs(strike * 6))
        burst = rng.standard_normal(k) * np.exp(-tt(k) / strike)
        y[:k] += noise * burst
    return y


# ---------------------------------------------------------------- フィルタ
def _apply(sos, x, zero_phase):
    x = np.asarray(x, dtype=np.float64)
    return signal.sosfiltfilt(sos, x, axis=0) if zero_phase else signal.sosfilt(sos, x, axis=0)


def lp(x, fc, order=2, zero_phase=False):
    return _apply(signal.butter(order, min(fc, SR * 0.49) / (SR / 2), btype='low', output='sos'), x, zero_phase)


def hp(x, fc, order=2, zero_phase=False):
    return _apply(signal.butter(order, fc / (SR / 2), btype='high', output='sos'), x, zero_phase)


def bp(x, lo, hi, order=2, zero_phase=False):
    return _apply(signal.butter(order, [lo / (SR / 2), min(hi, SR * 0.49) / (SR / 2)], btype='band', output='sos'), x, zero_phase)


def _biquad(b, a, x):
    return signal.lfilter(np.asarray(b) / a[0], np.asarray(a) / a[0], np.asarray(x, dtype=np.float64), axis=0)


def peak_eq(x, f0, gain_db, q=1.0):
    A = 10 ** (gain_db / 40.0)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    return _biquad([1 + al * A, -2 * np.cos(w), 1 - al * A], [1 + al / A, -2 * np.cos(w), 1 - al / A], x)


def shelf(x, f0, gain_db, kind='low', q=0.707):
    A = 10 ** (gain_db / 40.0)
    w = 2 * np.pi * f0 / SR
    cw, sw = np.cos(w), np.sin(w)
    al = sw / (2 * q)
    k = 2 * np.sqrt(A) * al
    if kind == 'low':
        b = [A * ((A + 1) - (A - 1) * cw + k), 2 * A * ((A - 1) - (A + 1) * cw), A * ((A + 1) - (A - 1) * cw - k)]
        a = [(A + 1) + (A - 1) * cw + k, -2 * ((A - 1) + (A + 1) * cw), (A + 1) + (A - 1) * cw - k]
    else:
        b = [A * ((A + 1) + (A - 1) * cw + k), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - k)]
        a = [(A + 1) - (A - 1) * cw + k, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - k]
    return _biquad(b, a, x)


def resonator(x, f0, q=20.0):
    """共振バンドパス(ピークゲイン 0dB)。ノイズに掛けると笛・風鳴り・うなりになる。"""
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    return _biquad([al, 0, -al], [1 + al, -2 * np.cos(w), 1 - al], x)


def sweep_filter(x, fc_curve, kind='low', order=2, n_bank=20, fmin=60.0, fmax=18000.0):
    """カットオフが時間変化するフィルタ(固定フィルタ群の補間)。x はモノラル、fc_curve は長さ n の配列。短い音向け。"""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    centers = np.geomspace(fmin, fmax, n_bank)
    f = lp if kind == 'low' else hp
    bank = np.stack([f(x, c, order) for c in centers])
    pos = np.interp(np.log(np.clip(fc_curve, fmin, fmax)), np.log(centers), np.arange(n_bank))
    i0 = np.clip(np.floor(pos).astype(int), 0, n_bank - 2)
    fr = pos - i0
    idx = np.arange(n)
    return bank[i0, idx] * (1 - fr) + bank[i0 + 1, idx] * fr


# ---------------------------------------------------------------- 歪み・質感
def softclip(x, drive=1.0):
    return np.tanh(np.asarray(x) * drive) / np.tanh(drive)


def bitcrush(x, bits=8, rate=8000):
    x = np.asarray(x, dtype=np.float64)
    hold = max(1, int(SR / rate))
    idx = (np.arange(len(x)) // hold) * hold
    y = x[idx]
    q = 2 ** (bits - 1)
    return np.round(y * q) / q


def telephone(x, lo=300.0, hi=3400.0, drive=2.0):
    """電話・インターホン・小型スピーカーの帯域と軽い歪み。"""
    return softclip(bp(x, lo, hi, order=4), drive) * 0.9


def loudspeaker(x, drive=2.5):
    """屋外拡声器(ホーンスピーカー)風: 狭帯域 + ホーン共振 + 歪み。"""
    y = bp(x, 380.0, 4200.0, order=3)
    y = peak_eq(y, 1100.0, 7.0, q=1.6)
    y = peak_eq(y, 2600.0, 5.0, q=2.5)
    return softclip(y, drive) * 0.85


# ---------------------------------------------------------------- 時間・音高
def varispeed(x, ratio):
    """テープの速度変更(ratio < 1 で遅く・低く・長く)。"""
    x = np.asarray(x, dtype=np.float64)
    n_out = int(len(x) / ratio)
    pos = np.arange(n_out) * ratio
    if x.ndim == 2:
        return np.stack([np.interp(pos, np.arange(len(x)), x[:, c]) for c in range(2)], axis=1)
    return np.interp(pos, np.arange(len(x)), x)


def stretch(x, factor, n_fft=2048, hop=512):
    """フェーズボコーダによる時間伸縮(factor > 1 で長く)。音高は保つ。モノラル。伸ばすほど幽霊的に滲む。"""
    x = to_mono(x)
    n_orig = len(x)
    win = np.hanning(n_fft)
    x = np.pad(x, (n_fft, n_fft))
    frames = 1 + (len(x) - n_fft) // hop
    S = np.stack([np.fft.rfft(win * x[i * hop:i * hop + n_fft]) for i in range(frames)])
    steps = np.arange(0, frames - 1, 1.0 / factor)
    omega = 2 * np.pi * np.arange(n_fft // 2 + 1) * hop / n_fft
    phase = np.angle(S[0])
    out = np.zeros(len(steps) * hop + n_fft)
    norm = np.zeros_like(out)
    for k, s in enumerate(steps):
        i = int(s)
        fr = s - i
        mag = (1 - fr) * np.abs(S[i]) + fr * np.abs(S[i + 1])
        y = np.fft.irfft(mag * np.exp(1j * phase), n_fft) * win
        out[k * hop:k * hop + n_fft] += y
        norm[k * hop:k * hop + n_fft] += win ** 2
        d = np.angle(S[i + 1]) - np.angle(S[i]) - omega
        d -= 2 * np.pi * np.round(d / (2 * np.pi))
        phase += omega + d
    out /= np.maximum(norm, 1e-3)
    a = int(n_fft * factor)
    return out[a:a + int(n_orig * factor)]


def pitch_shift(x, semitones):
    """長さを保ったまま音高を変える(フェーズボコーダ + リサンプル)。モノラル。"""
    r = 2.0 ** (semitones / 12.0)
    return varispeed(stretch(x, r), r)


def reverse(x):
    return np.asarray(x)[::-1].copy()


# ---------------------------------------------------------------- 空間
def make_ir(rt60=2.5, predelay=0.015, bright=5000.0, hf_ratio=0.45, seed=1, density_ramp=0.03):
    """合成インパルス応答(ステレオ)。低域は rt60、高域は rt60*hf_ratio で減衰する。"""
    rng = np.random.default_rng(seed)
    n = secs(rt60 * 1.25)
    t = tt(n)
    ir = np.zeros((n + secs(predelay), 2))
    for ch in range(2):
        lo = lp(rng.standard_normal(n), 900.0) * np.exp(-6.91 * t / rt60)
        hi = bp(rng.standard_normal(n), 900.0, bright) * np.exp(-6.91 * t / (rt60 * hf_ratio))
        tail = (lo * 1.6 + hi) * np.clip(t / density_ramp, 0, 1) ** 0.5
        ir[secs(predelay):, ch] = tail
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True)) + 1e-12
    return ir


def convolve(x, ir):
    """x(モノラル or ステレオ)に ir(ステレオ)を畳み込む。出力は len(x)+len(ir)-1 のステレオ。"""
    x = to_stereo(x)
    return np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], axis=1)


def reverb(x, ir, wet=0.3, dry=1.0):
    """ドライ + ウェットを返す(末尾に残響のぶん長くなる)。"""
    x = to_stereo(x)
    w = convolve(x, ir)
    out = w * wet
    out[:len(x)] += x * dry
    return out


def pan(x, p):
    """等パワーパン。p: -1 = 左, 0 = 中央, +1 = 右。x はモノラル。"""
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    x = to_mono(x)
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1)


def echoes(x, taps, tail=0.0):
    """多重エコー。taps = [(遅延秒, ゲイン, ローパスHz or None, パン -1..1), ...]。屋外スピーカーの山びこ等。"""
    x = to_mono(x)
    dmax = max(tp[0] for tp in taps) if taps else 0.0
    out = np.zeros((len(x) + secs(dmax + tail), 2))
    for d, g, fc, p in taps:
        y = lp(x, fc) if fc else x
        place(out, pan(y, p), d, g)
    return out


def _head_filter(n_fft, az_deg, dist, ear):
    """Brown–Duda の球形頭部モデル(頭部シャドウ + 両耳間時間差)+ 近距離での距離減衰差。"""
    w = 2 * np.pi * np.fft.rfftfreq(n_fft, 1.0 / SR)
    ear_az = -90.0 if ear == 0 else 90.0
    theta = abs((az_deg - ear_az + 180.0) % 360.0 - 180.0)          # 音源方向と耳の軸のなす角 0..180
    alpha = 1.05 + 0.95 * np.cos(np.radians(theta) * 180.0 / 150.0)
    w0 = C_SOUND / HEAD_A
    H = (1 + 1j * alpha * w / (2 * w0)) / (1 + 1j * w / (2 * w0))
    th = np.radians(theta)
    delay = -HEAD_A / C_SOUND * np.cos(th) if theta < 90 else HEAD_A / C_SOUND * (th - np.pi / 2)
    delay += HEAD_A / C_SOUND                                         # 非負にする
    H = H * np.exp(-1j * w * delay)
    # 近距離: 各耳までの距離による 1/r 減衰(1m で 0dB)
    sx, sy = dist * np.sin(np.radians(az_deg)), dist * np.cos(np.radians(az_deg))
    ex = -HEAD_A if ear == 0 else HEAD_A
    d_ear = max(0.03, np.hypot(sx - ex, sy))
    d_ref = np.hypot(1.0 * np.sin(np.radians(az_deg)) - ex, 1.0 * np.cos(np.radians(az_deg)))
    return H * (d_ref / d_ear)


def binaural(x, az=0.0, dist=1.0, rear_cut_db=5.0, proximity_db=None):
    """モノラル x を方位 az[度]・距離 dist[m] に定位したステレオにする(イヤホン向け)。

    dist は 1m を基準 (0dB) とした相対。0.1〜0.2 にすると「耳のすぐそば」(片耳だけ大きく、低域が膨らむ)。
    後方 (|az| > 90) では耳介の影を模して高域を少し落とす。残響は付けない(近い音は乾いているほど近い)。
    """
    x = to_mono(x)
    n = len(x)
    n_fft = int(2 ** np.ceil(np.log2(n + 256)))
    X = np.fft.rfft(x, n_fft)
    out = np.stack([np.fft.irfft(X * _head_filter(n_fft, az, dist, ear), n_fft)[:n] for ear in (0, 1)], axis=1)
    back = max(0.0, (abs((az + 180.0) % 360.0 - 180.0) - 90.0) / 90.0)
    if back > 0 and rear_cut_db:
        out = shelf(out, 3800.0, -rear_cut_db * back, kind='high')
    if proximity_db is None:
        proximity_db = float(np.clip(6.0 * (0.4 - dist) / 0.3, 0.0, 6.0))
    if proximity_db > 0:
        out = shelf(out, 220.0, proximity_db, kind='low')
    return out


def binaural_move(x, az_curve, dist_curve, block=4096):
    """動く音源。az_curve / dist_curve は長さ len(x) の配列(度 / m)。ブロックごとに定位してオーバーラップ加算。"""
    x = to_mono(x)
    n = len(x)
    hop = block // 4
    win = signal.get_window('hann', block)      # 周期ハン窓: 75% 重ねの和がちょうど 2
    xp = np.pad(x, (block, block))
    out = np.zeros((len(xp) + block, 2))
    for s in range(0, len(xp) - block, hop):
        c = int(np.clip(s + block // 2 - block, 0, n - 1))
        seg = xp[s:s + block] * win
        if not np.any(seg):
            continue
        y = binaural(np.pad(seg, (0, 256)), float(az_curve[c]), float(dist_curve[c]))
        out[s:s + len(y)] += y
    return out[block:block + n] / 2.0


# ---------------------------------------------------------------- 仕上げ
def limiter(x, ceiling_db=-1.5, window=0.006):
    """先読みピークリミッタ(最小値フィルタ + 移動平均)。ceiling を絶対に超えない。"""
    x = np.asarray(x, dtype=np.float64)
    pk = np.max(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    c = db2lin(ceiling_db)
    need = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    w = max(3, secs(window) | 1)
    g = ndimage.uniform_filter1d(ndimage.minimum_filter1d(need, size=w, mode='nearest'), size=w, mode='nearest')
    return x * (g[:, None] if x.ndim == 2 else g)


def write_wav(path, x, bits=24):
    """wav を書く(既定 24bit)。静かな部分の量子化ノイズを避けるため、16bit のときは TPDF ディザを掛ける。"""
    x = np.clip(np.asarray(x, dtype=np.float64), -1.0, 1.0)
    ch = 1 if x.ndim == 1 else x.shape[1]
    with wave.open(path, 'wb') as w:
        w.setnchannels(ch)
        w.setframerate(SR)
        if bits == 24:
            w.setsampwidth(3)
            v = np.round(x * (2 ** 23 - 1)).astype('<i4')
            raw = v.astype('<i4').tobytes()
            b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 4)[:, :3]
            w.writeframes(b.tobytes())
        else:
            w.setsampwidth(2)
            rng = np.random.default_rng(0)
            d = (rng.random(x.shape) - rng.random(x.shape)) / 32768.0
            w.writeframes(np.round(np.clip(x + d, -1, 1) * 32767).astype('<i2').tobytes())


def read_wav(path):
    with wave.open(path, 'rb') as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    if sw == 2:
        x = np.frombuffer(raw, dtype='<i2').astype(np.float64) / 32768.0
    elif sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        v = np.where(v >= 2 ** 23, v - 2 ** 24, v)
        x = v.astype(np.float64) / (2 ** 23)
    else:
        raise ValueError('unsupported sample width')
    x = x.reshape(-1, ch) if ch > 1 else x
    if sr != SR:
        x = signal.resample_poly(x, SR, sr, axis=0)
    return x
