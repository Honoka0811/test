# 振り返るな — ホラーショート動画

終電を逃した男が、近道の地下道で「振り返らないでください」という貼り紙を見つける。
一人称視点の縦型ホラーショート(1080×1920 / 30fps / 58秒)。ナレーション・字幕・効果音つき。

- **完成動画: `output/furikaeruna.mp4`**
- サムネイル3案: `output/thumbnail_A.jpg` `_B` `_C`(`thumbnail.jpg` は A と同じ)
- タイトル案・説明文案・タグ: `output/metadata.md`
- 字幕ファイル: `output/subtitles_ja.srt`(動画にも焼き込み済み)

映像は three.js で組んだ 3D の地下道をフレーム単位で描画したもので、画像・動画・音の素材は一切使っていません
(テクスチャは Canvas 2D、効果音は numpy で合成)。スマホ画面やチャット画面は出てきません。

## 構成

| 時間 | 場面 | 内容 |
|---|---|---|
| 0:00–0:01 | フック | 奥から順に蛍光灯が落ちてくる。「この地下道では 絶対に 振り返るな」 |
| 0:01–0:07 | 階段 | 雨の夜、地下道へ降りる |
| 0:07–0:12 | 貼り紙 | 壁に手書きの「振り返らないでください」 |
| 0:12–0:23 | 足音と影 | 足音がひとつ多い。立ち止まると、床の自分の影の隣に、もうひとつ影が立ち上がる |
| 0:23–0:29 | 振り返る | 奥から灯りが消えるたび、ひとつ手前の灯りの下に「それ」がいる |
| 0:29–0:36 | 逃走 | 暗闇を全力で走る → 降りてくるシャッターの下へスライディング → 隙間から伸びる腕 |
| 0:36–0:46 | 静寂 | 叩かれてへこむシャッター。助かった、と思った矢先に貼り紙「うしろに います」 |
| 0:46–0:51 | 結末 | 振り返っても誰もいない。「こっち。」 |
| 0:52–0:58 | タイトル | 振り返るな |

## 作り直す方法

```bash
cd horror-short
npm install                 # three.js とフォント(Shippori Mincho / Yomogi)
python3 voice.py            # ナレーション合成 → voice/*.wav(VOICEVOX が必要。下記)
node export_events.mjs      # 時間軸のイベントを events.json に書き出す
python3 sound.py            # 効果音・環境音を合成してナレーションとミックス → output/mix.wav
./render_all.sh             # 全 1740 フレームを frames/ に描画(ソフトウェア描画で 40 分ほど)
./build.sh                  # frames/ + mix.wav → output/furikaeruna.mp4
node thumb.js               # サムネイル
```

一部だけ直したいときは `node capture.js 開始フレーム 終了フレーム` でその範囲だけ描き直せます。
`node still.js 出力先 12.5 28.4 ...` で任意の時刻の静止画を確認できます。

| ファイル | 役割 |
|---|---|
| `timeline.mjs` | 時間軸のすべて。カメラ・蛍光灯・シャッター・怪異の状態・字幕を「時刻 t の関数」として定義 |
| `scene.mjs` | 地下道と怪異の 3D モデル、照明、火花や雨、画面効果(ブルーム・グレイン・色収差・グリッチ)、文字の描画 |
| `textures.mjs` | 壁タイル・床・シャッター・貼り紙・怪異の顔などのテクスチャ生成 |
| `render.html` | 描画ページ。ブラウザで開くとプレビュー再生(`?t=20` で 20 秒から) |
| `capture.js` / `still.js` | Playwright(Chromium)でフレームを書き出す |
| `voice.py` | ナレーション原稿と VOICEVOX の設定 |
| `sound.py` | 足音・消灯音・心音・息・シャッター・絶叫・残響などの合成とミックス |
| `build.sh` | エンコード(H.264 + AAC、音量は約 -15 LUFS。`--audio-only` で音だけ差し替え) |

ナレーションの文言は `voice.py` の `LINES`、字幕は `timeline.mjs` の `CAPTIONS` にあります。
ナレーションの長さが変わったら `timeline.mjs` の `VOICE`(開始時刻)も合わせてください。

## ナレーション音声(VOICEVOX)

`voice.py` は VOICEVOX CORE 0.16 系を使います。GitHub リリースから次を取得してください。

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core → `pip install` | — |
| `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder | `VOICEVOX_ORT` |
| `15.vvm`(青山龍星・小夜/SAYO を含む) | VOICEVOX/voicevox_vvm 0.16.3 | `VOICEVOX_VVMS` |
| Open JTalk 辞書 | `pip install pyopenjtalk` 同梱 | `VOICEVOX_DICT`(任意) |

- 語り: 青山龍星(しっとり / 走る場面は熱血 / 最後は囁き)
- 「こっち。」: 小夜/SAYO

公開するときは利用規約に従い **「VOICEVOX:青山龍星」「VOICEVOX:小夜/SAYO」** のクレジットが必要です
(動画の最後のカードに記載済み。概要欄にも書くのが確実です)。

## 視聴上の注意

終盤に大きな音と顔のアップ(いわゆるジャンプスケア)、点滅する光があります。
投稿する際は、概要欄などに「大きな音・点滅あり」と添えることをおすすめします。
