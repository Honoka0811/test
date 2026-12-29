# 10人じゃんけんの確率 — YouTube Shorts

10人でじゃんけんをして1回で決着がつく確率(約5.2%)を、ずんだもんが解説する縦型ショート動画です。

| ファイル | 内容 |
|---|---|
| `output/janken10_shorts.mp4` | 完成動画(1080×1920 / 30fps / 約45秒 / H.264 + AAC) |
| `output/description.txt` | タイトル案と概要欄テキスト(**VOICEVOX:ずんだもん** のクレジット入り) |
| `output/subtitles_ja.srt` | 字幕ファイル(動画には焼き込み済み。YouTube の字幕用) |
| `output/thumbnail.jpg` | サムネイル(1080×1920。`node thumbnail.js` で再生成、デザインは `thumbnail.html`) |

## 作り直す

```bash
# VOICEVOX を起動しておく(アプリを起動するか、エンジンだけなら↓)
docker run -d -p 50021:50021 voicevox/voicevox_engine:cpu-latest

cd janken-10
python3 build.py        # output/ に mp4・概要欄・SRT を書き出す
```

必要なもの: Python 3 + `numpy`、Node.js + `playwright`(Chromium)、`ffmpeg`、VOICEVOX エンジン(`http://localhost:50021`)。
フォント(M PLUS Rounded 1c / SIL OFL)は初回に `fonts/` へ自動でダウンロードします。

- `build.py` … 台本(`SCENES`)→ VOICEVOX API(`/audio_query` → `/synthesis`、ずんだもん ノーマル = style 3)で文ごとに合成 → **音声の長さからシーンの長さを決定** → 映像 → BGM ミックス → 書き出し。全体が約45秒になるよう話速を自動調整します(`TARGET_SEC` で変更可)
- `render.html` … Canvas 2D。`render(t)` が時刻 t のフレームを描画。字幕はナレーションと同じ文で、下 300px は空けています
- `capture.js` … Playwright で 1 フレームずつ描画して ffmpeg に渡す
- `bgm.py` … BGM をコードで合成(C メジャー / 116BPM のマリンバ風ループ)。外部音源を使わないので権利表記は不要

台本やセリフを変えるときは `build.py` の `SCENES` を編集します。VOICEVOX が読み間違える箇所は `kana` で読みを指定しています
(「3分の2」→ さんぶんのに、「1組」→ ひとくみ、「平均19回」のアクセント)。

## 計算の確認

- 2^10 = 1024、(1024 − 2) × 3 = 3066、3^10 = 59049
- 3066 ÷ 59049 = 0.0519… → 約5.2%(あいこ 約94.8%)
- 平均回数 = 59049 ÷ 3066 = 19.26 → 約19回
- (2/3)^10 = 0.0173… → 約1.7%(1組ぶんしか数えていない誤り)

## クレジット

- 音声: **VOICEVOX:ずんだもん**(公開時は概要欄などにこの表記が必要です)
- BGM: 自作(`bgm.py` で生成)
- フォント: M PLUS Rounded 1c(SIL Open Font License 1.1)
