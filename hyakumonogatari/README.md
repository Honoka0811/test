# 百物語 — 残り三話(怪談動画)

百物語の「最後の三話」を語る、ナレーション付きの怪談動画です(1280×720 / 24fps / 約7分)。
映像・効果音・環境音はすべてプログラムで生成しており、外部の画像・音素材は使っていません。

- **完成動画: `output/hyakumonogatari.mp4`**
- 字幕ファイル: `output/subtitles_ja.srt`(動画にも同じ字幕を焼き込み済み)
- サムネイル: `output/thumbnail.jpg`

> ※ 大きな音と恐怖表現(終盤に一度だけ驚かせる演出)を含みます。冒頭に注意書きを入れてあります。

## 構成

| 時間 | 内容 |
|---|---|
| 0:00 | 注意書き → 題字「百物語 ― 残り三話」 |
| 0:12 | 導入。三本の蝋燭が灯る座敷 |
| 0:47 | **第九十八話「もういいかい」** 祖母の家の廊下で、数を数える子供の声 |
| 2:51 | **第九十九話「押し入れ」** 毎朝すこしだけ開いている押し入れと、午前二時の録画 |
| 5:03 | **第百話** 語ってはならない百話目。蝋燭を吹き消していたのは誰か |
| 6:11 | 最後の一本が消えたあと |

一話終わるごとに、蝋燭が一本ずつ「誰かの息」で吹き消されます(息の音は左耳→右耳→真後ろ)。

## 作り方

```sh
pip install numpy scipy pillow opencv-python-headless pyworld pyopenjtalk
# voicevox_core は PyPI ではなく VOICEVOX CORE の GitHub Releases にある wheel を入れる
python3 tts.py      # 台本 script.py を VOICEVOX で合成 → build/voice/*.wav, build/timeline.json
python3 audio.py    # 環境音・効果音を合成してナレーションとミックス → build/mix.wav
python3 render.py   # 全カットを描画して音声と合成 → output/hyakumonogatari.mp4(約250MB・4コアで約10分)
# 配布用に圧縮(コミットしてあるのはこちら。約38MB)
ffmpeg -i output/hyakumonogatari.mp4 -c:v libx264 -preset slow -crf 26 -pix_fmt yuv420p -c:a copy -movflags +faststart out.mp4
python3 render.py --stills 20,99,161.6   # 指定秒の静止画だけ確認
```

| ファイル | 役割 |
|---|---|
| `script.py` | 台本とタイムライン(場面転換・間・効果音のきっかけ) |
| `tts.py` | ナレーション合成。読みは `kana` を出力して確認できる |
| `audio.py` | 低音の持続音、お鈴、拍子木、鈴虫、床のきしみ、息、心音、監視カメラのノイズ等を numpy で合成 |
| `render.py` | 蝋燭の間・廊下・障子・監視カメラ映像・暗い画面の映り込み等を numpy / PIL / OpenCV で描画 |

`tts.py` は VOICEVOX CORE のランタイムと音声モデル(`VOICEVOX_ORT` / `VOICEVOX_VVMS` で場所を指定)が必要です。

## クレジット

音声合成に [VOICEVOX](https://voicevox.hiroshiba.jp/) を使用しています。公開時は次のクレジット表記が必要です(動画の最後にも入れてあります)。

- VOICEVOX:青山龍星(語り)
- VOICEVOX:櫻歌ミコ(子供の声)
- VOICEVOX:玄野武宏(録画の中の男)

各キャラクターの利用規約は公開前にご確認ください。物語は書き下ろしのフィクションです。
