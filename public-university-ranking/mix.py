# -*- coding: utf-8 -*-
"""ナレーション(output/narration.wav)に BGM をダッキングしながらミックスし、映像と合成する。
使い方: python3 mix.py [入力mp4(無音)] [出力mp4]
"""
import sys, os, wave, subprocess
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'output', 'video_silent.mp4')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'output', 'public_univ_ranking.mp4')
SR = bgm_mod.SR

with wave.open(os.path.join(HERE, 'output', 'narration.wav')) as w:
    voice = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
total = len(voice) / SR
music = bgm_mod.generate(total)[:len(voice)]
with wave.open(os.path.join(HERE, 'output', 'bgm.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((music * 32767).astype(np.int16).tobytes())

# ダッキング: 声の包絡(50ms RMS、リリース約0.5秒)で BGM ゲインを下げる
hop = SR // 20
rms = np.sqrt(np.mean(voice[:len(voice) // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms):
    envl[i] = max(v, (envl[i - 1] if i else 0.0) * 0.9)
envl = np.pad(np.repeat(envl, hop), (0, len(voice) - len(rms) * hop))
speech = np.clip(envl / 0.05, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.32, 0.11
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 10
gain = np.convolve(gain, np.ones(k) / k, mode='same')
bed = music * gain
mixed = voice + bed
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
sp = np.convolve(np.abs(voice), np.ones(4800) / 4800, 'same') > 0.02
db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
print(f'声 {db(voice[sp]):.1f} dB / 発話中のBGM {db(bed[sp]):.1f} dB / 無音部のBGM {db(bed[~sp]):.1f} dB')
MIX = os.path.join(HERE, 'output', 'mix.wav')
with wave.open(MIX, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mixed * 32767).astype(np.int16).tobytes())

# 2パス loudnorm で -14 LUFS(YouTube 基準)へ線形正規化し、ステレオ AAC で多重化
import json, re
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', MIX, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json',
                    '-f', 'null', '-'], capture_output=True, text=True)
m = json.loads(re.search(r'\{[^{}]*\}\s*$', r.stderr).group(0))
af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
      f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,volume=1.1dB")
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', SRC, '-i', MIX, '-map', '0:v', '-map', '1:a',
                '-c:v', 'copy', '-af', af, '-ac', '2', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k',
                '-shortest', '-movflags', '+faststart', DST], check=True)
print('wrote', DST)
