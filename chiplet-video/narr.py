# Synthesize narration per scene with VOICEVOX (四国めたん / ノーマル); write narr/<key>.wav and narr/durations.json
# Credit required: 「VOICEVOX:四国めたん」
import numpy as np, wave, json, os, io, sys
from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
ORT_LIB, DICT_DIR, VVM = sys.argv[1], sys.argv[2], sys.argv[3]
STYLE_ID = 2  # 四国めたん ノーマル
os.makedirs('narr', exist_ok=True)
syn = Synthesizer(Onnxruntime.load_once(filename=ORT_LIB), OpenJtalk(DICT_DIR))
with VoiceModelFile.open(VVM) as m: syn.load_voice_model(m)
N = {
 's1': "チップレットとは、小さなチップを組み立てて、ひとつのプロセッサにする技術です。",
 's2': "なぜ分けるのでしょうか。チップを作るシリコンの円盤には、ランダムに欠陥が入ります。大きなチップほど欠陥に当たりやすく、ぶどまりが下がって、コストが上がります。さらに、露光装置の限界より大きなチップは、そもそも作れません。",
 's3': "そこで、機能ごとにチップを分割します。シーピーユーコアは最先端の3ナノで、アイオーは安い6ナノで作ります。組み合わせを変えれば、製品の作り分けも簡単です。",
 's4': "チップレットの構成要素は、ダイ、インターコネクト、インターフェース規格の、3つの層です。",
 's5': "ひとつめはダイ。計算をするコンピュートダイ、入出力を担うアイオーダイ、積み重ねたメモリのエイチビーエム、追加のキャッシュなど、機能ごとのシリコン片です。",
 's6a': "ふたつめはインターコネクト、つまりつなぎ方です。にてんごディー実装では、パッケージ基板の上にシリコンインターポーザを敷き、その上にダイを並べて、微細な配線で高速につなぎます。エーアイ向けジーピーユーで定番の、ティーエスエムシーのコワスが代表例です。",
 's6c': "では、なぜツーディーではなく、にてんごディーと呼ぶのでしょうか。ダイ自体は横に並んでいるだけなので、ここはツーディーです。しかし土台のインターポーザは、シリコンを縦に貫く電極、ティーエスブイなど、スリーディーの技術で作られています。平面の配置と、立体の技術の中間。だから、にてんごディーなのです。",
 's6b': "さらに、ダイを縦に積み重ねるのが、スリーディー積層です。銅と銅を直接つなぐハイブリッドボンディングで、最も高い密度で接続できます。ただし、熱がこもりやすいのが課題です。",
 's7': "みっつめはインターフェース規格。ユーシーアイイーは、メーカーが違うダイどうしでもつなげる、共通の規格です。いわば、チップ版のユーエスビーです。",
 's8': "エーエムディーのライゼンやエピック、エヌビディアのブラックウェル、アップルのエムウルトラ、インテルのコアウルトラ。最先端のチップは、すでにチップレットが主流です。",
 's9': "まとめです。何を作るかのダイ、どうつなぐかのインターコネクト、どう話すかの規格。大きな一枚のチップから、小さな部品を組み立てる時代へ。",
}
dur = {}
for k, t in N.items():
    q = syn.create_audio_query(t, STYLE_ID)
    q.speed_scale = 1.12; q.intonation_scale = 1.1; q.output_sampling_rate = 48000
    w = wave.open(io.BytesIO(syn.synthesis(q, STYLE_ID)))
    sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    x = x / max(1, np.abs(x).max()) * 0.9 * 32767
    nz = np.where(np.abs(x) > 300)[0]
    x = x[max(0, nz[0] - 800): nz[-1] + 2400]
    o = wave.open(f'narr/{k}.wav', 'wb'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
    o.writeframes(x.astype(np.int16).tobytes()); o.close()
    dur[k] = round(len(x) / sr, 3)
json.dump({'sr': sr, 'dur': dur}, open('narr/durations.json', 'w'), indent=1)
print(dur, sum(dur.values()))
