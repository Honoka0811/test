# -*- coding: utf-8 -*-
"""音声認識(Whisper)による「聞き取れるか」チェック。レビュー担当の耳の代わり。

加工した声(囁き・拡声器・電話・逆再生など)が人間に聞き取れそうかを、認識結果で機械的に確かめる。
認識できれば聞き取れる可能性が高く、できなければ字幕で補うか加工を弱める判断材料になる。

使い方:
  python3 tools/asr.py file.(wav|mp4) [--from 12.0 --to 15.5] [--model medium]
モジュールとして:
  from asr import transcribe; text, segments = transcribe(path_or_array)
"""
import argparse
import os
import subprocess

import numpy as np

ROOT = os.environ.get('WHISPER_ROOT', '/home/user/vv/whisper')
_models = {}


def load_audio(path, t0=None, t1=None):
    cmd = ['ffmpeg', '-loglevel', 'error']
    if t0 is not None:
        cmd += ['-ss', str(t0)]
    if t1 is not None:
        cmd += ['-to', str(t1)]
    cmd += ['-i', path, '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def transcribe(src, t0=None, t1=None, model='medium', sr=48000, prompt=None):
    """src: ファイルパス、または 48kHz の numpy 配列(モノラル/ステレオ)。(全文, [(開始秒, 終了秒, テキスト, 平均対数確率)]) を返す。"""
    from faster_whisper import WhisperModel
    if model not in _models:
        _models[model] = WhisperModel(model, device='cpu', compute_type='int8', download_root=ROOT)
    if isinstance(src, str):
        audio = load_audio(src, t0, t1)
    else:
        a = np.asarray(src, dtype=np.float64)
        if a.ndim == 2:
            a = a.mean(axis=1)
        n = int(len(a) * 16000 / sr)
        audio = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    pk = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if pk > 0:
        audio = audio / pk * 0.9          # 小さい音でも認識器に届くよう正規化(聞こえ方の判定は別途レベルで行う)
    segs, _info = _models[model].transcribe(audio, language='ja', beam_size=5, vad_filter=False,
                                            condition_on_previous_text=False, initial_prompt=prompt)
    out = [(round(s.start, 2), round(s.end, 2), s.text.strip(), round(s.avg_logprob, 2)) for s in segs]
    return ''.join(o[2] for o in out), out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('input')
    ap.add_argument('--from', dest='t0', type=float, default=None)
    ap.add_argument('--to', dest='t1', type=float, default=None)
    ap.add_argument('--model', default='medium')
    a = ap.parse_args()
    text, segs = transcribe(a.input, a.t0, a.t1, a.model)
    off = a.t0 or 0.0
    for s, e, t, lp in segs:
        print(f'{s + off:7.2f}-{e + off:7.2f}  logprob={lp:5.2f}  {t}')
    print('TEXT:', text)
