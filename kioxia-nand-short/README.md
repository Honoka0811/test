# キオクシアのNANDフラッシュメモリがスゴすぎる — ショート動画

縦型ショート動画(1080×1920 / 30fps / 62秒)。ナレーションは **VOICEVOX:四国めたん**(ノーマル)、BGMは自作(numpy合成・権利フリー)。

- 完成動画: `output/kioxia_nand_metan.mp4`(H.264 + AAC ステレオ、約 -15 LUFS)
- 字幕: `output/subtitles_ja.srt`(画面にも焼き込み済み)/ サムネイル: `output/thumbnail.jpg`(`thumbnail.html` を `node thumb.js` で撮影)
- タイトル案・説明文・タグ: `metadata.md`
- ナレーションのみ: `output/narration.wav` / BGMのみ: `output/bgm.wav`

## 構成

| 時間 | シーン | 内容 |
|---|---|---|
| 0:00 | タイトル | キオクシアのNANDフラッシュメモリがスゴすぎる! |
| 0:05 | ルーツ | 1984 フラッシュメモリ発表 → 1987 NAND型を東芝が発表 → 2017 東芝メモリ → 2019 キオクシア |
| 0:16 | 3次元積層 BiCS | 2007年に発表。平屋→タワマンのアニメーション |
| 0:25 | 332層 | 世代別積層数 48/64/96/112/162/218/332、第8世代比 密度+59%・速度+33%(4.8Gb/s) |
| 0:36 | CBA | 回路ウエハーとメモリセルウエハーを別々に作って貼り合わせ |
| 0:45 | SSD | KIOXIA LC9 245.76TB = DVD約52,000枚分(4.7GB換算) |
| 0:53 | まとめ | スマホ・AI・クラウド・クルマを支える日本発の記憶技術 + クレジット |

## 主な出典

- キオクシア 沿革(1987年 NAND型フラッシュメモリ発表、2007年 3次元フラッシュメモリ技術発表、2019年 社名変更)
- キオクシア 2026年7月 第10世代BiCS FLASHサンプル出荷の発表(332層、4.8Gb/s、第8世代比 ビット密度+59%・速度+33%)
- キオクシア 2025年7月22日 LC9シリーズ 245.76TB NVMe SSD の発表

市場シェアの順位は調査会社・四半期によって食い違うため、動画では扱っていません。

## 再生成

```bash
python3 narrate.py   # 四国めたんのナレーション合成 → output/cues.js(字幕タイミング), srt, BGM ダッキングミックス
node capture.js      # render.html を1フレームずつ撮影 → output/video_silent.mp4
ffmpeg -y -i output/video_silent.mp4 -i output/mix.wav -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart output/kioxia_nand_metan.mp4
```

- 原稿は `lines.py`(`READ` = 読み上げ用のカナ表記、`SUB` = 字幕表示用)。
- VOICEVOX CORE 0.16.3 + `0.vvm`(四国めたん・ずんだもん等)を使用。セットアップは `../pacific-war-analysis/README.md` と同じで、vvm を `0.vvm` にするだけ。
  スタイル変更は `VOICEVOX_STYLE=0`(あまあま)/ `6`(ツンツン)/ `4`(セクシー)。
- 公開時は VOICEVOX 利用規約に従い「VOICEVOX:四国めたん」のクレジットが必要(動画の最後と説明文に記載)。
