# 金属の値段ランキング TOP12 — ショート動画

主な金属12種類を「1gあたりの価格」が安い順(12位→1位)に紹介する縦型ショート動画です。
1080×1920 / 30fps / 約110秒。ナレーションは VOICEVOX:ずんだもん、BGM と効果音は自作、写真は Wikimedia Commons の39枚を使用しています。

- **完成動画: `output/metal_price_ranking.mp4`**
- サムネイル: `output/thumbnail.jpg`(縦 1080×1920)、`output/thumbnail_wide.jpg`(横 1280×720)
- タイトル案・説明文案: `upload.md`
- 字幕ファイル: `output/subtitles_ja.srt`(動画内にも字幕を焼き込み済み)
- 写真のクレジット一覧: `photos/CREDITS.md`

## 内容

| 順位 | 金属 | 1gあたり | 動画で紹介する用途(写真) |
|---|---|---|---|
| 12 | アルミニウム | 約0.4円 | 飲料缶、航空機、アルミホイル |
| 11 | 亜鉛 | 約0.6円 | 亜鉛めっき鋼板、真鍮 |
| 10 | 銅 | 約1.9円 | 電線、電子基板、銅管 |
| 9 | ニッケル | 約2.4円 | ステンレス鋼、EVのバッテリー |
| 8 | スズ | 約6.8円 | はんだ付け、缶詰 |
| 7 | 銀 | 約218円 | 宝飾品、太陽電池 |
| 6 | パラジウム | 約4,700円 | 排ガス触媒、電子部品 |
| 5 | プラチナ | 約6,850円 | 宝飾品、燃料電池車 |
| 4 | ルテニウム | 約8,300円 | ハードディスク、電子回路の部品 |
| 3 | 金 | 約18,700円 | 宝飾品、地金、電子部品 |
| 2 | ロジウム | 約45,100円 | 排ガス触媒、めっき |
| 1 | イリジウム | 約50,700円 | 点火プラグ、水素製造 |

価格は 2026年12月22日前後の国際相場を 1ドル=約161.7円 で換算した目安です(国内の小売価格とは異なります)。

## 公開するときのクレジット

VOICEVOX の利用規約と写真のライセンス(CC BY など)により、クレジット表記が必要です。動画内には表記済みですが、概要欄にも次を貼っておくと確実です。

```
音声: VOICEVOX:ずんだもん
BGM・効果音: 自作
写真: Wikimedia Commons(作者とライセンスは動画内の各写真に表記)
価格: 2026年12月22日前後の国際相場を1ドル=約161.7円で換算した目安
```

写真ごとの作者・ライセンス・出典リンクは `photos/CREDITS.md` にあります。使用した写真は CC0 / パブリックドメイン / CC BY のものだけで、継承(SA)条件つきの写真は使っていません。

## 作り直す方法

```bash
cd metal-price-ranking
./build.sh
```

| ファイル | 役割 |
|---|---|
| `data.py` | ランキング・価格・ナレーション原稿・写真の割り当て(内容を変えるときはここ) |
| `build_audio.py` | ずんだもんの音声を合成し、その長さからタイムライン(`timeline.js`)を決め、BGM・効果音とミックス |
| `vv.py` | VOICEVOX CORE のラッパー。読み間違い(パラジウム、小数の「4円」など)の補正を含む |
| `bgm.py` | BGM(Fメジャー・124BPM)と効果音を numpy だけで合成。外部音源を使わないため権利表記は不要 |
| `render.html` | Canvas 2D で時刻 t のフレームを描画(ブラウザで開くとプレビュー再生) |
| `capture.js` | Playwright で1フレームずつ撮影し、ffmpeg で mp4 化 |
| `thumb.html` / `thumb.js` | サムネイルのデザインと書き出し |
| `build.sh` | 上記を順に実行し、音量を約 -14 LUFS に整えて完成動画を書き出す |

必要なもの: Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy` + `pyopenjtalk` + `voicevox_core`。

### VOICEVOX のセットアップ

VOICEVOX の GitHub リリースから次を取得し、環境変数でパスを渡します。

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT`(展開後の `lib/libvoicevox_onnxruntime.so`) |
| 音声モデル `0.vvm`(ずんだもん) | VOICEVOX/voicevox_vvm releases | `VOICEVOX_VVMS`(置いたディレクトリ) |

話し方を変える場合は `VOICEVOX_STYLE=1 ./build.sh`(1 = あまあま、7 = ツンツン)のようにします。
