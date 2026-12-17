# HBM ショート動画

HBM(High Bandwidth Memory)を解説する縦型ショート動画(1080×1920 / 30fps / 各約50秒)です。
ナレーションは **VOICEVOX:ずんだもん**、BGM は自作(numpy で合成、外部音源なし)。図は斜視図(斜投影)で描いています。

| 動画 | 内容 | ファイル |
|---|---|---|
| HBMのつくりかた | 製造プロセス全体(TSV → 薄化 → 積層 → 封止 → 実装) | `output/hbm_short.mp4` |
| HBMの積み上げ方 | 積層工程の詳細(つかむ → 位置合わせ → 接合 → くり返し、接合方式の違い) | `output/hbm_stacking.mp4` |

それぞれ字幕 `output/<名前>_subtitles_ja.srt` とサムネイル `output/<名前>_thumbnail.jpg` があります。音量は -14 LUFS に正規化済みです。

## 構成

**HBMのつくりかた** (`process`)

| シーン | 内容 |
|---|---|
| つかみ / HBMってなに？ | DRAMチップを縦に積んだ超高速メモリ |
| STEP 1 | 穴をあけて銅を埋める(TSV=シリコン貫通電極) |
| STEP 2 | ウェハを髪の毛より薄く削る(約775µm → 約40µm) |
| STEP 3 | 良品チップ(KGD)だけを選んで積む |
| STEP 4 | すき間を樹脂で埋めて固める |
| FINISH | インターポーザ上で GPU のとなりに実装 |
| なぜ難しい？ | 1段でも接合に失敗すると全部NGになりかねない(1段ごとの接合成功率99%でも12段で約89%) |

**HBMの積み上げ方** (`stacking`)

| シーン | 内容 |
|---|---|
| つかみ / 土台はウェハ | 切り分ける前のベースダイのウェハの上に積む |
| STEP 1 | ボンダーが良品チップを真空で吸いつけてつかむ |
| STEP 2 | カメラで位置合わせ(許されるずれは 1〜2µm 程度) |
| STEP 3 | マイクロバンプのはんだを熱で溶かして接合(図は TC-NCF 方式の例: NCF フィルム+熱と圧力) |
| くり返し | 8〜16段ぶん積む |
| くっつけ方は2種類 | TC-NCF(1枚ずつ熱+圧力) / MR-MUF(まとめて加熱 → 樹脂注入) |
| NEXT | ハイブリッドボンディング(銅どうしを直接接合、開発中) |
| なぜ難しい？ | 薄いチップは反るので、押さえて平らにしながら接合する |

数値は説明用の概数です(チップ厚・位置精度・段数は世代や製品で変わります)。採用メーカーの記載は一般に報じられている内容に基づきます。

## 作り直し方

```bash
cd hbm-short
export VOICEVOX_ORT=/path/to/libvoicevox_onnxruntime.so
export VOICEVOX_VVM=/path/to/0.vvm              # ずんだもんを含む音声モデル
export VOICEVOX_DICT=/path/to/open_jtalk_dic_utf_8-1.11
./build.sh process     # HBMのつくりかた
./build.sh stacking    # HBMの積み上げ方
```

- `narrate.py` … 原稿(`EPISODES`)を VOICEVOX(ずんだもん ノーマル, style 3)で合成し、BGM をナレーション中だけ下げてミックス。
  音声の実測長からシーンの尺と字幕の切り替えを決め、`timeline_<ep>.js` に書き出す。
- `bgm.py` … BGM(120BPM、IV–V–iii–vi の循環。マリンバ風アルペジオ+パッド+ベース+ドラム+ベル)を合成。動画ごとに移調と型を変えている。
- `render.html?ep=<ep>` … Canvas 2D。`render(t)` が時刻 t 秒のフレームを描く。ブラウザで開くとプレビュー再生。
  - `lib.js` … 共通部品(文字・タグ・字幕・見出し・まとめ画面、斜視図用の `slab()` / `onTop()`)
  - `scenes_process.js` / `scenes_stacking.js` … 各動画のシーン
- `capture.js` … Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg にパイプして mp4 化。
- 必要なもの: Node.js + `playwright`、`ffmpeg`、Python 3 + `numpy` + `voicevox_core`。フォント(M PLUS Rounded 1c)は `npm install` で入る。

VOICEVOX CORE(Python wheel)、VOICEVOX ONNX Runtime、音声モデル `0.vvm`、Open JTalk 辞書は
[VOICEVOX CORE のリリース](https://github.com/VOICEVOX/voicevox_core/releases) の案内に沿って取得します。

## クレジット・利用条件

- 音声: **VOICEVOX:ずんだもん**。公開時はこのクレジット表記が必要です(動画内にも表示しています)。
  利用条件は VOICEVOX の利用規約と、ずんだもんの音源利用規約に従ってください。
- 画面にキャラクターは登場しません(声のみ)。
- フォント: M PLUS Rounded 1c(SIL Open Font License)。
