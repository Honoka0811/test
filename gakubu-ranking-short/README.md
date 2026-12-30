# 入ると得する学部ランキング TOP5(ショート動画)

`gakubu_ranking_short.mp4` … 縦型 1080×1920 / 30fps / 約60秒。

- ナレーション: VOICEVOX:ずんだもん(ノーマル)
- BGM・効果音: `make_audio.py` 内で波形合成したオリジナル音源
- フォント: M PLUS Rounded 1c(SIL Open Font License)

## 公開するとき

VOICEVOX の音声を使っているので、概要欄などに **「VOICEVOX:ずんだもん」** のクレジット表記が必要です
(動画内にも表示済み)。年収は厚労省「賃金構造基本統計調査」などに基づく概算です。

## 作り直す

台本・字幕・数字は `script.json`、見た目は `template.html` を編集して:

```bash
./build.sh
```

`python3` / `node`(playwright + chromium)/ `ffmpeg` が必要です。VOICEVOX コアとフォントは初回に `.cache/` へ取得します。
読み方の確認は `.cache/vv/venv/bin/python check_readings.py`。
