"""台本の読み(カナ)を確認する。VOICEVOXが意図どおり読むかの事前チェック用。"""
import json, os
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
HERE = os.path.dirname(os.path.abspath(__file__)); V = f"{HERE}/.cache/vv"
ort = Onnxruntime.load_once(filename=f"{V}/voicevox_onnxruntime-linux-x64-1.17.3/lib/libvoicevox_onnxruntime.so.1.17.3")
syn = Synthesizer(ort, OpenJtalk(f"{V}/open_jtalk_dic_utf_8-1.11"))
with VoiceModelFile.open(f"{V}/0.vvm") as m: syn.load_voice_model(m)
sc = json.load(open(f"{HERE}/script.json"))
for s in sc["scenes"]:
    for c in s["chunks"]:
        q = syn.create_audio_query(c["read"], sc["styleId"])
        print(f'{c["read"]}\n   -> {q.kana}')
