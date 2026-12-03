# -*- coding: utf-8 -*-
"""VOICEVOX 音声合成ヘルパー(48kHz モノラル float32 を返す)。

モジュールとして:
    from tools.tts import synth, STYLES
    x = synth('うしろに、います。', 'metan_whisper', speed=0.85, pitch=-0.03, intonation=0.6)

CLI:
    python3 tools/tts.py --list
    python3 tools/tts.py 'こちらは、広報です。' nurse_normal out.wav --speed 0.9

環境変数:
    VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
    VOICEVOX_VVMS  *.vvm を置いたディレクトリ
    VOICEVOX_DICT  Open JTalk 辞書ディレクトリ
"""
import glob
import io
import os
import sys
import wave

import numpy as np

SR = 48000
_VV = os.environ.get('VOICEVOX_HOME', '/home/user/vv')
ORT = os.environ.get('VOICEVOX_ORT', os.path.join(_VV, 'ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
VVMS = os.environ.get('VOICEVOX_VVMS', os.path.join(_VV, 'vvms'))
DICT = os.environ.get('VOICEVOX_DICT', os.path.join(_VV, 'open_jtalk_dic_utf_8-1.11'))

# 名前 -> スタイルID(VOICEVOX の話者/スタイル)
STYLES = {
    'metan_normal': 2,        # 四国めたん ノーマル
    'metan_whisper': 36,      # 四国めたん ささやき
    'metan_hiso': 37,         # 四国めたん ヒソヒソ
    'zunda_normal': 3,        # ずんだもん ノーマル
    'zunda_whisper': 22,      # ずんだもん ささやき
    'zunda_hiso': 38,         # ずんだもん ヒソヒソ
    'himari': 14,             # 冥鳴ひまり ノーマル(低く落ち着いた女声)
    'sora_normal': 16,        # 九州そら ノーマル
    'sora_whisper': 19,       # 九州そら ささやき
    'nurse_normal': 47,       # ナースロボ＿タイプＴ ノーマル(平板な合成音声)
    'nurse_fear': 49,         # ナースロボ＿タイプＴ 恐怖
    'nurse_secret': 50,       # ナースロボ＿タイプＴ 内緒話
    'ryusei_normal': 13,      # 青山龍星 ノーマル(低い男声)
    'ryusei_whisper': 86,     # 青山龍星 囁き
    'zunko': 107,             # 東北ずん子
    'kiritan': 108,           # 東北きりたん
    'itako': 109,             # 東北イタコ
    'sayo': 46,               # 小夜/SAYO(幼い女の子)
}

_synth = None


def _engine():
    global _synth
    if _synth is None:
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=ORT)
        s = Synthesizer(ort, OpenJtalk(DICT))
        for f in sorted(glob.glob(os.path.join(VVMS, '*.vvm'))):
            with VoiceModelFile.open(f) as m:
                s.load_voice_model(m)
        _synth = s
    return _synth


def style_id(style):
    if isinstance(style, int):
        return style
    if style in STYLES:
        return STYLES[style]
    return int(style)


def resample(x, sr_in, sr_out=SR):
    """FFT による帯域制限リサンプリング(numpy のみ)。"""
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32)
    n_in = len(x)
    n_out = int(round(n_in * sr_out / sr_in))
    spec = np.fft.rfft(x.astype(np.float64))
    out_bins = n_out // 2 + 1
    spec2 = np.zeros(out_bins, dtype=np.complex128)
    k = min(len(spec), out_bins)
    spec2[:k] = spec[:k]
    y = np.fft.irfft(spec2, n_out) * (n_out / n_in)
    return y.astype(np.float32)


def _get(obj, name):
    return obj[name] if isinstance(obj, dict) else getattr(obj, name)


def _set(obj, name, value):
    if isinstance(obj, dict):
        obj[name] = value
    else:
        setattr(obj, name, value)


def synth(text, style, speed=1.0, pitch=0.0, intonation=1.0, volume=1.0,
          pre=0.1, post=0.1, flatten=None, pause_scale=1.0, tweak=None, trim=True, kana=False):
    """text を合成して 48kHz モノラル float32 (-1..1) を返す。

    speed       話速(1.0=標準。0.8 でゆっくり)
    pitch       音高シフト(VOICEVOX の pitch_scale。±0.15 程度まで)
    intonation  抑揚(1.0=標準。0 で完全な棒読み)
    flatten     0..1。各モーラの音高を全体の平均へ寄せる(1 で完全に平坦 = 不気味な一本調子)
    pause_scale 読点などのポーズ長の倍率
    tweak       AudioQuery を直接いじるコールバック tweak(query)
    kana        True なら text を AquesTalk 風記法として解釈(アクセントを厳密に指定したいとき)
    """
    s = _engine()
    sid = style_id(style)
    q = s.create_audio_query_from_kana(text, sid) if kana else s.create_audio_query(text, sid)
    q.speed_scale = float(speed)
    q.pitch_scale = float(pitch)
    q.intonation_scale = float(intonation)
    q.volume_scale = float(volume)
    q.pre_phoneme_length = float(pre)
    q.post_phoneme_length = float(post)
    if flatten or pause_scale != 1.0:
        voiced = [_get(m, 'pitch') for ap in q.accent_phrases for m in _get(ap, 'moras') if _get(m, 'pitch') > 0]
        mean = float(np.mean(voiced)) if voiced else 0.0
        for ap in q.accent_phrases:
            for m in _get(ap, 'moras'):
                p = _get(m, 'pitch')
                if flatten and p > 0:
                    _set(m, 'pitch', p + (mean - p) * float(flatten))
            pm = _get(ap, 'pause_mora')
            if pm is not None and pause_scale != 1.0:
                _set(pm, 'vowel_length', _get(pm, 'vowel_length') * float(pause_scale))
    if tweak:
        tweak(q)
    wav = s.synthesis(q, sid)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            x = x.reshape(-1, ch).mean(axis=1)
    x = resample(x, sr, SR)
    if trim:
        idx = np.where(np.abs(x) > 0.003)[0]
        if len(idx):
            x = x[max(0, idx[0] - int(0.02 * SR)): idx[-1] + int(0.08 * SR)]
    return x


def write_wav(path, x, sr=SR):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        ch = 1
    else:
        ch = x.shape[1]
    with wave.open(path, 'wb') as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def list_styles():
    s = _engine()
    names = {st.id: f'{c.name}/{st.name}' for c in s.metas() for st in c.styles}
    inv = {v: k for k, v in STYLES.items()}
    for sid in sorted(names):
        print(f'{sid:4d}  {names[sid]:28s} {inv.get(sid, "")}')


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('text', nargs='?')
    ap.add_argument('style', nargs='?', default='metan_whisper')
    ap.add_argument('out', nargs='?', default='tts_out.wav')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--speed', type=float, default=1.0)
    ap.add_argument('--pitch', type=float, default=0.0)
    ap.add_argument('--intonation', type=float, default=1.0)
    ap.add_argument('--flatten', type=float, default=0.0)
    ap.add_argument('--pause-scale', type=float, default=1.0)
    a = ap.parse_args()
    if a.list or not a.text:
        list_styles()
        sys.exit(0)
    y = synth(a.text, a.style, speed=a.speed, pitch=a.pitch, intonation=a.intonation,
              flatten=a.flatten or None, pause_scale=a.pause_scale)
    write_wav(a.out, y)
    print(f'wrote {a.out}  {len(y) / SR:.2f}s  peak={np.max(np.abs(y)):.3f}')
