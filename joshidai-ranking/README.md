# 女子大限定 大学ランキング TOP10 — ショート動画

日本の女子大学を入試難易度と一般的な評価で並べた TOP10 を、10位から1位へカウントダウン形式で紹介する
縦型ショート動画(1080×1920 / 30fps / 約66秒)です。ナレーションは VOICEVOX:四国めたん。
各大学のキャンパス写真(Wikimedia Commons)入りで、どんな大学かイメージできるようにしています。

- **アップロード用一式: `upload/`**(最終mp4・字幕SRT・サムネイルJPG・タイトル/説明文/タグの `metadata.md`)
- 中間ファイル(無音版 `joshidai_ranking.mp4`、ナレーションのみ `narration.wav`、BGM のみ `bgm.wav` など)は `output/` に生成されます(サイズが大きいため mp4 / wav はリポジトリには含めていません。`./build.sh` で再生成できます)
- 原稿: `narration_script.txt`

## ランキング(目安)

| 順位 | 大学 | 区分 | 所在地 | ひとこと |
|---|---|---|---|---|
| 1 | お茶の水女子大学 | 国立 | 東京 | 女子大の最難関 |
| 2 | 奈良女子大学 | 国立 | 奈良 | 西日本のトップ |
| 3 | 津田塾大学 | 私立 | 東京 | 私立最上位・英語教育に強い(女子大御三家) |
| 4 | 東京女子大学 | 私立 | 東京 | 女子大御三家のひとつ |
| 5 | 日本女子大学 | 私立 | 東京 | 学部が幅広い(女子大御三家) |
| 6 | 京都女子大学 | 私立 | 京都 | 関西私立女子大の上位 |
| 7 | 同志社女子大学 | 私立 | 京都 | 関西私立女子大の上位 |
| 8 | 神戸女学院大学 | 私立 | 兵庫 | 関西私立女子大の上位 |
| 9 | 昭和女子大学 | 私立 | 東京 | 就職実績で近年評価が高い |
| 10 | 聖心女子大学 | 私立 | 東京 | 伝統のある名門校 |
| 番外編 | 東京女子医科大学 | 私立 | 東京 | 日本で唯一の女子医科大学(医学部・看護学部) |

東京女子医科大学は医学部・看護学部だけの大学で、総合的な女子大と同じ物差しで並べにくいため、順位には入れず 1位のあとに「番外編」として紹介しています。

公式の統一ランキングは存在しないため、入試難易度(偏差値)と一般的な評価にもとづく**目安**です。
学部・入試方式で難易度は変わり、3〜5位や6〜8位の中の並びはほぼ横並びです。動画内にも「目安」と明記しています。

## 再生成の方法

```bash
cd joshidai-ranking
./setup_voicevox.sh   # 初回のみ: VOICEVOX CORE・音声モデル・辞書を ~/vv に取得
./build.sh            # 以下 5 ステップをまとめて実行
```

| ステップ | 内容 |
|---|---|
| `python3 prepare_photos.py <元画像フォルダ>` | (写真を差し替えるときだけ)元画像をカードの比率にトリミングして `photos/<順位>.jpg` と `photos/credits.json` を作る。`build.sh` には含まれない |
| `python3 narrate.py` | 原稿を 1 文ずつ VOICEVOX(四国めたん ノーマル, style 2, 話速 1.25)で合成し、その長さから `timeline.js`(シーン構成・字幕タイミング)と `output/narration.wav`、`output/subtitles_ja.srt` を生成 |
| `node capture.js` | `render.html` を Playwright(Chromium)で 1 フレームずつ撮影し、ffmpeg(libx264)で `output/joshidai_ranking.mp4` に |
| `node capture.js --thumb output/thumbnail.png` | サムネイル(専用デザイン。`render.html` の `renderThumb()`) |
| `python3 mix.py` | ナレーション + BGM(発話中は自動で音量を下げる)+ 効果音(順位発表のベル、1位のファンファーレ)をミックスして動画に合成 |
| `./export_upload.sh` | -14 LUFS に正規化し、ステレオ AAC で `upload/` に書き出し |

- `photos/` … 各大学の写真(トリミング済み)と出典 `credits.json`。順位発表のあと円盤が左上のバッジに縮み、写真カードが出る。写真の右下に撮影者とライセンスを表示
- `capture.js` は写真を canvas から読み出せるよう、このフォルダを localhost で配信して開く(file:// だと tainted canvas になるため)
- `render.html` … Canvas 2D。`render(t)` が時刻 t 秒のフレームを決定論的に描画(ブラウザで開くとプレビュー再生、`?t=12.3` で静止フレーム)
- `bgm.py` … 明るいポップ調 BGM(C メジャー・116BPM)と効果音を numpy だけで合成。外部音源を使わないため権利表記は不要
- 必要なもの: Node.js + `playwright`(Chromium)、`ffmpeg`、Python 3 + `numpy` + `voicevox_core`

### 原稿・順位を変えるとき

`narrate.py` の `SCENES` を書き換えて `./build.sh` を再実行します。映像の尺と字幕はナレーションの長さに自動で追従します。
声のスタイルは `VOICEVOX_STYLE=0 python3 narrate.py`(0 = あまあま / 6 = ツンツン / 4 = セクシー)、話速は `VOICEVOX_SPEED` で変えられます。

## クレジット・ライセンス

- 音声: **VOICEVOX:四国めたん** — 公開時はこのクレジット表記が必要です(動画内とまとめ画面、`upload/metadata.md` の説明文に記載済み)。利用条件は VOICEVOX と四国めたん(東北ずん子・ずんだもんプロジェクト)の利用規約を確認してください
- 写真: Wikimedia Commons(下表)。動画内の各写真の右下と、`upload/metadata.md` の説明文に撮影者・ライセンスを記載済み
- フォント: M PLUS Rounded 1c / Noto Sans JP(SIL Open Font License 1.1、`fonts/OFL.txt`)
- BGM・効果音: 自作(`bgm.py`)

### 写真の出典

| 順位 | 写真 | 撮影者 | ライセンス | 出典 |
|---|---|---|---|---|
| 1 | お茶の水女子大学 正門 | Abasaa | Public domain | [Commons](https://commons.wikimedia.org/wiki/File:Ochanomizu_University_Main_Gate_01.JPG) |
| 2 | 奈良女子大学 記念館 | 663highland | [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/) | [Commons](https://commons.wikimedia.org/wiki/File:Nara_Women%27s_University_Nara_Japan01s5.jpg) |
| 3 | 津田塾大学 小平キャンパス | Hykw-a4 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Tsudajukuuniv.JPG) |
| 4 | 東京女子大学 本館 | Kakidai | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Tokyo_Woman%27s_Christian_University_03.jpg) |
| 5 | 日本女子大学 正門 | Kakidai | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Japan_Women%27s_University.jpg) |
| 6 | 京都女子大学 | Corpse Reviver | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Kyoto_Women%27s_University.jpg) |
| 7 | 同志社女子大学 京田辺キャンパス 友和館 | Doujo koho | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Yuwakan.jpg) |
| 8 | 神戸女学院大学 文学館 | Miya | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Vories_kc_01.jpg) |
| 9 | 昭和女子大学 正門 | Abasaa | Public domain | [Commons](https://commons.wikimedia.org/wiki/File:Showa_Women%27s_University.JPG) |
| 10 | 聖心女子大学 | Syced | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) | [Commons](https://commons.wikimedia.org/wiki/File:University_of_the_Sacred_Heart.jpg) |
| 番外編 | 東京女子医科大学 弥生記念講堂 | Kentin | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Commons](https://commons.wikimedia.org/wiki/File:Twmu_hospital_yayoi_memorial_hall_diabetes_center_wakamatsucho_shinjuku_tokyo_2009.JPG) |

いずれもトリミングして使用しています。CC BY / CC BY-SA の写真は**撮影者とライセンスの表示が必須**です(説明文のクレジットを消さないでください)。
CC BY-SA は「継承」条件があり、写真を加工したものを配布する場合は同じライセンスで提供する必要があります。
収益化する・企業アカウントで使うなど条件が気になる場合は、該当の写真をパブリックドメイン / CC0 / 自分で撮影した写真に差し替えてください(`prepare_photos.py` の `PHOTOS` を書き換えて再実行)。
