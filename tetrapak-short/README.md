# 牛乳パックの底の「Tetra Pak」って何？（ショート動画）

- 完成動画: `tetrapak_short.mp4`（1080×1920 縦型 / 30fps / 約53秒）
- ナレーション: VOICEVOX:四国めたん（あまあま）※声のスタイルは synth.py の STYLE_ID で変更（ノーマル=2, あまあま=0, ツンツン=6, セクシー=4）
- BGM: `bgm.py` でプログラム生成したオリジナル曲
- フォント: M PLUS Rounded 1c（SIL OFL 1.1、`fonts/FONT_LICENSE.txt`）

## 作り直す手順

`./make.sh <VOICEVOXのフォルダ>` で以下の2〜5をまとめて実行します。

1. VOICEVOX CORE 0.16 の Python wheel、`0.vvm`、`voicevox_onnxruntime-linux-x64-1.17.3`、`open_jtalk_dic_utf_8-1.11` を1つのフォルダに置く
2. `python3 synth.py <そのフォルダ>` … `script.json` からナレーションと `build/timeline.json` を作成
3. `python3 bgm.py <秒数>` … `build/bgm.wav` を作成（秒数は synth.py の最後に表示される total）
4. `node capture.js 30` … `video.html` を1コマずつ撮影して `build/video_noaudio.mp4` を作成
5. ffmpeg で音声を合成（BGM はナレーション中に自動で音量が下がるサイドチェイン設定）

台本（字幕と読み上げ）は `script.json`、画面のデザインは `video.html` で編集できます。
