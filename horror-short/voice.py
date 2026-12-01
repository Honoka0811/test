# -*- coding: utf-8 -*-
"""ナレーションとセリフを VOICEVOX で合成して voice/*.wav と voice/durations.json に書き出す。
環境変数: VOICEVOX_ORT / VOICEVOX_VVMS / VOICEVOX_DICT (省略時は下の既定パス)
"""
import os, io, glob, json, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'voice')
SR = 48000

# id: (style, speed, pitch, intonation, text)
#  84 = 青山龍星 しっとり / 81 = 熱血 / 86 = 囁き / 46 = 小夜/SAYO
LINES = {
    'n1':  (84, 1.00, -0.02, 1.05, '終電を逃した夜。近道のつもりで、あの地下道に降りた。'),
    'n2':  (84, 0.97, -0.02, 1.00, '壁に、貼り紙があった。振り返らないでください。'),
    'n3':  (84, 0.97, -0.02, 1.00, '足音が響く。自分のと、もうひとつ。'),
    'n4':  (84, 0.95, -0.03, 1.00, '立ち止まる。足音は、一歩、多かった。'),
    'n5':  (84, 0.93, -0.03, 0.95, '俺は、振り返ってしまった。'),
    'n6':  (81, 1.12, 0.00, 1.10, '走った。出口のシャッターが、降りてくる!'),
    'n7':  (81, 1.10, 0.02, 1.20, '間に合え!'),
    'n8':  (84, 0.92, -0.03, 0.95, '助かった。そう、思った。'),
    'n9':  (84, 0.92, -0.03, 0.95, 'シャッターに、貼り紙が一枚。'),
    'n10': (86, 0.85, -0.02, 1.00, '次は、あなたの後ろ。'),
    'her': (46, 0.80, 0.06, 0.70, 'こっち。'),
}

def engine():
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
    import pyopenjtalk
    d = os.environ.get('VOICEVOX_DICT') or os.path.join(os.path.dirname(pyopenjtalk.__file__), 'open_jtalk_dic_utf_8-1.11')
    ort = Onnxruntime.load_once(filename=os.environ.get('VOICEVOX_ORT',
        '/home/user/vv/ort/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so'))
    s = Synthesizer(ort, OpenJtalk(d))
    for f in sorted(glob.glob(os.path.join(os.environ.get('VOICEVOX_VVMS', '/home/user/vv/vvms'), '*.vvm'))):
        with VoiceModelFile.open(f) as m:
            s.load_voice_model(m)
    return s

def main():
    os.makedirs(OUT, exist_ok=True)
    s = engine()
    durs = {}
    for k, (style, speed, pitch, into, text) in LINES.items():
        q = s.create_audio_query(text, style)
        q.speed_scale = speed; q.pitch_scale = pitch; q.intonation_scale = into
        q.pre_phoneme_length = 0.05; q.post_phoneme_length = 0.1
        wav = s.synthesis(q, style)
        with wave.open(io.BytesIO(wav)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if sr != SR:
            from scipy.signal import resample_poly
            x = resample_poly(x, SR, sr).astype(np.float32)
        idx = np.where(np.abs(x) > 0.004)[0]
        x = x[max(0, idx[0] - 960): idx[-1] + 2400]
        with wave.open(os.path.join(OUT, k + '.wav'), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
        durs[k] = round(len(x) / SR, 3)
        print(f'{k:4s} {durs[k]:5.2f}s  {text}')
    json.dump(durs, open(os.path.join(OUT, 'durations.json'), 'w'), indent=1)

if __name__ == '__main__':
    main()
