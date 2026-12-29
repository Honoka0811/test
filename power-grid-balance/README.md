# 電力の需給バランス調整のしくみ — ショート動画

「電気は、作る量と使う量をいつも同じにしないといけない」という仕組みを、地図と図解で説明する
縦型ショート動画(1080×1920 / 30fps / 約96秒)です。ナレーションは VOICEVOX:ずんだもん、BGM は自作です。

- 完成動画: `output/power_grid_balance.mp4`
- 字幕ファイル: `output/subtitles_ja.srt`
- アップロード用: `upload/`(サムネイル `thumbnail.jpg`(縦)・`thumbnail_16x9.jpg`(横)、タイトル案・説明文・タグをまとめた `metadata.md`)
- ナレーション音声のみ: `output/narration.wav`

## 構成

| シーン | 内容 | 主な絵 |
|---|---|---|
| タイトル | 作る量 = 使う量 | 日本地図(夜景風) |
| 1 発電のしくみ | 蒸気や水でタービンを回し、発電機で電気を作る | 火力・原子力・水力 → タービン → 発電機 |
| 2 回る速さ = 周波数 | 東日本 50Hz / 西日本 60Hz、発電機は同じリズムで回る | 50Hz/60Hz の色分け地図 |
| 3 ずれると周波数が変わる | 作りすぎ → 上がる、足りない → 下がる | 周波数メーターとシーソー |
| 4 ずれすぎると大停電 | 2018年9月6日 北海道ブラックアウト | 北海道の拡大地図 |
| 5 まず「予測」で先回り | 気温・曜日から需要を予測して発電計画を立てる | 1日の需要カーブと発電計画(イメージ図) |
| 6 ずれは周波数で見つける | 発電機の自動調整(ガバナ)と中央給電指令所の指令 | 東京エリアの拡大地図 |
| 7 それでも余ったら | 揚水発電・蓄電池にためる、連系線で送る、出力制御 | 電力エリアと連系線の地図 |
| まとめ | 3つのポイント + クレジット | |

## 内容について

- 仕組みを単純化して説明しています。発電所の位置、止まる順番、需要カーブと発電計画のグラフはイメージです(画面内にもその旨を表示)。
- 電力エリアの境界は県単位の概略です(静岡県だけ富士川の位置で東西に分割)。50Hz/60Hz の境目も概略です。
- 「1秒に50回転 = 50Hz」は2極の発電機の場合です。
- 北海道ブラックアウトの日付・停電戸数(約295万戸)は、電力広域的運営推進機関(OCCTO)の検証委員会報告などで公表されている数字です。

## 再生成の方法

```bash
cd power-grid-balance
python3 narrate.py     # ナレーション合成 → output/narration.wav, output/subtitles_ja.srt, timings.js
node capture.js        # 映像を書き出し → output/power_grid_balance_silent.mp4
python3 mix.py         # BGM を合成してミックス → output/power_grid_balance.mp4
```

- `narrate.py` … 原稿(`SCENES`)を1文ずつ VOICEVOX で合成し、音声の長さからシーンと字幕のタイミングを決めて `timings.js` に書き出す。
  映像側はこのタイミングに従うので、原稿を書き換えても映像と音声がずれない。`python3 narrate.py --check` で読み(カナ)だけ確認できる
- `render.html` … Canvas 2D で `render(t)` が時刻 t 秒のフレームを描画(ブラウザで開くとプレビュー再生、`?t=30` で静止)
- `capture.js` … Playwright(Chromium)で1フレームずつ撮影し、ffmpeg(libx264)で mp4 化。`node capture.js --frames 10,30,60 dir` で確認用の静止画だけ書き出せる
- `bgm.py` … BGM(Cメジャー、104BPM。マリンバ風アルペジオ + パッド + ベース + 軽いパーカッション + メロディ)を numpy だけで合成
- `mix.py` … ナレーション中は BGM を自動で下げて(ダッキング)ミックスし、-14 LUFS に正規化してステレオ AAC で動画に合成
- `thumbnail.html` / `make_thumbnail.js` … サムネイル(縦 1080×1920、横 1280×720)を描いて `upload/` に書き出す(`node make_thumbnail.js`)
- `build_map.py` … Natural Earth の都道府県ポリゴンから電力エリア別の地図データ `map_data.js` を生成(生成済みを同梱)

必要なもの: Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy`、起動済みの VOICEVOX エンジン。

### VOICEVOX エンジンの用意

`narrate.py` は VOICEVOX エンジンの HTTP API(既定 `http://127.0.0.1:50021`)を使います。

- デスクトップ版 VOICEVOX を起動しておく、または
- Docker: `docker run --rm -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest`

話者は `VOICEVOX_STYLE`(既定 3 = ずんだもん ノーマル)、話速は `VOICEVOX_SPEED`(既定 1.22)で変えられます。

## クレジット・ライセンス

- 音声: **VOICEVOX:ずんだもん**(公開時はこのクレジット表記が必要です。動画の最後にも表示しています。利用規約は VOICEVOX と東北ずん子・ずんだもんプロジェクトのものに従ってください)
- 地図: Natural Earth(パブリックドメイン)
- フォント: M PLUS Rounded 1c(SIL Open Font License 1.1、`fonts/OFL.txt`)
- BGM: このリポジトリの `bgm.py` で合成したオリジナル
