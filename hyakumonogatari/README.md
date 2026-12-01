# 百物語(怪談動画シリーズ)

百本の蝋燭を灯し、怪談をひとつ語るたびに一本ずつ消していく「百物語」を、第一話から順に一話ずつ動画にしていくシリーズです
(1280×720 / 24fps / 各話 約3分 / ナレーション・字幕つき)。
映像・効果音・環境音はすべてプログラムで生成しており、外部の画像・音素材は使っていません。

- **本編: `output/series/`** … 第一話「もういいかい」、第二話「押し入れ」。公開用のタイトル案・説明文は `output/series/metadata.md`
- 旧版: `output/nokori-sanwa/` … 最初に作った「残り三話」版(三話通しの総集編と、最終回・第百話の試作)

## シリーズの形

毎回「注意書き → 題字 → 導入(これまでの話数と残りの蝋燭)→ 一話 → 蝋燭が一本消える → 次回の札」で一本です。

- 座敷に並ぶ百本の蝋燭は、前の回までに消えたぶんは消えたまま。回を追うごとに少しずつ暗くなります
- 蝋燭は、語り手ではない誰かの息で消えます(その蝋燭の側の耳元で鳴る)。正体は最終回・第百話まで明かしません
- 蝋燭が消えたあと、遠くで子供の声が話数を数えます(字幕なし)。百まで数え終えるのが最終回です

## 作り方

```sh
pip install numpy scipy pillow opencv-python-headless pyworld pyopenjtalk
# voicevox_core は PyPI ではなく VOICEVOX CORE の GitHub Releases にある wheel を入れる

# 回は 1, 2, ...(シリーズ) / 100(最終回) / full(旧・総集編)
python3 tts.py 1 2          # 台本を VOICEVOX で合成 → build/<回>/voice/*.wav, timeline.json(読みも表示)
python3 audio.py 1          # 環境音・効果音を合成してナレーションとミックス → build/1/mix.wav
python3 render.py 1         # 全カットを描画して音声と合成 → output/series/hyakumonogatari_001.mp4(4コアで約6分)
python3 render.py 1 --thumb # サムネイル
python3 srt.py 1            # 字幕ファイル
python3 render.py 1 --stills 22,99,167   # 指定秒の静止画だけ確認
```

| ファイル | 役割 |
|---|---|
| `script.py` | 台本とタイムライン(場面転換・間・効果音のきっかけ)。話の一覧 `STORIES`、蝋燭が消える順番もここ |
| `tts.py` | ナレーション合成。読みは `kana` を出力して確認できる |
| `audio.py` | 低音の持続音、お鈴、拍子木、鈴虫、床のきしみ、息、心音、監視カメラのノイズ等を numpy で合成 |
| `render.py` | 百本の蝋燭の間・廊下・障子・監視カメラ映像・暗い画面の映り込み等を numpy / PIL / OpenCV で描画 |
| `srt.py` | タイムラインから字幕(SRT)を書き出す |

`tts.py` は VOICEVOX CORE のランタイムと音声モデル(`VOICEVOX_ORT` / `VOICEVOX_VVMS` で場所を指定)が必要です。

### 新しい話を足すには

1. `script.py` の `build()` の中に `story_xxx()` を書く(語りの台詞と、場面・効果音のきっかけを順に並べる)
2. `STORIES` に `3: ("題", "xxx")` のように登録し、`episode()` の中の対応表にも足す
3. その話だけの絵が要るなら `render.py` に場面を、音が要るなら `audio.py` に効果音を足す
   (蝋燭の間・題字・札・字幕・導入と締めは共通なので書かなくてよい)
4. `tts.py` → `audio.py` → `render.py` の順に実行

導入の「すでに○○の話が語られました」「残る蝋燭は○○本」、次回の札、蝋燭の本数、数える声は話数から自動で決まります。

## クレジット

音声合成に [VOICEVOX](https://voicevox.hiroshiba.jp/) を使用しています。公開時は次のクレジット表記が必要です(各動画の最後にも入れてあります)。

- VOICEVOX:青山龍星(語り)
- VOICEVOX:櫻歌ミコ(子供の声)
- VOICEVOX:玄野武宏(録画の中の男)

各キャラクターの利用規約は公開前にご確認ください。物語は書き下ろしのフィクションです。
