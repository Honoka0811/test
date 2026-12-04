# 戦前日本の航空機メーカー — 写真で見る紹介動画

中島・三菱・川崎・川西・愛知・立川の主要 6 社を中心に、戦前(〜1945年)の日本の航空機メーカーを
当時の写真つきで紹介する縦型動画(1080×1920 / 30fps / 約2分40秒)です。
男性音声(VOICEVOX:青山龍星)のナレーション、字幕、自作 BGM 付き。

- **アップロード用一式: `upload/`**(最終 mp4・字幕 SRT・サムネイル・タイトル/説明文/クレジットの `metadata.md`)
- 構成と原稿: `content.json`(ここを書き換えて `./build.sh` で作り直せます)
- 写真と出典: `photos/`(`credits.json` に 1 枚ごとの出典 URL・撮影者・ライセンス)

## 構成

| シーン | 内容 | 写真 |
|---|---|---|
| タイトル | 戦前日本の航空機メーカー | 空母の飛行甲板に並ぶ零戦 |
| はじまり | 6 社の設立・参入年(1917〜1928年)と納入先(陸軍/海軍) | (年表) |
| 01 中島飛行機 | 1917年創業。隼、疾風、エンジン「栄」。機体生産数は国内トップ | 中島知久平、隼、疾風、太田製作所の組立ライン |
| 02 三菱重工業 | 1920年参入、名古屋。零戦、一式陸攻、エンジン「金星」 | 零戦(瑞鶴・赤城)、一式陸攻 |
| 03 川崎航空機 | 1918年発足。陸軍機が中心。飛燕、屠龍 | 飛燕の組立ライン、飛燕、屠龍 |
| 04 川西航空機 | 1928年設立。飛行艇の名門。二式大艇、紫電改 | 九七式飛行艇、二式大艇、紫電改 |
| 05 愛知航空機 | 1920年参入。海軍機が中心。九九式艦爆、零式水偵 | 九九式艦爆(2 枚)、零式水偵 |
| 06 立川飛行機 | 1924年設立。陸軍の練習機。隼の生産も担当 | 九五式一型練習機、一式双発高練、隼 |
| そのほか | 九州飛行機、昭和飛行機、日立航空機、日本飛行機、海軍航空技術廠 | 震電、零式輸送機、彗星 |
| 戦後 | 航空機製造の禁止と各社の転換(SUBARU、新明和工業 など) | 終戦直後の飛行場(1945年9月) |
| クレジット | 写真・ナレーション・BGM | |

各シーンの長さはナレーション音声の長さから自動で決まります(`narrate.py` が `output/timeline.js` を生成)。

## 写真について

すべて Wikimedia Commons から取得した、パブリックドメインまたは「権利制限なし(No known restrictions)」の写真です
(戦前・戦中に撮影された日本の写真、米軍撮影の写真、San Diego Air & Space Museum Archives の公開写真)。
帰属表示が必須のものは含みませんが、動画の最後と `upload/metadata.md` に出典を記載しています。
1 枚ごとの出典は `photos/credits.json` を参照してください。

写真を差し替えるには `photos/manifest.json` の「ID → Commons のファイル名」を書き換えて
`python3 tools/fetch_photos.py` を実行します。候補探しには `tools/commons_html.py`(検索結果を番号つき一覧画像にする)が使えます。

## 作り直し方

```bash
cd aircraft-makers
python3 tools/fetch_photos.py   # 写真の取得(photos/ に取得済みなら不要)
./build.sh                      # ナレーション合成 → 撮影 → 音声ミックス → upload/ に書き出し
./build.sh mux                  # 音声の付け直しだけ(撮影はやり直さない)
node capture.js --stills 5,30 output/stills   # 指定秒の静止画で見た目を確認
```

- `content.json` … シーン構成・字幕(`sub`)・読み上げ原稿(`read`、読み間違いを避けるため一部かな書き)・写真の割り当て
- `narrate.py` … VOICEVOX でセグメントごとに合成し(読み間違える固有名詞は `USER_DICT` に登録)、タイムライン・字幕 SRT・BGM 入りミックスを出力。BGM は `../pacific-war-analysis/bgm.py` を共用(自作・権利フリー)
- `render.html` … Canvas 2D で `render(t)` が時刻 t 秒のフレームを決定論的に描画(写真はゆっくりズーム、クロスフェード)。ブラウザで開くとプレビュー再生
- `thumbnail.html` / `make_thumbnail.js` … サムネイル(縦 1080×1920 と横 1280×720)。文言は `thumbnail.html` を直接編集し、`node make_thumbnail.js` で書き出し
- `capture.js` … Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg(libx264)でエンコード(4 並列)
- 必要なもの: Node.js + `playwright`、`ffmpeg`、Python 3 + `numpy` + `Pillow`、フォント Noto Sans/Serif CJK JP(`apt-get install fonts-noto-cjk`)、VOICEVOX CORE

### VOICEVOX のセットアップ

`/home/user/vv`(環境変数 `VOICEVOX_HOME` で変更可)に次を置きます。

| 必要なもの | 取得元 | 置き場所 |
|---|---|---|
| `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `ort/` に展開 |
| 音声モデル `15.vvm`(青山龍星) | VOICEVOX/voicevox_vvm releases | `vvms/` |
| `open_jtalk_dic_utf_8-1.11.tar.gz` | r9y9/open_jtalk releases | `dict/` に展開 |

VOICEVOX の音声を公開する場合は「VOICEVOX:青山龍星」のクレジット表記が必要です(動画の最後と説明文に記載済み)。

## 内容についての注意

- 年・拠点・代表機は各社の沿革にもとづく概要です。「設立」「参入」「発足」は会社ごとに起点が異なるため、画面上でも言葉を使い分けています
  (例: 三菱は 1920年の三菱内燃機製造設立、川崎は 1918年の川崎造船所飛行機科設置、愛知は愛知時計電機の航空機生産開始)。
- 「主要 6 社」はこの動画での整理です。規模では中島・三菱が突出し、川崎がそれに続きます。
