# -*- coding: utf-8 -*-
"""content.json の原稿を VOICEVOX(青山龍星)で合成し、音声の長さからタイムラインを決める。
出力(output/):
  timeline.js       render.html が読むシーン/セグメントの開始・終了時刻
  narration.wav     ナレーションのみ
  mix.wav           ナレーション + BGM(発話中は自動で音量を下げる)
  subtitles_ja.srt  字幕
  narration_script.txt  原稿(時刻つき)
使い方: python3 narrate.py
環境変数: VOICEVOX_ORT / VOICEVOX_VVMS / VOICEVOX_DICT / VOICEVOX_STYLE(既定 13 = 青山龍星 ノーマル)
"""
import sys, os, io, json, wave, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, '..', 'pacific-war-analysis'))  # bgm.py を共用
import bgm as bgm_mod

SR = 48000
SPEED = 1.18        # 話速
LEAD = 0.7          # シーン開始 → 最初の発話までの間
GAP = 0.40          # 文と文の間
TAIL = 0.8          # 最後の発話 → シーン終了までの間

VV = os.environ.get('VOICEVOX_HOME', '/home/user/vv')
STYLE = int(os.environ.get('VOICEVOX_STYLE', '13'))

# 読み間違える固有名詞のユーザー辞書: (表記, 読み, アクセント核の位置)
USER_DICT = [
    ('紫電改', 'シデンカイ', 4),
]

def load_engine():
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
    ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
        os.path.join(VV, 'ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so')))
    from voicevox_core import UserDictWord
    from voicevox_core.blocking import UserDict
    jtalk = OpenJtalk(os.environ.get('VOICEVOX_DICT', os.path.join(VV, 'dict/open_jtalk_dic_utf_8-1.11')))
    ud = UserDict()
    for surface, yomi, accent in USER_DICT:
        ud.add_word(UserDictWord(surface=surface, pronunciation=yomi, accent_type=accent))
    jtalk.use_user_dict(ud)
    synth = Synthesizer(ort, jtalk)
    for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', os.path.join(VV, 'vvms')), '*.vvm'))):
        with VoiceModelFile.open(f) as m:
            synth.load_voice_model(m)
    name = next((c.name + '/' + st.name) for c in synth.metas() for st in c.styles if st.id == STYLE)
    print('engine: VOICEVOX', name)
    return synth

def resample(x, sr):
    if sr == SR: return x
    n = int(len(x) * SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)

def speak(synth, text):
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = SPEED
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.1
    wav = synth.synthesis(q, STYLE)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    x = resample(x, sr)
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[max(0, idx[0] - 1200): idx[-1] + 2400]
    f = min(600, len(x) // 4)
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x, q.kana

def write_wav(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    print('wrote', path)

def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}'

def main():
    os.makedirs(OUT, exist_ok=True)
    content = json.load(open(os.path.join(HERE, 'content.json'), encoding='utf-8'))
    synth = load_engine()
    t = 0.0
    clips = []      # (開始秒, 波形)
    scenes = []
    for sc in content['scenes']:
        s = {k: v for k, v in sc.items() if k != 'segs'}
        s['start'] = round(t, 3); s['segs'] = []
        if sc['segs']:
            t += LEAD
            for i, seg in enumerate(sc['segs']):
                x, kana = speak(synth, seg['read'])
                d = len(x) / SR
                clips.append((t, x))
                s['segs'].append({**{k: v for k, v in seg.items() if k != 'read'}, 'start': round(t, 3), 'end': round(t + d, 3)})
                print(f'{t:6.2f}s {d:5.2f}s  {seg["sub"]}\n               {kana}')
                t += d + (GAP if i < len(sc['segs']) - 1 else TAIL)
        else:
            t += sc.get('hold', 3.0)
        s['end'] = round(t, 3)
        scenes.append(s)
    total = round(t, 3)
    print(f'total {total:.1f}s')

    with open(os.path.join(OUT, 'timeline.js'), 'w', encoding='utf-8') as f:
        f.write('// narrate.py が生成(手で編集しない)\nwindow.TIMELINE = ' +
                json.dumps({'title': content['title'], 'duration': total, 'scenes': scenes}, ensure_ascii=False, indent=1) + ';\n')
    print('wrote timeline.js')

    track = np.zeros(int(total * SR) + 1, dtype=np.float32)
    for start, x in clips:
        a = int(start * SR); b = min(a + len(x), len(track))
        track[a:b] += x[:b - a]
    track = track / (np.max(np.abs(track)) or 1) * 0.85
    write_wav(os.path.join(OUT, 'narration.wav'), track)

    with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f, \
         open(os.path.join(OUT, 'narration_script.txt'), 'w', encoding='utf-8') as g:
        n = 0
        for s in scenes:
            for seg in s['segs']:
                n += 1
                f.write(f"{n}\n{ts(seg['start'])} --> {ts(min(seg['end'] + 0.3, total))}\n{seg['sub']}\n\n")
                g.write(f"[{seg['start']:6.1f}s] {seg['sub']}\n")
    print('wrote subtitles_ja.srt / narration_script.txt')

    # ---------- BGM をダッキングしながらミックス ----------
    music = bgm_mod.generate(total, seed=11)
    music = np.pad(music, (0, max(0, len(track) - len(music))))[:len(track)]
    hop = SR // 20
    rms = np.sqrt(np.mean(track[:len(track) // hop * hop].reshape(-1, hop) ** 2, axis=1))
    envl = np.zeros_like(rms)
    for i, v in enumerate(rms):
        envl[i] = max(v, (envl[i - 1] if i else 0.0) * 0.9)   # リリース ≈ 0.5 秒
    envl = np.pad(np.repeat(envl, hop), (0, len(track) - len(rms) * hop))
    speech = np.clip(envl / 0.12, 0, 1)
    BGM_SILENT, BGM_SPEECH = 0.40, 0.16
    gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
    k = SR // 10
    gain = np.convolve(gain, np.ones(k) / k, mode='same')
    mixed = track + music * gain
    mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
    write_wav(os.path.join(OUT, 'mix.wav'), mixed)

if __name__ == '__main__':
    main()
