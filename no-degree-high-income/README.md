# 大卒じゃなくても高年収!職業ランキングTOP10 — ショート動画

大学を出ていなくても高年収が期待できる職業を、10位から1位へカウントダウンで紹介する縦型ショート動画
(1080×1920 / 30fps / 約97秒)です。ナレーションは VOICEVOX:ずんだもん、BGM・効果音は自作、写真は CC0 素材を36枚使用しています。

- **完成動画: `output/no_degree_high_income_top10.mp4`**
- サムネイル: `output/thumbnail.jpg`(専用デザイン。`node capture.js --thumb` で再生成)
- 字幕(SRT): `output/subtitles_ja.srt`
- ナレーションのみ `output/narration.wav`・BGMのみ `output/bgm.wav` は `./build.sh` で生成されます(容量が大きいためリポジトリには含めていません)
- 投稿用のタイトル・説明文・タグ案: `metadata.md`

## 構成

| 順位 | 職業 | 年収の目安 | ポイント |
|---|---|---|---|
| 10 | 電気系技術者(電気工事士・電気主任技術者) | 450〜700万円 | 受験資格なし・需要が安定 |
| 9 | 大手メーカー製造職 | 500〜800万円 | 高卒採用・期間工から正社員登用 |
| 8 | 電車運転士 | 550〜750万円 | 高卒入社 → 駅員 → 車掌 → 運転士 |
| 7 | 外航船員(航海士・機関士) | 600〜1,000万円 | 海技士の資格で世界の海へ |
| 6 | 施工管理技士 | 550〜900万円 | 実務経験で受験OK・人手不足 |
| 5 | 士業(司法書士・不動産鑑定士など) | 600〜1,000万円 | 受験資格なし・独立も可能 |
| 4 | ITエンジニア | 500〜1,200万円 | 学歴よりスキル重視・独学OK |
| 3 | 成果報酬型の営業(不動産・保険・M&Aなど) | 500〜2,000万円超 | 高卒OKの求人多数・成果次第 |
| 2 | 公認会計士 | 700〜1,200万円 | 受験資格なし(ただし超難関) |
| 1 | パイロット | 1,200〜1,700万円 | 航空専門学校・自衛隊の航空学生から |

オープニング(フック+タイトル)→ 10位〜2位 → ドラムロールつきの1位発表 → まとめ一覧、の流れです。
公的な「公式ランキング」は存在しないため、順位は賃金統計などの一般的な相場をもとにした独自のものです。
年収は目安で、会社・地域・経験で大きく変わります(動画内にも明記)。

## 作り直し方

```bash
cd no-degree-high-income
./build.sh      # ナレーション合成 → 音声ミックス → 映像レンダリング → 合成 まで一括
```

| ファイル | 役割 |
|---|---|
| `scenes.json` | 台本と画面の内容。`say` が読み上げ用(読み間違い対策でかな書きあり)、`sub` が字幕用。順位・職業名・年収・写真もここ |
| `narrate.py` | `scenes.json` を VOICEVOX(ずんだもん ノーマル, style 3)で1行ずつ合成し、`output/narration.wav`・`timeline.json/js`・字幕SRTを書き出す。映像の尺は音声の長さから自動で決まる |
| `bgm.py` | BGM(Cメジャー・132BPM のポップ調)と効果音(順位のドン、年収のピコン、ドラムロール、ファンファーレ)を numpy だけで合成。外部音源を使わないため権利表記は不要 |
| `audio_mix.py` | ナレーション+BGM+効果音をミックス。ナレーション中は BGM を自動で下げ、1位発表の直前は BGM を止めてドラムロールにする |
| `render.html` | Canvas 2D で `render(t)` が時刻 t 秒のフレームを描画(ブラウザで開くとプレビュー再生、`?t=80` で静止画) |
| `capture.js` | Playwright(Chromium)で1フレームずつ描画し、ffmpeg(libx264)で mp4 化。`--stills 秒,秒` で確認用の静止画 |
| `build.sh` | 上記を順に実行し、音量を -14 LUFS に正規化して合成。サムネイルも書き出す |

内容を変えたいときは `scenes.json` を編集して `./build.sh` を実行すれば、尺・字幕・効果音のタイミングまで自動で追従します。
話速は `VOICE_SPEED=1.4 ./build.sh`、声のスタイルは `VOICEVOX_STYLE=1 ./build.sh`(1=あまあま, 7=ツンツン)で変えられます。

### 必要なもの

Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy` + `pyopenjtalk`(辞書用)、VOICEVOX CORE。

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| Python ラッパー `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| ONNX Runtime `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT`(展開後の `lib/libvoicevox_onnxruntime.so`) |
| 音声モデル `0.vvm`(ずんだもん) | VOICEVOX/voicevox_vvm releases | `VOICEVOX_VVMS`(置いたディレクトリ) |

## 素材とクレジット

- **音声**: VOICEVOX:ずんだもん。公開時は利用規約に従い「VOICEVOX:ずんだもん」のクレジット表記が必要です(動画の最後と `metadata.md` の説明文に記載済み)。
- **写真**: PxHere の CC0 写真 36 枚。出典一覧は `photos/CREDITS.md`。
- **BGM・効果音**: `bgm.py` で合成したオリジナル。
- **フォント**: M PLUS Rounded 1c、Dela Gothic One(いずれも SIL Open Font License。`fonts/*/LICENSE`)。
