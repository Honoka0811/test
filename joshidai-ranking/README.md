# 女子大限定 大学ランキング TOP10 — ショート動画

日本の女子大学を入試難易度と一般的な評価で並べた TOP10 を、10位から1位へカウントダウン形式で紹介する
縦型ショート動画(1080×1920 / 30fps / 約60秒)です。ナレーションは VOICEVOX:四国めたん。

- **アップロード用一式: `upload/`**(最終mp4・字幕SRT・サムネイルJPG・タイトル/説明文/タグの `metadata.md`)
- 中間ファイル(無音版 `joshidai_ranking.mp4`、ナレーションのみ `narration.wav`、BGM のみ `bgm.wav` など)は `output/` に生成されます(サイズが大きいため mp4 / wav はリポジトリには含めていません。`./build.sh` で再生成できます)
- 原稿: `narration_script.txt`

## ランキング(目安)

| 順位 | 大学 | 区分 | 所在地 | ひとこと |
|---|---|---|---|---|
| 1 | お茶の水女子大学 | 国立 | 東京 | 女子大の最難関 |
| 2 | 奈良女子大学 | 国立 | 奈良 | 西日本のトップ |
| 3 | 津田塾大学 | 私立 | 東京 | 私立最上位・英語教育に強い(女子大御三家) |
| 4 | 東京女子大学 | 私立 | 東京 | 女子大御三家のひとつ |
| 5 | 日本女子大学 | 私立 | 東京 | 学部が幅広い(女子大御三家) |
| 6 | 京都女子大学 | 私立 | 京都 | 関西私立女子大の上位 |
| 7 | 同志社女子大学 | 私立 | 京都 | 関西私立女子大の上位 |
| 8 | 神戸女学院大学 | 私立 | 兵庫 | 関西私立女子大の上位 |
| 9 | 昭和女子大学 | 私立 | 東京 | 就職実績で近年評価が高い |
| 10 | 聖心女子大学 | 私立 | 東京 | 伝統のある名門校 |

公式の統一ランキングは存在しないため、入試難易度(偏差値)と一般的な評価にもとづく**目安**です。
学部・入試方式で難易度は変わり、3〜5位や6〜8位の中の並びはほぼ横並びです。動画内にも「目安」と明記しています。

## 再生成の方法

```bash
cd joshidai-ranking
./setup_voicevox.sh   # 初回のみ: VOICEVOX CORE・音声モデル・辞書を ~/vv に取得
./build.sh            # 以下 5 ステップをまとめて実行
```

| ステップ | 内容 |
|---|---|
| `python3 narrate.py` | 原稿を 1 文ずつ VOICEVOX(四国めたん ノーマル, style 2, 話速 1.25)で合成し、その長さから `timeline.js`(シーン構成・字幕タイミング)と `output/narration.wav`、`output/subtitles_ja.srt` を生成 |
| `node capture.js` | `render.html` を Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg(libx264)で `output/joshidai_ranking.mp4` に |
| `node capture.js --thumb output/thumbnail.png` | サムネイル(字幕なしのタイトル画面) |
| `python3 mix.py` | ナレーション + BGM(発話中は自動で音量を下げる)+ 効果音(順位発表のベル、1位のファンファーレ)をミックスして動画に合成 |
| `./export_upload.sh` | -14 LUFS に正規化し、ステレオ AAC で `upload/` に書き出し |

- `render.html` … Canvas 2D。`render(t)` が時刻 t 秒のフレームを決定論的に描画(ブラウザで開くとプレビュー再生、`?t=12.3` で静止フレーム)
- `bgm.py` … 明るいポップ調 BGM(C メジャー・116BPM)と効果音を numpy だけで合成。外部音源を使わないため権利表記は不要
- 必要なもの: Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy` + `voicevox_core`

### 原稿・順位を変えるとき

`narrate.py` の `SCENES` を書き換えて `./build.sh` を再実行します。映像の尺と字幕はナレーションの長さに自動で追従します。
声のスタイルは `VOICEVOX_STYLE=0 python3 narrate.py`(0 = あまあま / 6 = ツンツン / 4 = セクシー)、話速は `VOICEVOX_SPEED` で変えられます。

## クレジット・ライセンス

- 音声: **VOICEVOX:四国めたん** — 公開時はこのクレジット表記が必要です(動画内とまとめ画面、`upload/metadata.md` の説明文に記載済み)。利用条件は VOICEVOX と四国めたん(東北ずん子・ずんだもんプロジェクト)の利用規約を確認してください
- フォント: M PLUS Rounded 1c / Noto Sans JP(SIL Open Font License 1.1、`fonts/OFL.txt`)
- BGM・効果音: 自作(`bgm.py`)
