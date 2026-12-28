# AI × 電力 どの国に余力がある? — ショート動画

AIデータセンターの電力需要と、国ごとの発電の余力をまとめた縦型ショート動画(1080×1920 / 30fps / 約84秒)です。
ナレーションは VOICEVOX:ずんだもん、BGM はプログラムで合成したオリジナルです。

- 完成動画: `output/ai_datacenter_power_short.mp4`
- 字幕: `output/subtitles_ja.srt`
- サムネイル: `output/thumbnail.jpg`
- タイトル案・説明文案・タグ案: `output/metadata.md`

## 構成

| シーン | 内容 | 主な数字と出典 |
|---|---|---|
| タイトル | データセンターの電力消費 | 2030年に約945TWh、2024年の約2倍(IEA) |
| 発電所を建てる速さ | 2025年の電源新設 | 中国 約543GW(国家能源局・報道)、米国 53GW(EIA) |
| 国ごとの余力 | 4段階の定性評価 | 千葉・印西で受電まで最大10年待ちの事例(報道) |
| 米国:2026年の新設計画 | 電源別の計画値 | 太陽光43.4 / 蓄電池24 / 風力11.8 / ガス6.3GW、合計約86GW(EIA) |
| ガス火力と原子力 | タービン不足と原発再稼働 | 納期は早くて2028年末、Palisades / Crane / Duane Arnold |
| 2030年前後からの電源 | 効き始める時期の目安 | 太陽光+風力 81GW(2027)→48GW(2028)(BloombergNEF 2025年7月予測) |
| 宇宙データセンター | 計画とコスト | SpaceX 最大100万基を申請、1GW・5年で宇宙510億ドル / 地上160億ドル(IEEE Spectrum) |
| まとめ | 3点の要約とクレジット | — |

数字は2026年12月時点の情報で、調査機関ごとに基準が違うため概数です。「国ごとの余力」は統計と報道にもとづく定性評価です。

## 作り直す方法

```bash
./build.sh
```

1. `build_audio.py` … `script.py` の原稿を文ごとに VOICEVOX(ずんだもん ノーマル, style 3)で合成し、`timeline.js` と字幕SRTを書き出す。`bgm.py` のBGMをナレーション中だけ音量を下げてミックスする
2. `capture.js` … `render.html`(Canvas 2D、`render(t)` が時刻 t のフレームを描く)を Playwright で1フレームずつ撮り、ffmpeg で mp4 にする
3. 音量を -14 LUFS に正規化して映像と合成する

読みの確認は `python3 build_audio.py --kana` でできます。誤読やアクセントは `script.py` の `KANA_FIX` で直します。

映像のシーンの長さは `timeline.js`(音声の長さ)に従うので、原稿を変えたら `./build.sh` を実行し直すだけで同期します。

### 必要なもの

- Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy`
- フォント: Noto Sans JP(notofonts/noto-cjk のリリース `16_NotoSansJP.zip`)
- VOICEVOX CORE 0.17.1(GitHub リリースから取得)

| 必要なもの | 取得元 | 環境変数 |
|---|---|---|
| `voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl` | VOICEVOX/voicevox_core releases → `pip install` | — |
| `voicevox_onnxruntime-linux-x64-1.17.3.tgz` | VOICEVOX/onnxruntime-builder releases | `VOICEVOX_ORT` |
| 音声モデル `0.vvm`(ずんだもん) | VOICEVOX/voicevox_vvm releases 0.17.1 | `VOICEVOX_VVMS` |
| Open JTalk 辞書 `open_jtalk_dic_utf_8-1.11` | r9y9/open_jtalk releases v1.11.1 | `VOICEVOX_DICT` |

## クレジット

公開するときは、VOICEVOX とずんだもんの利用規約に従い「VOICEVOX:ずんだもん」の表記が必要です(動画内に常時表示しています)。
BGM は外部音源を使っていないため、権利表記は不要です。
