# -*- coding: utf-8 -*-
"""VOICEVOX CORE(ずんだもん)の薄いラッパー。"""
import os, io, wave, glob
import numpy as np

def _dict_dir():
    d = os.environ.get('VOICEVOX_DICT')
    if d: return d
    import pyopenjtalk
    d = os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')
    if not os.path.isdir(d): pyopenjtalk.g2p('あ')  # 初回は辞書をダウンロード
    return d

# Open JTalk の読み間違いを AquesTalk 風記法で上書きする(キーは誤って解析されたアクセント句のカナ)
FIXES = {
    'パラジュウム': "パラジ'ウム",
    'ルテニュウム': "ルテニ'ウム",
    'ロジュウム': "ロジ'ウム",
    'トップジュウ': "ト'ップ",
    'ニオ': "ジュウニ'オ",
}

class Zundamon:
    def __init__(self, style=None):
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
            '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
        self.synth = Synthesizer(ort, OpenJtalk(_dict_dir()))
        for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
            with VoiceModelFile.open(f) as m:
                self.synth.load_voice_model(m)
        self.style = int(style if style is not None else os.environ.get('VOICEVOX_STYLE', '3'))  # 3 = ずんだもん ノーマル

    def query(self, text):
        """読み間違いを FIXES で直した AudioQuery を返す。"""
        q = self.synth.create_audio_query(text, self.style)
        phrases, out, changed = list(q.accent_phrases), [], False
        for p in phrases:
            k = ''.join(m.text for m in p.moras)
            prev = ''.join(m.text for m in out[-1].moras) if out else ''
            fix = FIXES.get(k)
            if k == 'ヨエンナ' and prev.endswith('テン'):   # 小数点のあとの「4円」は「よんえん」
                fix = "ヨ'ンエンナ"
            if fix:
                new = list(self.synth.create_accent_phrases_from_kana(fix, self.style))
                new[-1].pause_mora = p.pause_mora
                out += new; changed = True
            else:
                out.append(p)
        if changed:
            q.accent_phrases = self.synth.replace_mora_data(out, self.style)
        return q

    def kana(self, text):
        q = self.query(text)
        return '/'.join(''.join(m.text for m in p.moras) + ('、' if p.pause_mora else '') for p in q.accent_phrases)

    def __call__(self, text, speed=1.0, intonation=1.0, pitch=0.0):
        q = self.query(text)
        q.speed_scale = speed
        q.intonation_scale = intonation
        q.pitch_scale = pitch
        q.pre_phoneme_length = 0.05
        q.post_phoneme_length = 0.05
        wav = self.synth.synthesis(q, self.style)
        with wave.open(io.BytesIO(wav)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        return x, sr
