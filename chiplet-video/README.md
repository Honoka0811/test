# 図解でわかるチップレット（ショート動画）

完成品: `../chiplet_short.mp4`（1080×1920 / 約2分18秒 / ナレーション・BGM付き）

ナレーション音声: **VOICEVOX:四国めたん**（ノーマル）
動画を公開する際は、上記クレジットを概要欄などにも記載してください。

## 作り直す手順
1. `npm i @fontsource/noto-sans-jp@5 playwright`
2. Python 環境に `voicevox_core`（GitHub Releases の wheel）、`numpy`、`pyopenjtalk-plus`（辞書として使用）を入れる
3. `python narr.py <libvoicevox_onnxruntime.so> <open_jtalk 辞書ディレクトリ> <voicevox_vvm/vvms/0.vvm>`
   → `narr/*.wav` とその長さ
4. `node capture.js video silent.mp4` → ナレーションに合わせて場面を伸ばし、映像を書き出す（`timeline.json` も出力）
5. `python mix.py` → ナレーション＋BGM（ナレーション中は音量を下げる）を `audio.wav` に
6. `ffmpeg -i silent.mp4 -i audio.wav -map 0:v -map 1:a -c:v copy -af loudnorm=I=-14 -c:a aac -b:a 192k -shortest out.mp4`
