# 大学以外の「超・狭き門」4選 ― 受験資格まとめ（ショート動画）

`out/semakimon-shorts.mp4` … 縦型 1080×1920 / 30fps / 約58秒

- ナレーション: **VOICEVOX:四国めたん**（VOICEVOX ENGINE 0.27.0、スタイル「ノーマル」）
- BGM: `src/bgm.py` で合成したオリジナル曲（外部素材なし）
- フォント: M PLUS Rounded 1c（SIL Open Font License）
- 内容: ボートレーサー養成所 / JRA競馬学校 騎手課程 / 日本競輪選手養成所 / 新国立劇場の研修所の、2027年入所向け公式募集要項をもとにした受験資格

## 公開するときの注意

- VOICEVOX の利用規約により、動画の概要欄などに **「VOICEVOX:四国めたん」** のクレジット表記が必要です（動画内にも表示済み）。
- 受験資格は年度ごとに変わります。公開前に各公式サイトの最新要項を確認してください。

## 作り直し方

```bash
docker run -d -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest
pip install numpy
./build.sh               # すべて作り直す
```

台本・表示内容は `src/scenes.json`（`t` が字幕、`s` が読み上げ用テキスト）、
見た目は `src/video.html`、BGM は `src/bgm.py` を編集します。
