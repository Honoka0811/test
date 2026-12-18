# -*- coding: utf-8 -*-
"""シーンごとのナレーションを VOICEVOX(ずんだもん)で合成し、
シーン尺・字幕タイミングを output/timeline.js / output/subtitles_ja.srt に書き出す。
シーンの長さはナレーションの長さに合わせて自動で決まる(render.html は timeline.js を読む)。
使い方: python3 narrate.py
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  *.vvm を置いたディレクトリ(ずんだもんは 0.vvm)
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ
  VOICEVOX_STYLE スタイルID(既定 3 = ずんだもん ノーマル)
"""
import os, io, wave, glob, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output')
os.makedirs(OUT, exist_ok=True)
SR = 48000
LEAD = 0.35   # シーン開始 → 発話開始
TAIL = 0.55   # 発話終了 → 次のシーン
MAX_TOTAL = 59.0  # YouTube ショート向けに 60 秒未満へ収める

# (シーンID, 読み上げ用テキスト, 字幕テキスト)  ※読みを安定させるため数字は漢数字/かなで書く
SCRIPT = [
    ('title', '公立大学だけのランキング、トップテンを発表するのだ！',
              '公立大学だけのランキング、TOP10を発表するのだ！'),
    ('r10-8', '十位は、教員養成で有名な、つる文科大学。九位は高崎経済大学、八位は北九州市立大学なのだ。',
              '10位は教員養成で有名な都留文科大学。9位は高崎経済大学、8位は北九州市立大学なのだ。'),
    ('r7-6', '七位は京都府立大学。六位は、学部がたくさんある兵庫県立大学なのだ。',
             '7位は京都府立大学。6位は、学部がたくさんある兵庫県立大学なのだ。'),
    ('r5-4', '五位は、授業がぜんぶ英語の国際教養大学！四位は、医学部と薬学部が強い、名古屋市立大学なのだ。',
             '5位は、授業がぜんぶ英語の国際教養大学！4位は、医学部と薬学部が強い名古屋市立大学なのだ。'),
    ('r3', '三位は横浜市立大学。医学部に加えて、データサイエンス学部も人気なのだ。',
           '3位は横浜市立大学。医学部に加えて、データサイエンス学部も人気なのだ。'),
    ('r2', '二位は東京都立大学。首都圏の総合大学で、理系に強いのだ。',
           '2位は東京都立大学。首都圏の総合大学で、理系に強いのだ。'),
    ('r1', 'そして一位は、大阪公立大学！ふたつの大学が統合してできた、公立で最大級の大学なのだ！',
           'そして1位は、大阪公立大学！2つの大学が統合してできた、公立で最大級の大学なのだ！'),
    ('end', '順位は、比べ方や学部で変わるのだ。志望校は、学部ごとにチェックするのだ！',
            '順位は比べ方や学部で変わるのだ。志望校は学部ごとにチェックするのだ！'),
]
MIN_DUR = {'title': 4.0, 'end': 6.5}   # 最後は一覧を読めるよう長めに

class Engine:
    def __init__(self):
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
            '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
        self.synth = Synthesizer(ort, OpenJtalk(os.environ.get('VOICEVOX_DICT', '/home/user/vv/open_jtalk_dic_utf_8-1.11')))
        for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
            with VoiceModelFile.open(f) as m:
                self.synth.load_voice_model(m)
        self.style = int(os.environ.get('VOICEVOX_STYLE', '3'))
        name = next(c.name + '/' + st.name for c in self.synth.metas() for st in c.styles if st.id == self.style)
        print('engine: VOICEVOX', name)

    def kana(self, text):
        q = self.synth.create_audio_query(text, self.style)
        return q.kana

    def __call__(self, text, speed):
        q = self.synth.create_audio_query(text, self.style)
        q.speed_scale = speed
        q.intonation_scale = 1.15
        q.pre_phoneme_length = 0.05
        q.post_phoneme_length = 0.1
        wav = self.synth.synthesis(q, self.style)
        with wave.open(io.BytesIO(wav)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if sr != SR:
            n = int(len(x) * SR / sr)
            x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
        idx = np.where(np.abs(x) > 0.004)[0]
        if len(idx):
            x = x[max(0, idx[0] - 1200): idx[-1] + 2400]
        f = min(600, len(x) // 4)
        x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        return x

engine = Engine()
if os.environ.get('SHOW_KANA'):
    for _, r, _ in SCRIPT:
        print(engine.kana(r))

speed = 1.15
for _ in range(6):
    clips = [engine(r, speed) for _, r, _ in SCRIPT]
    durs = [max(MIN_DUR.get(sid, 0), LEAD + len(x) / SR + TAIL) for (sid, _, _), x in zip(SCRIPT, clips)]
    total = sum(durs)
    print(f'speed={speed:.2f} total={total:.1f}s')
    if total <= MAX_TOTAL:
        break
    speed *= 1.04

scenes, cues = [], []
track = np.zeros(int(total * SR) + SR, dtype=np.float32)
t = 0.0
for (sid, _, sub), x, d in zip(SCRIPT, clips, durs):
    s = int((t + LEAD) * SR)
    track[s:s + len(x)] += x
    scenes.append({'id': sid, 'start': round(t, 3), 'dur': round(d, 3)})
    cues.append({'a': round(t + LEAD, 3), 'b': round(t + LEAD + len(x) / SR, 3), 'text': sub})
    print(f'{t:5.1f}s  {d:4.1f}s  {sub[:20]}…')
    t += d
track = track[:int(total * SR)]
track = track / (np.max(np.abs(track)) or 1) * 0.85

with wave.open(os.path.join(OUT, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((track * 32767).astype(np.int16).tobytes())

with open(os.path.join(OUT, 'timeline.js'), 'w', encoding='utf-8') as f:
    f.write('window.TIMELINE = ' + json.dumps({'total': round(total, 3), 'scenes': scenes, 'cues': cues},
                                              ensure_ascii=False, indent=1) + ';\n')

def _ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); sec = t % 60
    ms = int(round((sec - int(sec)) * 1000))
    return f'{h:02d}:{m:02d}:{int(sec):02d},{min(ms, 999):03d}'
with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as f:
    for i, c in enumerate(cues, 1):
        f.write(f"{i}\n{_ts(c['a'])} --> {_ts(min(c['b'] + 0.3, total))}\n{c['text']}\n\n")
print('wrote narration.wav, timeline.js, subtitles_ja.srt  total', round(total, 2), 's')
