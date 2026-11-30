# 東京のデカイ駅ランキング TOP6 — ショート動画

1日の乗降客数で東京の駅をランキングした縦型ショート動画です。6位から1位へカウントダウンします。

- 形式: 1080×1920 / 30fps / 約42.5秒
- ナレーション: VOICEVOX:玄野武宏
- BGM・効果音: 自作（numpyで合成、権利フリー）

## 成果物

- **アップロード用一式: `upload/`**
  - `tokyo_station_ranking_final.mp4`: 最終版。音量を-14 LUFSに正規化し、ステレオAACで書き出し
  - `subtitles_ja.srt`: 字幕
  - `thumbnail.jpg`: サムネイル
  - `metadata.md`: タイトル・説明文・タグ
- `output/`: 途中の生成物（無音版の動画、ナレーション音声、ミックス音声）

## データ（2024年度・1日の乗降人員・万人）

各社が公表した乗降人員の合計です。JR東日本の分は「乗車人員×2」で換算しています。

| 順位 | 駅 | 合計 | 内訳 |
|---|---|---|---|
| 1 | 新宿 | 307.3 | JR東日本 133.4 / 京王 67.0 / 小田急 45.1 / 都営 41.8 / メトロ 20.0 |
| 2 | 池袋 | 236.4 | JR東日本 99.8 / メトロ 51.8 / 西武 42.8 / 東武 41.9 |
| 3 | 渋谷 | 214.6 | 東急 101.8 / JR東日本 64.9 / 京王 28.7 / メトロ 19.2 |
| 4 | 東京 | 126.8 | JR東日本 86.9 / JR東海 20.0 / メトロ 19.9 |
| 5 | 北千住 | 115.8 | 東武 41.3 / JR東日本 39.7 / メトロ 24.1 / つくばEX 10.6 |
| 6 | 品川 | 88.6 | JR東日本 57.6 / 京急 24.2 / JR東海 6.8 |

### 出典

- kashikapedia「駅の利用者数ランキング」（2024年度、各社公表値の合算）
  https://kashikapedia.com/station-passengers-data/
- JR東日本「各駅の乗車人員 2024年度」
  https://www.jreast.co.jp/company/data/passenger/
- Guinness World Records「Busiest railway station」（新宿）
  https://www.guinnessworldrecords.com/world-records/Busiest-Station

### データの注意点

- 東急の値には、他社線との乗り換え人員と直通運転の通過人員が含まれます。
- 4位（東京）と5位（北千住）は、集計方法によって入れ替わります。東京駅はJR東海とメトロの分まで含めて合計しないと、北千住より下になります。

## 再生成の方法

```bash
node capture.js output/video_silent.mp4   # 映像（無音）を書き出す
python3 narrate.py                         # ナレーションを合成し、BGM・効果音とミックスして output/tokyo_station_ranking.mp4 を作る
./export_upload.sh                         # upload/ に最終版一式を書き出す
node snap.js <出力先ディレクトリ> 7.5 35    # 指定した秒のフレームをPNGで確認する
```

VOICEVOXのセットアップ（`VOICEVOX_ORT` と `VOICEVOX_VVMS`）は `../pacific-war-analysis/README.md` と同じです。必要なのは `4.vvm` です。
