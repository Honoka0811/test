# 心霊スポット探索(フィクション)— 深夜の廃病院 ショート動画

午前2時、山奥の閉鎖された療養所を手持ちカメラで探索する「実録風」のフィクション・ホラー動画です。
縦型ショート(1080×1920 / 30fps / 77秒)で、映像・効果音・BGMはすべてコードで生成しています(外部素材なし)。

- **アップロード用一式: `upload/`**(最終mp4・字幕SRT・サムネイルJPG・タイトル/説明文/タグ/チェックリストの `metadata.md`)
- 完成動画(音声付き): `output/haunted_hospital.mp4`
- 映像のみ(無音): `output/haunted_hospital_silent.mp4`
- サムネイル: `output/thumbnail.png`

> 動画内(冒頭のタイトルと最後のカード)に「フィクションです」「廃墟への無断立ち入りは犯罪です」と表示しています。

## 構成(77秒)

| 時間 | 場面 | 内容 |
|---|---|---|
| 0:00–0:08 | 入口 | 録画開始。タイトル「深夜の廃病院に潜入してみた」、場所「某県 旧T療養所(1994年閉鎖)」 |
| 0:08–0:16 | 廊下 | 噂の説明。処置室の扉 |
| 0:16–0:26 | 廊下 | 散らばったカルテ、置き去りの車椅子、壁の落書き「出テイケ」 |
| 0:26–0:34 | 廊下 | 奥からノックが3回。ズームで奥を映す(**0:31付近、奥の窓の前に一瞬だけ人影**) |
| 0:34–0:45 | 203号室 | 「面会謝絶」の札。病室の中にベッド |
| 0:45–0:50 | 203号室 | 背後で扉が閉まる音 → 懐中電灯が明滅して消える |
| 0:50–0:57 | 廊下(暗視) | 暗視カメラに切り替え。廊下の奥に白い服の女が立っている → グリッチで消える |
| 0:57–1:03 | 廊下(暗視) | 静寂 → 目の前に出現(ジャンプスケア)→ 逃走 → 転倒 |
| 1:03–1:05 | 床 | 倒れたカメラの先に女が立っている → 迫ってくる |
| 1:05–1:08 | 砂嵐 | NO SIGNAL |
| 1:08–1:17 | 黒画面 | 「この映像を撮影した男性とは現在も連絡が取れていない。」→ フィクションの注意書き・クレジット |

## 仕組み

```bash
cd haunted-hospital
python3 narrate.py       # ナレーション(ささやき声)を合成 → output/narration.wav, cues.json, subtitles_ja.srt
node capture.js          # 映像を描画して無音mp4に → output/haunted_hospital_silent.mp4, thumbnail.png, events.json
python3 sound.py         # 環境音・効果音を合成してミックス → output/mix.wav, output/haunted_hospital.mp4
./export_upload.sh       # upload/ に -14 LUFS 正規化した最終版・SRT・JPG を書き出す
node capture.js --preview 21 52   # 指定した秒のフレームだけ PNG で確認
```

- `render.html` … `render(t)` が時刻 t 秒のフレームを決定論的に描画。360×640 のレイキャスター(簡易3D)で廊下・病室・床・天井を描き、懐中電灯の光(手に持っているので向きが遅れて動く)、暗視モード、センサーノイズ、手ブレ・歩行の揺れ、グリッチ、砂嵐を加えて 3 倍に拡大し、REC 表示・日時・字幕を重ねる。壁・扉・床・天井・車椅子・ベッド・人影のテクスチャもすべて Canvas で生成。ブラウザで開くとプレビュー再生
- `capture.js` … Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg(libx264)にパイプ。字幕タイミング `cues.json` を読み込み、足音などのタイミングを `events.json` に書き出す
- `narrate.py` … ニューラル音声合成 Kokoro-82M(日本語男性ボイス `jm_kumo`)で読み上げ、息の成分(スペクトル包絡 × 雑音)を少し重ねて深夜の探索らしい小声に加工。台詞ごとに話速を自動調整し、字幕(SRT と画面焼き込み用 JSON)も出力。Kokoro が使えない環境では Open JTalk にフォールバック
- `sound.py` … numpy/scipy だけで、部屋鳴り・隙間風・不穏なドローン・水滴・足音(カメラの移動距離から算出)・ノック・扉の音・懐中電灯の明滅音(映像と同じ乱数で同期)・心音・グリッチ・ジャンプスケア・転倒・砂嵐を合成し、廊下の残響を付けてナレーションとミックス(ナレーション中は環境音を下げる)
- 必要なもの: Node.js + `playwright`(Chromium)、`ffmpeg`、日本語フォント(IPAゴシック)、Python 3 + `numpy` `scipy` + Kokoro 一式(下記)または `pyopenjtalk-plus`

### ナレーションの声について

声は Kokoro-82M(Hugging Face `hexgrad/Kokoro-82M`、Apache-2.0)の日本語男性ボイス `jm_kumo` です。初回実行時にモデル(約330MB)とボイスを Hugging Face から自動でダウンロードします。

```bash
NARRATOR_VOICE=jf_alpha python3 narrate.py   # 女性ボイスに変える(jf_alpha / jf_gongitsune / jf_nezumi / jf_tebukuro)
NARRATOR_BREATH=0.6 python3 narrate.py       # ささやき感を強める(0=普通の声、1=完全なささやき声。既定 0.3)
NARRATOR_ENGINE=openjtalk python3 narrate.py # 以前の Open JTalk のささやき声に戻す
```

声を変えたら、字幕のタイミングも変わるので `node capture.js` → `python3 sound.py` → `./export_upload.sh` の順に再実行してください。

Kokoro のセットアップ(`kokoro` パッケージは numpy 1.26 を指定していて Python 3.13 では入らないため、依存を個別に入れます):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install --no-deps kokoro misaki
pip install loguru transformers huggingface_hub fugashi jaconv mojimoji unidic-lite regex
```

原稿は `narrate.py` の `SCRIPT`、カメラの動きは `render.html` の `KEYS`、出来事のタイミングは `render.html` の `T` で変えられます(音は `events.json` 経由で自動的に追従します)。
