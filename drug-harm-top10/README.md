# ヤバい薬物 TOP10 — ショート動画

「どの薬物がいちばん害が大きいか」を、英国の専門家パネルによる採点(Nutt ら, Lancet 2010)で
10位から1位までカウントダウンする縦型ショート動画(1080×1920 / 30fps / 約59秒)です。
ナレーションは VOICEVOX:四国めたん。

- **アップロード用一式: `upload/`**(最終mp4・字幕SRT・サムネイルJPG・タイトル/説明文/タグの `metadata.md`)
- 完成動画: `output/drug_harm_top10.mp4`
- ナレーション音声のみ: `output/narration.wav` / BGM+効果音のみ: `output/bgm.wav`(自作・権利フリー)
- 原稿: `narration_script.txt`

## 構成(約59秒)

| 時間 | 内容 |
|---|---|
| 0:00–0:06 | タイトル「ヤバい薬物 TOP10」/2010年・英国の専門家による採点であることの説明 |
| 0:06–0:41 | 10位→2位をカウントダウン(順位ごとに名前・点数・主な害、下段の棒グラフが埋まっていく) |
| 0:41–0:43 | 「そして、第1位は……」 |
| 0:43–0:49 | 1位 アルコール 72点/内訳(本人への害 26 + 周囲への害 46) |
| 0:49–0:53 | 補足: フェンタニルは当時の評価対象外 |
| 0:53–0:59 | まとめ「合法でも害は大きい/順位が低くても安全ではない」+ 出典・評価の限界・クレジット・相談先 |

## 表現上の配慮

誤解や危険な受け取り方を避けるため、次の点に気をつけています。

- ベンゾジアゼピン(睡眠薬・抗不安薬の成分)は「乱用した場合の話」と明示し、「処方薬は自己判断でやめないで」と添える(急な中断は離脱症状の危険があるため)
- 「適量」「強力」など、使用量や効き目を肯定的に聞こえさせる言い方は使わない
- 締めは「合法でも害は大きい」「順位が低くても安全ではない」とし、下位の薬物を安全と受け取られないようにする
- 2010年の英国での1つの評価であること、採点方法には異論もあることを画面に明記する
- タバコ・アルコールは「20歳以上は合法」と表記する

## 使用データ

出典: Nutt DJ, King LA, Phillips LD. *Drug harms in the UK: a multicriteria decision analysis.* Lancet 2010; 376: 1558–65.
本人への害9項目+他者への害7項目の計16項目を、専門家が100点満点で採点したもの。

| 順位 | 薬物 | 総合スコア |
|---|---|---|
| 1 | アルコール | 72(本人 26 + 他者 46) |
| 2 | ヘロイン | 55 |
| 3 | クラック・コカイン | 54 |
| 4 | メタンフェタミン | 33 |
| 5 | コカイン | 27 |
| 6 | タバコ | 26 |
| 7 | アンフェタミン | 23 |
| 8 | 大麻 | 20 |
| 9 | GHB | 19 |
| 10 | ベンゾジアゼピン | 15(ケタミンと同点) |

注意点(動画内でも触れています):
- 2010年当時の**英国**での評価で、使用者数の多さも点数に反映される(アルコールが1位になる主因)。
- フェンタニルは当時の評価対象外。現在は米国の薬物過量死の最大の原因。

## 再生成の方法

```bash
cd drug-harm-top10
python3 narrate.py     # 四国めたんで合成 → timeline.js / output/narration.wav / bgm.wav / mix.wav / subtitles_ja.srt
node capture.js        # timeline.js に合わせて映像を描画し、mix.wav と合成 → output/drug_harm_top10.mp4
./export_upload.sh     # upload/ に最終版を書き出す(-14 LUFS 正規化・ステレオAAC・SRT・JPG)
node thumbnail.js      # サムネイルだけを描き直す場合(output/thumbnail.png)
```

映像は音声に合わせる方式です。`narrate.py` がセリフごとの実測の長さから `timeline.js` を作り、
`render.html` はその時刻に合わせて順位の表示・字幕・1位発表の演出を行います。
原稿(`narrate.py` の `CUES`)を書き換えたら、上の3つを順に実行し直してください。

- `render.html` … Canvas 2D で `render(t)` が時刻 t 秒のフレームを決定論的に描画(ブラウザで開くとプレビュー再生、`?t=43` で静止)。サムネイルは別デザインで `renderThumb()`(`?thumb` で表示)
- `capture.js` … Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg(libx264)で mp4 化
- `bgm.py` … BGM(Aマイナー / 112BPM)と効果音(順位ごとの合図音、1位発表前のライザーとインパクト)を numpy だけで合成
- `narrate.py` … VOICEVOX(四国めたん ノーマル, style 2)で合成。BGM はナレーション中に自動で音量を下げてミックス
- 必要なもの: Node.js, `playwright`(Chromium), `ffmpeg`, Python 3 + `numpy` + `pyopenjtalk`(辞書用), フォント Noto Sans JP(無ければ IPAゴシックで描画)

### VOICEVOX のセットアップ

VOICEVOX CORE の GitHub リリースから次を取得し、環境変数でパスを渡します。

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| Python ラッパー `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| ONNX Runtime `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT`(展開後の `lib/libvoicevox_onnxruntime.so`) |
| 音声モデル `0.vvm`(四国めたん) | VOICEVOX/voicevox_vvm releases | `VOICEVOX_VVMS`(置いたディレクトリ) |
| Open JTalk 辞書 | `pyopenjtalk` 同梱のものを自動使用 | `VOICEVOX_DICT`(任意) |

スタイルを変える場合は `VOICEVOX_STYLE=6 python3 narrate.py`(0 あまあま / 6 ツンツン / 4 セクシー)、
話速は `VOICEVOX_SPEED` で変えられます。

VOICEVOX の音声を公開する場合は、利用規約に従い「VOICEVOX:四国めたん」のクレジット表記が必要です
(動画の最後のカードと `upload/metadata.md` の説明文に記載済み)。
