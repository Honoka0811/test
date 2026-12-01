# -*- coding: utf-8 -*-
"""ナレーション(narrate.py)に BGM(bgm.py)をダッキングしながら重ね、映像(capture.js)と合わせて完成版 mp4 を作る。
音量は 2 パスの loudnorm で -14 LUFS(YouTube 基準)にそろえる。
使い方: python3 mix.py
"""
import os, json, wave, subprocess
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
SR = 48000
SRC = os.path.join(OUT, 'fab_tour_silent.mp4')
DST = os.path.join(OUT, 'semiconductor_fab_tour.mp4')

total = json.load(open(os.path.join(OUT, 'timeline.json'), encoding='utf-8'))['duration']
with wave.open(os.path.join(OUT, 'narration.wav')) as w:
    voice = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
n = int(total * SR)
voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]

music = bgm_mod.generate(total)[:n]
with wave.open(os.path.join(OUT, 'bgm.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((music * 32767).astype(np.int16).tobytes())

# ナレーションの包絡(50ms RMS、リリース約 0.5 秒)に合わせて BGM を下げる
hop = SR // 20
rms = np.sqrt(np.mean(voice[:n // hop * hop].reshape(-1, hop) ** 2, axis=1))
env = np.zeros_like(rms)
for i, v in enumerate(rms):
    env[i] = max(v, (env[i - 1] if i else 0.0) * 0.9)
env = np.pad(np.repeat(env, hop), (0, n - len(rms) * hop))
speech = np.clip(env / 0.10, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.17, 0.065     # 無音時 / 発話時の BGM ゲイン
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 8
gain = np.convolve(gain, np.ones(k) / k, mode='same')
mixed = voice[:, None] + music * gain[:, None]
mixed /= max(1.0, np.max(np.abs(mixed)) / 0.95)
MIX = os.path.join(OUT, 'mix.wav')
with wave.open(MIX, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mixed * 32767).astype(np.int16).tobytes())

# 2 パス loudnorm
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True)
m = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
      f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-map', '0:v', '-map', '1:a',
                # 配布しやすいサイズに再エンコード(capture.js の出力は高画質の中間ファイル)
                '-c:v', 'libx264', '-crf', os.environ.get('CRF', '23'), '-preset', 'slow', '-pix_fmt', 'yuv420p',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                '-af', af, '-ar', '48000', '-ac', '2', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart',
                '-metadata', 'title=半導体工場のなかをのぞいてみよう', DST], check=True)
os.remove(MIX)
print('wrote', DST)
