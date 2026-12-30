# -*- coding: utf-8 -*-
"""scenes.json の原稿を VOICEVOX(ずんだもん)で合成し、ナレーション音声・タイムライン・字幕を書き出す。
使い方: python3 narrate.py
環境変数:
  VOICEVOX_ORT    libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS   *.vvm を置いたディレクトリ(ずんだもんは 0.vvm)
  VOICEVOX_DICT   Open JTalk 辞書ディレクトリ(省略時は pyopenjtalk 同梱のもの)
  VOICEVOX_STYLE  スタイルID(既定 3 = ずんだもん ノーマル。1 = あまあま, 7 = ツンツン)
  VOICE_SPEED     話速(既定 1.3)
"""
import os, io, json, wave, glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
SR = 48000
FPS = 30
STYLE = int(os.environ.get('VOICEVOX_STYLE', '3'))
SPEED = float(os.environ.get('VOICE_SPEED', '1.3'))
LEAD = {'intro': 0.4, 'rank': 0.5, 'outro': 0.4}   # シーン頭の間(順位バッジの演出ぶん)
GAP = 0.12          # 行間
TAIL = 0.35         # シーン末の間
OUTRO_TAIL = 1.8    # 最後のクレジット表示ぶん


def _dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d:
        return d
    import pyopenjtalk
    d = os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')
    if not os.path.isdir(d):
        pyopenjtalk.g2p('あ')  # 初回は辞書を自動ダウンロード
    return d


def load_synth():
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
    ort = Onnxruntime.load_once(filename=os.environ.get(
        'VOICEVOX_ORT', '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
    synth = Synthesizer(ort, OpenJtalk(_dict_dir()))
    for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
        with VoiceModelFile.open(f) as m:
            synth.load_voice_model(m)
    name = next(c.name + '/' + st.name for c in synth.metas() for st in c.styles if st.id == STYLE)
    print('voice: VOICEVOX', name, 'speed', SPEED)
    return synth


def speak(synth, text):
    q = synth.create_audio_query(text, STYLE)
    q.speed_scale = SPEED
    q.intonation_scale = 1.15
    q.pre_phoneme_length = 0.05
    q.post_phoneme_length = 0.08
    wav = synth.synthesis(q, STYLE)
    with wave.open(io.BytesIO(wav)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    n = int(len(x) * SR / sr)
    x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[max(0, idx[0] - 960): idx[-1] + 1920]
    f = min(480, len(x) // 4)
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x


def main():
    data = json.load(open(os.path.join(HERE, 'scenes.json'), encoding='utf-8'))
    synth = load_synth()
    clips, t = [], 0.0
    scenes = []
    for sc in data['scenes']:
        start = t
        t += LEAD[sc['type']]
        lines = []
        for ln in sc['lines']:
            x = speak(synth, ln['say'])
            a, b = t, t + len(x) / SR
            clips.append((a, x))
            lines.append({'sub': ln['sub'], 'start': round(a, 3), 'end': round(b, 3), 'tease': bool(ln.get('tease'))})
            t = b + ln.get('after', GAP)
        t += TAIL - GAP + (OUTRO_TAIL if sc['type'] == 'outro' else 0)
        t = round(t * FPS) / FPS  # シーン境界をフレームに合わせる
        o = {k: v for k, v in sc.items() if k != 'lines'}
        o.update(start=round(start, 3), end=round(t, 3), lines=lines)
        # 1位は「そして第1位は…」のあとで職業名を見せる
        j = 1 if lines[0]['tease'] else 0
        o['reveal'] = lines[j]['start'] if j else round(start + 0.15, 3)
        if sc['type'] == 'rank':
            # 年収バッジは「万円」を読む行で、ポイントはもう一方の行で出す
            rest = lines[j + 1:] if j else lines[1:]
            inc = next((l for l in rest if '万' in l['sub']), rest[-1])
            pt = next((l for l in rest if l is not inc), inc)
            o['tIncome'], o['tPoint'] = inc['start'], pt['start']
        scenes.append(o)
        print(f"{sc['id']:6s} {start:6.2f} → {t:6.2f}  ({t - start:4.1f}s)")
    total = t
    track = np.zeros(int(total * SR) + SR // 10, dtype=np.float32)
    for a, x in clips:
        s = int(a * SR)
        track[s:s + len(x)] += x[:len(track) - s]
    track = track / (np.max(np.abs(track)) or 1) * 0.9
    with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((track * 32767).astype(np.int16).tobytes())
    tl = {'fps': FPS, 'duration': round(total, 3), 'title': data['title'], 'scenes': scenes}
    json.dump(tl, open(os.path.join(OUT, 'timeline.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, 'timeline.js'), 'w', encoding='utf-8') as f:
        f.write('window.TIMELINE = ' + json.dumps(tl, ensure_ascii=False) + ';\n')

    def ts(v):
        ms = int(round(v * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
        i = 0
        for sc in scenes:
            for l in sc['lines']:
                i += 1
                f.write(f"{i}\n{ts(l['start'])} --> {ts(l['end'] + 0.1)}\n{l['sub']}\n\n")
    with open(os.path.join(HERE, 'narration_script.txt'), 'w', encoding='utf-8') as f:
        for sc in scenes:
            f.write(f"[{sc['id']}] " + ''.join(l['sub'] for l in sc['lines']) + '\n')
    print(f'total {total:.2f}s  → output/narration.wav, timeline.json, subtitles_ja.srt')


if __name__ == '__main__':
    main()
