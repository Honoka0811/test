# アメリカ大学ランキング TOP10 ショート動画

U.S. News Best Colleges 2027 のトップ10を紹介する縦型ショート動画(1080×1920)2本と、その生成スクリプトです。

| 動画 | 内容 | 長さ |
|---|---|---|
| `upload/us-college-ranking-2027-national.mp4` | 総合大学編(National Universities) | 約2分49秒 |
| `upload/us-college-ranking-2027-liberal-arts.mp4` | リベラルアーツ・カレッジ編 | 約2分27秒 |

`upload/` には動画のほか、字幕(SRT)、サムネイル、タイトル案・説明文・タグをまとめた `metadata.md` があります。

- ナレーション: VOICEVOX:四国めたん(ノーマル)
- BGM・効果音: `bgm.py` で作ったオリジナル曲
- 写真: Wikimedia Commons(作者とライセンスは動画内と `CREDITS.md` に記載)

## 公開するときの注意

- 概要欄に「VOICEVOX:四国めたん」のクレジットを入れてください(VOICEVOX とキャラクターの利用規約による)。
- 写真には CC BY / CC BY-SA のものが含まれます。`CREDITS.md` の内容を概要欄などに載せてください。
- 順位は 2026年9月発表の U.S. News Best Colleges 2027 に基づきます。

## 作り直す手順

```bash
# 1. VOICEVOX エンジンを起動(Docker)
docker run -d --network host voicevox/voicevox_engine:cpu-latest
# 2. 依存: ffmpeg, fluidsynth + fluid-soundfont-gm, fonts-noto-cjk(-extra)
pip install pillow numpy requests budoux mido "opencv-python-headless<5"
# 3. 素材の取得と生成
python fetch_images.py candidates   # 写真候補を取得(assets/sheets/ に一覧画像)
python fetch_images.py final        # selection.py で選んだ写真とライセンス情報を取得
python tts.py                       # ナレーション合成
python bgm.py                       # BGM・効果音
python render.py all                # out/*.mp4 を出力
python export_upload.py             # upload/ に動画・字幕・サムネイル・説明文を書き出す
python credits.py                   # CREDITS.md を更新
```

台本(ナレーション、要点ラベル、出身者)は `content.py` にまとまっています。
