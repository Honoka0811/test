# あの軍艦は、どこ生まれ? — 戦前日本の造船会社(ショート動画)

戦前日本の有力な造船会社を「どの軍艦を造ったか」で紹介する縦型ショート動画です
(1080×1920 / 30fps / 約89秒)。古写真 46 枚を使い、ナレーションは VOICEVOX:四国めたん。

- **完成動画: `output/prewar_shipbuilders.mp4`**(H.264 + AAC ステレオ、-14 LUFS)
- 字幕: `output/subtitles_ja.srt` / サムネイル: `output/thumbnail.jpg`
- 投稿用のタイトル・説明文・タグ: `metadata.md`
- 写真の出典一覧: `CREDITS.md`(すべて Wikimedia Commons のパブリックドメイン画像)

## 構成

| 章 | 造船所 | 登場する艦 |
|---|---|---|
| つかみ | — | 武蔵、霧島、瑞鶴、雷、大和 |
| 其ノ一 | 三菱 長崎造船所 | 霧島、日向、武蔵、重巡 7 隻(古鷹・青葉・羽黒・鳥海・三隈・利根・筑摩) |
| 其ノ二 | 川崎造船所(神戸) | 榛名(霧島と同日竣工)、瑞鶴、大鳳、摩耶 |
| 其ノ三 | 藤永田造船所・浦賀船渠 | 山雲、雷(浦賀)、電(藤永田)、時雨 |
| 其ノ四 | 石川島造船所 | 天霧(PT-109 と衝突) |
| 其ノ五 | 播磨造船所 | 陸軍特殊船 神州丸、あきつ丸 |
| 其ノ六 | 横浜船渠 | 氷川丸、龍驤(船体) |
| 其ノ七 | 大阪鉄工所・三井 玉・浅野 鶴見 | 海防艦 鵜来、占守、択捉 |
| 真打ち | 海軍工廠 | 大和(呉)、翔鶴・信濃(横須賀) |
| しめ | その後の社名、1956 年に進水量世界一 | — |

## 作り直す手順

```bash
npm install                 # フォント(Noto Serif JP / Noto Sans JP)
python3 fetch_photos.py     # 写真を取得(photos/ に同梱済みなので通常は不要)
python3 narrate.py          # ナレーション合成 → output/narration.wav, timing.js, 字幕
node capture.js             # 映像を描画 → output/prewar_shipbuilders_silent.mp4
python3 mix.py              # BGM とミックスして完成版を書き出す
```

- `narrate.py` … 原稿(`LINES`)と読み・アクセント辞書(`WORDS`)。文ごとに合成し、語りの位置を `timing.js` に書き出す。映像はこの時刻に合わせて動くので、原稿を変えたら `narrate.py` → `capture.js` → `mix.py` の順に実行する。`python3 narrate.py --kana` で読みだけ確認できる
- `render.html` … Canvas で `render(t)` が時刻 t のフレームを描く。ショットの並びは `SHOTS`。`node serve.js` でブラウザ確認、`node shot.js 出力先 秒…` で静止画を書き出せる
- `thumb.html` / `thumb.js` … サムネイル(1080×1920)。`node thumb.js` で `output/thumbnail.jpg` を書き出す
- `bgm.py` / `mix.py` … BGM は numpy で合成した自作曲(権利表記不要)。語りの間は自動で音量を下げる
- 必要なもの: Node.js + Playwright(Chromium)、ffmpeg、Python 3(numpy, Pillow)、VOICEVOX CORE 0.17 系と音声モデル `0.vvm`(四国めたん)。パスは `VOICEVOX_ORT` / `VOICEVOX_VVMS` / `VOICEVOX_DICT` で指定

## 公開するときの注意

- VOICEVOX の利用規約により **「VOICEVOX:四国めたん」のクレジット表記が必要**です(動画の最後と `metadata.md` の説明文に記載済み)
- 年月日や建造所は一般的な艦艇資料の記述に基づきます。写真の説明は Wikimedia Commons の記載によります
