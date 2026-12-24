# 免許がないとできないこと10選 — ショート動画

日本で「免許がないとできないこと」を10個紹介する縦型ショート動画(1080×1920 / 30fps / 約56秒)です。
ナレーションは **VOICEVOX:四国めたん**、BGM と効果音は自作の合成音、写真は Pexels(1項目3枚・計30枚)を使っています。

- 完成動画: `output/menkyo_10sen.mp4`
- 字幕: `output/subtitles_ja.srt`
- ナレーションのみ: `output/narration.m4a` / BGMのみ: `output/bgm.m4a`(wav は再生成時に `output/` に出力されます)
- 素材クレジット: `CREDITS.md`

## 構成

| # | できないこと | 必要な免許 |
|---|---|---|
| 1 | 車・バイクの運転 | 運転免許(原付も) |
| 2 | 診察・手術などの医療行為 | 医師免許 |
| 3 | モーターボート・水上バイクの操縦 | 小型船舶操縦免許(ごく小型のボートは不要) |
| 4 | お酒の製造・販売 | 酒類製造免許・販売業免許 |
| 5 | 狩猟 | 狩猟免許(銃は所持許可も) |
| 6 | アマチュア無線 | 無線従事者免許+無線局免許 |
| 7 | 学校の先生 | 教員免許 |
| 8 | 仕事で髪を切る | 理容師免許・美容師免許 |
| 9 | 不動産の売買・仲介業 | 宅地建物取引業免許 |
| 10 | ふぐの調理 | ふぐ調理師など(都道府県ごとに異なる) |

順位に根拠はないため「トップ10」ではなく「10選」としています。

## 作り直す方法

```bash
cd menkyo-10sen
python3 fetch_photos.py          # 写真を photos/ に取得(リポジトリには含めていません)
(cd web && npm install)          # フォント
python3 narrate.py               # 四国めたんで音声合成 → output/narration.wav, timeline.json, 字幕
python3 build_data.py            # web/data.js と背景用ぼかし画像を生成
node capture.js                  # 全フレームを撮影 → output/video_silent.mp4
python3 mix.py                   # BGM・効果音とミックス → output/menkyo_10sen.mp4
```

- `script_data.py` … 原稿(読み上げ文・画面のタイトル・免許名・補足)。ここを書き換えて上の手順を再実行すれば内容を差し替えられます
- `photo_list.py` … 使う写真(Pexels の写真ID)とトリミングの中心位置
- `narrate.py` … VOICEVOX CORE で合成し、音声の長さからシーンの時間割を決めます(60秒未満に収まるよう話速を自動調整)
- `web/render.html` … 時刻 t のフレームを描画するページ。ブラウザで直接開くとプレビュー再生されます
- `capture.js` … Playwright(Chromium)で1フレームずつ撮影し ffmpeg で mp4 化。`node capture.js 3.0 15.2` のように秒を渡すと静止画だけ書き出します
- `bgm.py` … BGM(Cメジャー・124BPM)を numpy/scipy で合成
- `mix.py` … ナレーション中は BGM を自動で下げてミックスし、-14 LUFS に正規化

必要なもの: Python 3(numpy, scipy, pillow, pyopenjtalk, voicevox_core)、Node.js + playwright、ffmpeg。

### VOICEVOX のセットアップ

VOICEVOX CORE の GitHub リリースから取得し、必要なら環境変数でパスを渡します。

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| `voicevox_core-0.16.4-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT`(展開後の `lib/libvoicevox_onnxruntime.so`) |
| `0.vvm`(四国めたんを含む音声モデル) | VOICEVOX/voicevox_vvm releases | `VOICEVOX_VVMS`(置いたディレクトリ) |
| Open JTalk 辞書 | `pyopenjtalk` が初回に自動取得 | `VOICEVOX_DICT`(任意) |

声のスタイルは `VOICEVOX_STYLE` で変えられます(2=ノーマル, 0=あまあま, 6=ツンツン, 4=セクシー)。

## 公開するときの注意

- 説明欄にも「VOICEVOX:四国めたん」と記載してください(動画内には表示済み)。
- 写真は Pexels License のものでクレジット表記は任意です。一覧は `CREDITS.md` にあります。
- 写真はイメージです。アマチュア無線の項目はハンディ無線機の写真、ふぐの項目は薄造りの写真で代用しています。
