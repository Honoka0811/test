# 公立大学ランキング TOP10 — ショート動画(ずんだもん解説)

国立・私立を除いた公立大学(都道府県立・市立)だけのランキングTOP10を紹介する、
縦型ショート動画(1080×1920 / 30fps / 約58秒)です。ナレーションは VOICEVOX のずんだもん、BGM は自作です。
各大学のキャンパス写真(Wikimedia Commons の自由利用ライセンスの写真 29 枚)を全画面で見せ、どんな大学かイメージしやすくしています。

- **アップロード用一式: `upload/`**(最終mp4・字幕SRT・サムネイルJPG・タイトル/説明文/タグの `metadata.md`)

## 構成(約58秒)

| 時間 | シーン | 内容 |
|---|---|---|
| 0:00–0:05 | タイトル | 10大学の写真コラージュ + 公立大学ランキング TOP10 |
| 0:05–0:15 | 10〜8位 | 都留文科大学 / 高崎経済大学 / 北九州市立大学 |
| 0:15–0:21 | 7〜6位 | 京都府立大学 / 兵庫県立大学 |
| 0:21–0:30 | 5〜4位 | 国際教養大学 / 名古屋市立大学 |
| 0:30–0:37 | 3位 | 横浜市立大学 |
| 0:37–0:43 | 2位 | 東京都立大学 |
| 0:43–0:52 | 1位 | 大阪公立大学(王冠・紙吹雪) |
| 0:52–0:58 | まとめ | 写真サムネイル付きのTOP10一覧 + 「順位は目安」の注記 + クレジット |

順位は、入試難易度・研究力・知名度などを総合した一般的な評価にもとづく**目安**です。
特定の公式ランキングの数値ではないため、動画と説明文にその旨を明記しています。

## 再生成の方法

```bash
cd public-university-ranking
python3 narrate.py   # ずんだもんでナレーション合成 → output/narration.wav, timeline.js, subtitles_ja.srt
node capture.js      # render.html を1フレームずつ撮影 → output/video_silent.mp4, thumbnail.png
python3 mix.py       # BGM合成 + ダッキング + -14 LUFS 正規化 → output/public_univ_ranking.mp4
```

- `narrate.py` … 原稿 `SCRIPT`(読み上げ用と字幕用を別々に持つ)を VOICEVOX(ずんだもん ノーマル, style 3)で合成。
  **シーンの長さはナレーションの長さから自動で決まり**、60秒を超えるときは話速を上げて収める。結果を `output/timeline.js` に書き出す
- `render.html` … Canvas 2D で `render(t)` が時刻 t のフレームを描画。`timeline.js` を読み、大学名が読まれるタイミングでその大学の写真パネルに切り替える(スライド切り替え・ゆっくりズーム・写真どうしのクロスフェード)。写真の右上に撮影者とライセンスを表示。低解像度の写真は引き伸ばさず、ぼかし背景+額縁で表示。字幕も焼き込み。ブラウザで開くとプレビュー再生
- `capture.js` … Playwright(Chromium、`--allow-file-access-from-files` 付き)で写真の読み込みを待ってから撮影し ffmpeg で mp4 化。最後に `renderThumb()` でサムネイルも書き出す
- `bgm.py` … 明るいポップ調BGM(Fメジャー / 124BPM / F–C–Dm–Bb。ベース・裏拍コード・キック/クラップ/ハイハット・木琴風メロディ)を numpy だけで合成。外部音源なし
- `mix.py` … 発話中は BGM を自動で下げる(声に対して発話中 約-10dB、無音部 約-7dB)。2パス loudnorm で -14 LUFS に揃え、ステレオ AAC で多重化

### 写真

`photos/` に大学ごとの写真(`{順位}_{番号}.jpg`)と、撮影者・ライセンス・出典の一覧 `credits.json`(`render.html` 用に同内容の `credits.js`)、表形式の `CREDITS.md` があります。
すべて Wikimedia Commons の CC0 / パブリックドメイン / CC BY / CC BY-SA の写真で、加工はリサイズ・トリミング・ズームのみです。
CC BY / CC BY-SA の写真を使うため、公開時は説明文に写真クレジットを載せてください(`upload/metadata.md` の説明文に記載済み)。
写真を差し替えるときは `photos/` の画像と `credits.json` / `credits.js` を更新します。各大学の区間に入りきる枚数(1枚あたり1.5秒以上)だけが使われます。

原稿を変えたいときは `narrate.py` の `SCRIPT` を、大学の情報は `render.html` の `UNIV` を書き換えて、上の3コマンドを再実行します。

### VOICEVOX のセットアップ

`pacific-war-analysis/README.md` と同じ手順です。ずんだもんの音声モデルは `0.vvm` です。

| 必要なもの | 環境変数(既定値) |
|---|---|
| `voicevox_core-0.17.1` の Python wheel | — |
| `voicevox_onnxruntime-linux-x64-1.17.3` | `VOICEVOX_ORT`(`/home/user/vv/ort/.../libvoicevox_onnxruntime.so`) |
| 音声モデル `0.vvm`(VOICEVOX/voicevox_vvm) | `VOICEVOX_VVMS`(`/home/user/vv/vvms`) |
| Open JTalk 辞書 `open_jtalk_dic_utf_8-1.11` | `VOICEVOX_DICT`(`/home/user/vv/open_jtalk_dic_utf_8-1.11`) |

公開時は「VOICEVOX:ずんだもん」のクレジット表記が必要です(動画の最後と説明文に記載済み)。
