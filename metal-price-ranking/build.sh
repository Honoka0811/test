#!/usr/bin/env bash
# 一括ビルド: 音声合成 → 映像レンダリング → 音量を -14 LUFS に正規化して合成
set -euo pipefail
cd "$(dirname "$0")"
python3 build_audio.py                      # output/mix.wav, timeline.js, 字幕SRT
node capture.js output/video_silent.mp4     # 映像(無音)
node capture.js --stills 5.6                # サムネイル用の静止画
ffmpeg -y -hide_banner -loglevel error -i output/stills/t0005.6.png -q:v 2 output/thumbnail.jpg
rm -rf output/stills

OUT=output/metal_price_ranking.mp4
# 音量を計測して -14 LUFS(YouTube 基準)まで持ち上げ、はみ出すピークだけリミッターで抑える
I=$(ffmpeg -hide_banner -i output/mix.wav -af ebur128 -f null - 2>&1 | awk '/^ +I:/{v=$2} END{print v}')
GAIN=$(python3 -I -c "print(round(-14.0 - ($I), 2))")
# 映像は配布用に再圧縮してファイルサイズを抑える(マスターは output/video_silent.mp4)
ffmpeg -y -hide_banner -loglevel error -i output/video_silent.mp4 -i output/mix.wav \
  -c:v libx264 -pix_fmt yuv420p -crf 23 -preset slow \
  -af "volume=${GAIN}dB,alimiter=limit=0.84:attack=5:release=80:level=false" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$OUT"
echo "wrote $OUT"
ffmpeg -hide_banner -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|LRA|Peak):" | tr -s ' '
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels:format=duration,size -of default=nw=1 "$OUT"
