# 絶対に勝てない誘惑ランキング TOP5 — ショート動画

「あるある」系のランキング形式ショート動画(縦型 1080×1920 / 30fps / 約46秒)です。
5位から順にドラムロール → 発表 → ひとことツッコミ → 「敗北率」ゲージ、という流れで1位まで進みます。
ナレーションは VOICEVOX:ずんだもん、BGM と効果音は自作(プログラムで合成)です。

- **完成動画・アップロード用一式: `upload/`**(mp4・サムネイル・字幕SRT・タイトル/説明文/タグの `metadata.md`)

## 構成(BGM 140BPM の小節にぴったり合わせています)

| 時間 | シーン | 内容 |
|---|---|---|
| 0:00–0:03 | タイトル | 絶対に勝てない誘惑ランキング TOP5 |
| 0:03–0:10 | 第5位 | 「本日限り」のセール — 買わなければ0円なのに…(敗北率 88%) |
| 0:10–0:17 | 第4位 | 深夜のラーメン — 夜中だと2倍うまい(体感)(93%) |
| 0:17–0:24 | 第3位 | 寝る前のスマホ — 「あと1本だけ」が1時間(96%) |
| 0:24–0:31 | 第2位 | 冬のこたつ — 入ったら最後、出られない(99%) |
| 0:31–0:41 | 第1位 | 朝の二度寝 — 「あと5分」で勝てた人類はいない(測定不能) |
| 0:41–0:46 | エンディング | 振り返り + 「コメントで教えてね!」 |

順位と「敗北率」の数字は調査データではなく、ネタとしての独断と偏見です(動画内にも明記)。

## 作り直し方

```bash
cd temptation-ranking
./build.sh                  # 映像の撮影 → 音声の合成 → 合成して upload/ に書き出し(4分ほど)
SKIP_CAPTURE=1 ./build.sh   # 音声だけ直したとき(映像の撮り直しを省く)
```

- `timeline.js` … シーンの長さ・順位の中身・ナレーション原稿。**内容を変えたいときはここだけ直せば**映像と音声の両方に反映されます
- `render.html` … Canvas 2D で `render(t)` が時刻 t 秒のフレームを描画(ブラウザで開くとプレビュー再生、`?t=12.5` で静止)
- `capture.js` … Playwright(Chromium)で1フレームずつ撮影して ffmpeg で mp4 化。`node capture.js --shots 5.2,12 出力先` で静止画だけ確認できます
- `audio.py` … ナレーション + BGM + 効果音を合成して `output/mix.wav` と字幕 SRT を出力。BGM は発話中に自動で音量を下げます
- `emoji.js` … イラストに使っている絵文字の SVG(Noto Emoji から必要な13個だけ抜き出したもの)
- 必要なもの: Node.js, `playwright`(Chromium), `ffmpeg`, Python 3 + `numpy` + `pyopenjtalk` + `voicevox_core`

### VOICEVOX のセットアップ

`pacific-war-analysis/README.md` と同じ手順です。音声モデルは **`0.vvm`(ずんだもん)** を使います。
`voicevox_core` の wheel・ONNX Runtime・`0.vvm` を取得し、`VOICEVOX_ORT` と `VOICEVOX_VVMS` でパスを渡してください
(既定値は `/home/user/vv/...`)。声を変える場合は `VOICEVOX_STYLE=1 ./build.sh`(1 = ずんだもん あまあま)のようにします。

## クレジット・ライセンス

- ナレーション: **VOICEVOX:ずんだもん**(公開時はこのクレジット表記が必要です。動画の最後と `metadata.md` の説明文に記載済み)
- BGM・効果音: 自作(numpy で合成。外部音源なし)
- フォント: Dela Gothic One / M PLUS Rounded 1c(SIL Open Font License)
- 絵文字イラスト: Noto Emoji(Google, Apache License 2.0)
