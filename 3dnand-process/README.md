# 3D NAND の作り方 — ショート動画

3D NAND フラッシュメモリの製造プロセスを 7 ステップで解説する縦型ショート動画です
(1080×1920 / 30fps / 約100秒)。ナレーションは **VOICEVOX:四国めたん**(ノーマル)。

- 完成動画: `output/3dnand_process_short.mp4`(ナレーション + BGM、-14 LUFS)
- 字幕: `output/subtitles_ja.srt`(動画にも焼き込み済み)
- サムネイル: `output/thumbnail.jpg`(`node snap.js output thumb` で作り直せる)
- 投稿用のタイトル案・説明文案・タグ: `metadata.md`

## 構成

| シーン | 内容 |
|---|---|
| タイトル | スマホや SSD の中のメモリ = 数百層を積んだ「ナノサイズの高層ビル」 |
| なぜ 3D か | 平面(2D)の微細化が限界 → 縦に積む |
| STEP 1 交互に積層する | CVD で酸化膜(SiO₂)と窒化膜(SiN)を交互に成膜。最新世代は 300 層以上 |
| STEP 2 階段をつくる | レジストを縮めながら 1 段ずつエッチング(トリム&エッチ)。各層に電極をつなぐため |
| STEP 3 メモリホールを掘る | 高アスペクト比エッチング。直径 約100nm、アスペクト比 50:1 以上、ウェハ 1 枚に約 1 兆個 |
| STEP 4 メモリ膜とチャネル | ALD で穴の内壁にブロック酸化膜 / 電荷蓄積膜 / トンネル酸化膜、その内側にシリコンのチャネル |
| STEP 5 窒化膜を取り除く | スリットを掘り、熱リン酸で窒化膜だけを溶かして空洞にする |
| STEP 6 ワード線をつくる | 空洞をタングステンで埋める(ゲート置換)。ワード線 × 柱の交点がメモリセル |
| STEP 7 配線して貼り合わせる | 階段にコンタクトを立てて配線。最新世代では制御回路(CMOS)を別ウェハで作り(セル側の高温工程から回路を守るため)、最後にウェハボンディング |
| まとめ | 積んで、掘って、埋めて、置き換える |

STEP 1〜7 の図は、斜め上から見た立体図(斜投影)です。手前の面が断面で、その奥に上面と側面が見えます。
上面にはメモリホールの並び(千鳥配置)とスリットの溝、右側には階段の段、STEP 7 では奥へ走るビット線が描かれます。

代表的な「チャージトラップ型・ゲート置換方式」を簡略化した模式図です。図の層数(8 ペア)や寸法比は実物と異なり、
数値は概数です。周辺回路をセルアレイの下に作る方式(CuA / COP)など、メーカーや世代による違いは省いています。

## 再生成の方法

```bash
cd 3dnand-process
./build.sh
```

| ファイル | 役割 |
|---|---|
| `narrate.py` | 原稿(`SCENES`)を VOICEVOX で合成し、音声の長さから各シーン・字幕のタイミングを決めて `timeline.js` に書き出す。`--check` で読みとアクセントだけ確認できる |
| `render.html` | Canvas 2D で `render(t)` が時刻 t のフレームを決定論的に描く。構造図は `drawStructure()`(断面 + 奥行き `G.dx, G.dy` の斜投影)。`timeline.js` に同期。ブラウザで開くとプレビュー再生 |
| `capture.js` | Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg(libx264)にパイプ |
| `bgm.py` | BGM を numpy だけで合成(外部音源なし、権利表記不要) |
| `mix.py` | ナレーション中は BGM を自動で下げてミックスし、-14 LUFS に正規化して動画に合成 |
| `snap.js` | 確認用。`node snap.js 出力先 秒 [秒…]` で任意の時刻のフレームを PNG に書き出す |

原稿を変えるときは `narrate.py` の `SCENES` を編集して `./build.sh` を実行します。字幕は「表示用」と「読み用」を
分けて書いてあり、読みが `@` で始まる文は VOICEVOX のカナ記法でアクセントを手で指定しています。
アニメーションは字幕の番号(`cue('s3', 2)` など)に同期しているので、文の数を増減した場合は `render.html` 側の番号も合わせてください。

### 必要なもの

Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy` + `pyopenjtalk`(辞書用)、フォント Noto Sans CJK JP(`fonts-noto-cjk`)、
および VOICEVOX CORE:

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| Python ラッパー `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| ONNX Runtime `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT`(展開後の `lib/libvoicevox_onnxruntime.so`) |
| 音声モデル `0.vvm`(四国めたん) | VOICEVOX/voicevox_vvm releases | `VOICEVOX_VVMS`(置いたディレクトリ) |

スタイルを変える場合は `VOICEVOX_STYLE=0 python3 narrate.py`(0 = あまあま、6 = ツンツン、4 = セクシー)。

## クレジット

VOICEVOX の音声を公開する場合は利用規約に従い **「VOICEVOX:四国めたん」** のクレジット表記が必要です
(動画の右上に常時表示しています。投稿時は説明欄にも記載してください)。

## 共通部品

描画の小道具・構造図(`drawStructure`)・字幕などは `lib.js` にあり、[動作編](../3dnand-operation/) と共有しています。
`capture.js` / `snap.js` は環境変数 `RENDER_HTML`、`mix.py` は `VIDEO_OUT` で別の動画にも使えます。
