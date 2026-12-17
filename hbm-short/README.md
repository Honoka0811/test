# HBMのつくりかた — ショート動画

HBM(High Bandwidth Memory)の製造プロセスを約50秒で解説する縦型ショート動画(1080×1920 / 30fps)です。
ナレーションは **VOICEVOX:ずんだもん**、BGM は自作(numpy で合成、外部音源なし)です。

- 完成動画: `output/hbm_short.mp4`(-14 LUFS に正規化済み)
- 字幕: `output/subtitles_ja.srt`
- サムネイル: `output/thumbnail.jpg`

## 構成

| シーン | 内容 |
|---|---|
| つかみ | AIに欠かせないメモリ、HBM。どうやって作る？ |
| HBMってなに？ | DRAMチップを縦に積んだ超高速メモリ |
| STEP 1 | 穴をあけて銅を埋める(TSV=シリコン貫通電極) |
| STEP 2 | ウェハを髪の毛より薄く削る(約775µm → 約40µm) |
| STEP 3 | 良品チップ(KGD)だけを選んで積む |
| STEP 4 | すき間を樹脂で埋めて固める |
| FINISH | インターポーザ上で GPU のとなりに実装 |
| なぜ難しい？ | 1枚でも不良だと全部NG(99%でも12枚で約89%) |
| まとめ | 4ステップの振り返りとクレジット |

数値は説明用の概数です(チップ厚は世代・層数で変わります)。

## 作り直し方

```bash
cd hbm-short
export VOICEVOX_ORT=/path/to/libvoicevox_onnxruntime.so
export VOICEVOX_VVM=/path/to/0.vvm              # ずんだもんを含む音声モデル
export VOICEVOX_DICT=/path/to/open_jtalk_dic_utf_8-1.11
./build.sh
```

- `narrate.py` … 原稿を VOICEVOX(ずんだもん ノーマル, style 3)で合成し、BGM をナレーション中だけ下げてミックス。
  音声の実測長からシーンの尺と字幕の切り替えを決め、`timeline.js` に書き出す。原稿はこのファイルの `SCENES`。
- `bgm.py` … BGM(120BPM、F–G–Em–Am の循環。マリンバ風アルペジオ+パッド+ベース+ドラム+ベル)を合成。
- `render.html` … Canvas 2D。`render(t)` が時刻 t 秒のフレームを描く。ブラウザで開くとプレビュー再生。
  チップや基板は斜視図(斜投影)で描き、STEP 1・2 は正面を切り口(断面)にしたブロック図にしている(`slab()` / `onTop()`)。
- `capture.js` … Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg にパイプして mp4 化。
- 必要なもの: Node.js + `playwright`、`ffmpeg`、Python 3 + `numpy` + `voicevox_core`。フォント(M PLUS Rounded 1c)は `npm install` で入る。

VOICEVOX CORE(Python wheel)、VOICEVOX ONNX Runtime、音声モデル `0.vvm`、Open JTalk 辞書は
[VOICEVOX CORE のリリース](https://github.com/VOICEVOX/voicevox_core/releases) の案内に沿って取得します。

## クレジット・利用条件

- 音声: **VOICEVOX:ずんだもん**。公開時はこのクレジット表記が必要です(動画内にも表示しています)。
  利用条件は VOICEVOX の利用規約と、ずんだもんの音源利用規約に従ってください。
- 画面にキャラクターは登場しません(声のみ)。
- フォント: M PLUS Rounded 1c(SIL Open Font License)。
