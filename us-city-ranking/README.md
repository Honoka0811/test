# アメリカ都市 人口ランキング TOP10 — ショート動画

アメリカの都市を人口の多い順に 10 位から 1 位までカウントダウンする縦型ショート動画(1080×1920 / 30fps / 約 72 秒)です。
各都市につき 3〜4 枚(計 31 枚)の写真を拍に合わせてゆっくり切り替え(酔わないようパンや急な動きは無し)、ナレーションは **ずんだもん(VOICEVOX)**、BGM は自作のポップ調です。

- 完成動画: `output/us_city_population_top10.mp4`
- 字幕(SRT): `output/subtitles_ja.srt`
- サムネイル: `output/thumbnail_vertical.jpg`(1080×1920、ショート用)/ `output/thumbnail_16x9.jpg`(1280×720)。`tools/thumbnail.html` を編集して `node tools/thumbnail.js` で作り直せます
- 投稿用のタイトル・説明文・タグ: `output/metadata.md`
- 写真・音声などのクレジット: `CREDITS.md`

## ランキング(市域人口、米国国勢調査局 2024年7月1日時点推計の概数)

| 順位 | 都市 | 州 | 人口 | 動画での一言 |
|---|---|---|---|---|
| 1 | ニューヨーク | ニューヨーク州 | 約848万人 | 2位の2倍以上 |
| 2 | ロサンゼルス | カリフォルニア州 | 約388万人 | ハリウッドがある映画の都 |
| 3 | シカゴ | イリノイ州 | 約272万人 | ミシガン湖のほとりの摩天楼の街 |
| 4 | ヒューストン | テキサス州 | 約239万人 | NASA の宇宙センターがある |
| 5 | フェニックス | アリゾナ州 | 約167万人 | 砂漠に広がる太陽の街 |
| 6 | フィラデルフィア | ペンシルベニア州 | 約157万人 | 独立宣言が生まれた街 |
| 7 | サンアントニオ | テキサス州 | 約153万人 | アラモ砦が有名 |
| 8 | サンディエゴ | カリフォルニア州 | 約140万人 | 一年中あたたかい海辺の街 |
| 9 | ダラス | テキサス州 | 約133万人 | 都市圏なら全米4位 |
| 10 | ジャクソンビル | フロリダ州 | 約101万人 | 面積はアメリカ本土で一番広い |

## 作り直す / 編集する

```bash
cd us-city-ranking
./build.sh        # ナレーション合成 → フレーム撮影 → BGM ミックス → output/ に書き出し(4 コアで約 3〜4 分)
```

| ファイル | 役割 |
|---|---|
| `data.json` | 原稿。`say` が読み上げ用、`show` が字幕用。ここを書き換えて `./build.sh` で作り直せます |
| `photo_layout.json` | 写真ごとの切り出し位置(`fx`/`fy`)、`fit`(縮小して全体を見せる)と表示順 `_order` |
| `narrate.py` | VOICEVOX(ずんだもん ノーマル, style 3)で 1 文ずつ合成し、声の長さからシーン長を決めて `build/timeline.*` を作る。シーン長と写真の切り替えは BGM の拍(120 BPM)に合わせる |
| `render.html` | Canvas 2D で時刻 t のフレームを描く(写真はほぼ静止でごくわずかにズームするだけ、切り替えは 0.45 秒のクロスフェード。順位・都市名・人口の表示、字幕、まとめ画面)。ブラウザで開くとプレビュー再生 |
| `capture.js` | Playwright(Chromium)で 1 フレームずつ撮影し ffmpeg(libx264)で mp4 化。4 並列 |
| `bgm.py` | BGM を numpy だけで合成(C メジャー、C–G–Am–F。ドラム・ベース・アルペジオ・ベル・パッド。シーンの頭にアクセント、1 位の前にロール) |
| `mix.py` | ナレーション中は BGM を自動で下げて(ダッキング)ミックス |
| `tools/` | 写真の検索(`search_photos.py`)・高解像度版の取得(`fetch_photos.py`)・確認用シート作成 |

話速は `NARRATION_SPEED=1.2 ./build.sh` のように変えられます(既定 1.3)。

### 必要なもの

Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy` + `pyopenjtalk`(辞書用)+ `voicevox_core`。
VOICEVOX は GitHub リリースから次を取得して環境変数でパスを渡します。

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT`(展開後の `lib/libvoicevox_onnxruntime.so`) |
| 音声モデル `0.vvm`(ずんだもん) | VOICEVOX/voicevox_vvm releases | `VOICEVOX_VVMS`(置いたディレクトリ) |

## 公開するときの注意

- VOICEVOX の利用規約により **「VOICEVOX:ずんだもん」** のクレジット表記が必要です(動画の最後の画面と `output/metadata.md` の説明文に入れてあります)。
- 写真はすべて米国議会図書館 Carol M. Highsmith Archive のパブリックドメイン写真です。表記は任意ですが、動画内と説明文にクレジットを入れてあります。
- 人口は「市域」の数字です。都市圏人口では順位が変わります(動画冒頭と最後に出典を表示)。
