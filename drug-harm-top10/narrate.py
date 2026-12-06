# -*- coding: utf-8 -*-
"""ナレーション(VOICEVOX:四国めたん)を合成し、タイムラインと音声ミックスを書き出す。

映像は音声に合わせる方式: セリフごとに合成 → 実際の長さから開始/終了時刻を決め、
timeline.js(render.html が読む)と字幕 SRT、BGM 入りの output/mix.wav を出力する。
使い方: python3 narrate.py
環境変数:
  VOICEVOX_ORT   libvoicevox_onnxruntime.so のパス
  VOICEVOX_VVMS  *.vvm を置いたディレクトリ(四国めたんは 0.vvm)
  VOICEVOX_DICT  Open JTalk 辞書ディレクトリ(省略時は pyopenjtalk 同梱のもの)
  VOICEVOX_STYLE スタイルID(既定 2 = 四国めたん ノーマル。0 あまあま / 6 ツンツン / 4 セクシー)
  VOICEVOX_SPEED 話速(既定 1.3)
"""
import os, io, json, wave, glob
import numpy as np
import bgm as bgm_mod

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'output'); os.makedirs(OUT, exist_ok=True)
SR = 48000
FPS = 30
SPEED = float(os.environ.get('VOICEVOX_SPEED', '1.3'))
LEAD = 0.35    # 動画の頭の無音
TAIL = 1.8     # 最後のセリフのあと、クレジットを見せる時間

# (ID, 読み上げ用テキスト, 字幕テキスト, 次のセリフまでの間[秒])
# ID は render.html の演出と対応する。
CUES = [
    ('intro1', 'いちばんヤバい薬物は、どれかしら？', 'いちばんヤバい薬物は、どれかしら?', 0.2),
    ('intro2', 'イギリスの専門家が、二千十年に採点した、ランキングよ。',
               'イギリスの専門家が、2010年に\n採点したランキングよ。', 0.4),
    ('r10', '第十位、ベンゾジアゼピン。乱用の話よ。処方薬は、自己判断でやめないでね。',
            '第10位、ベンゾジアゼピン。乱用の話よ。\n処方薬は、自己判断でやめないでね。', 0.25),
    ('r9', '第九位、ジーエイチビー。わずかな量の差で、命に関わるの。', '第9位、GHB。\nわずかな量の差で、命に関わるの。', 0.25),
    ('r8', '第八位、大麻。若いほど、心の病気のリスクが上がるわ。', '第8位、大麻。\n若いほど、心の病気のリスクが上がるわ。', 0.25),
    ('r7', '第七位、アンフェタミン。', '第7位、アンフェタミン。', 0.35),
    ('r6', '第六位、タバコ。長期の死者数は、最大級。', '第6位、タバコ。\n長期の死者数は最大級。', 0.25),
    ('r5', '第五位、コカイン。心筋梗塞や、脳卒中を招くわ。', '第5位、コカイン。\n心筋梗塞や脳卒中を招くわ。', 0.25),
    ('r4', '第四位、メタンフェタミン。にほんで、乱用が最も多い覚醒剤ね。', '第4位、メタンフェタミン。\n日本で乱用が最も多い覚醒剤ね。', 0.25),
    ('r3', '第三位、クラック・コカイン。依存になるのが、とにかく早いの。', '第3位、クラック・コカイン。\n依存になるのが、とにかく早いの。', 0.25),
    ('r2', '第二位、ヘロイン。呼吸が止まって、命を落とすわ。', '第2位、ヘロイン。\n呼吸が止まって、命を落とすわ。', 0.3),
    ('drum', 'そして、第一位は', 'そして、第1位は……', 0.8),
    ('r1', 'アルコール。そう、お酒よ。', 'アルコール。そう、お酒よ。', 0.3),
    ('r1b', '事故や暴力など、周りへの害が、飛び抜けているの。', '事故や暴力など、\n周りへの害が飛び抜けているの。', 0.35),
    ('fent', 'ちなみに、フェンタニルは当時の対象外。ごく微量で、命に関わるわ。',
             'ちなみに、フェンタニルは当時の対象外。\nごく微量で命に関わるわ。', 0.35),
    ('outro', '合法でも、害は大きいの。順位が低くても、安全ではないわ。', '合法でも、害は大きいの。\n順位が低くても、安全ではないわ。', 0.0),
]


def _dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d: return d
    import pyopenjtalk
    pyopenjtalk.g2p('あ')  # 初回は辞書をダウンロードする
    return os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')


class Voicevox:
    def __init__(self):
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
            '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
        self.synth = Synthesizer(ort, OpenJtalk(_dict_dir()))
        for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
            with VoiceModelFile.open(f) as m:
                self.synth.load_voice_model(m)
        self.style = int(os.environ.get('VOICEVOX_STYLE', '2'))
        name = next((c.name + '/' + st.name) for c in self.synth.metas() for st in c.styles if st.id == self.style)
        print('engine: VOICEVOX', name)

    def __call__(self, text):
        q = self.synth.create_audio_query(text, self.style)
        q.speed_scale = SPEED
        q.intonation_scale = 1.15
        q.pre_phoneme_length = 0.05
        q.post_phoneme_length = 0.05
        wav = self.synth.synthesis(q, self.style)
        with wave.open(io.BytesIO(wav)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        return x, sr, q.kana


def resample(x, sr):
    if sr == SR: return x
    n = int(len(x) * SR / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def write_wav(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    print('wrote', path)


engine = Voicevox()

# ---------- 合成してタイムラインを決める ----------
clips, timeline, t = [], [], LEAD
for cid, read, sub, gap in CUES:
    x, sr, kana = engine(read)
    x = resample(x, sr)
    idx = np.where(np.abs(x) > 0.004)[0]
    x = x[max(0, idx[0] - 600): idx[-1] + 1800]
    f = min(480, len(x) // 4)
    x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    start, end = t, t + len(x) / SR
    print(f'{start:6.2f}–{end:6.2f}  {cid:7s} {kana}')
    clips.append((start, x)); timeline.append({'id': cid, 'start': round(start, 3), 'end': round(end, 3), 'sub': sub})
    t = end + gap
TOTAL = np.ceil((t + TAIL) * FPS) / FPS
print(f'total {TOTAL:.2f}s')

voice = np.zeros(int(TOTAL * SR), dtype=np.float32)
for start, x in clips:
    s = int(start * SR); voice[s:s + len(x)] += x
voice = voice / (np.max(np.abs(voice)) or 1) * 0.85
write_wav(os.path.join(OUT, 'narration.wav'), voice)

with open(os.path.join(HERE, 'timeline.js'), 'w', encoding='utf-8') as fjs:
    fjs.write('// narrate.py が生成(ナレーションの実測時刻)。手で編集しない。\n')
    fjs.write('window.TIMELINE = ' + json.dumps({'fps': FPS, 'duration': float(TOTAL), 'cues': timeline}, ensure_ascii=False, indent=1) + ';\n')
print('wrote timeline.js')


def _ts(sec):
    ms = int(round(sec * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


with open(os.path.join(OUT, 'subtitles_ja.srt'), 'w', encoding='utf-8') as fs:
    for i, c in enumerate(timeline, 1):
        nxt = timeline[i]['start'] if i < len(timeline) else TOTAL
        fs.write(f"{i}\n{_ts(c['start'])} --> {_ts(min(c['end'] + 0.25, nxt - 0.02))}\n{c['sub']}\n\n")
print('wrote subtitles_ja.srt')

# ---------- BGM + 効果音をダッキングしながらミックス ----------
cue = {c['id']: c for c in timeline}
music = bgm_mod.generate(
    float(TOTAL), t_ranks=cue['r10']['start'], t_break=cue['drum']['start'], t_reveal=cue['r1']['start'],
    rank_times=[cue[f'r{k}']['start'] for k in range(10, 1, -1)])
music = np.pad(music, (0, max(0, len(voice) - len(music))))[:len(voice)]
write_wav(os.path.join(OUT, 'bgm.wav'), music)
hop = SR // 20
rms = np.sqrt(np.mean(voice[:len(voice) // hop * hop].reshape(-1, hop) ** 2, axis=1))
envl = np.zeros_like(rms)
for i, v in enumerate(rms):
    envl[i] = max(v, (envl[i - 1] if i else 0.0) * 0.9)
envl = np.pad(np.repeat(envl, hop), (0, len(voice) - len(rms) * hop))
speech = np.clip(envl / 0.12, 0, 1)
BGM_SILENT, BGM_SPEECH = 0.42, 0.15   # 無音時 / 発話時の BGM ゲイン(線形)
gain = BGM_SILENT - (BGM_SILENT - BGM_SPEECH) * speech
k = SR // 10
gain = np.convolve(gain, np.ones(k) / k, mode='same')
mixed = voice + music * gain
mixed = mixed / max(1.0, np.max(np.abs(mixed)) / 0.95)
write_wav(os.path.join(OUT, 'mix.wav'), mixed)
