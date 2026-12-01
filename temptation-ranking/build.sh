#!/usr/bin/env bash
# 動画を最初から作り直す: 映像の撮影 → 音声の合成 → 音量を -14 LUFS にそろえて合成 → upload/ に書き出し
set -euo pipefail
cd "$(dirname "$0")"
[ -d node_modules ] || npm install --silent
mkdir -p output upload
NAME=temptation_ranking_top5

# SKIP_CAPTURE=1 を付けると映像の撮り直しを省く(音だけ直したいとき用)
[ -n "${SKIP_CAPTURE:-}" ] || node capture.js output/video_silent.mp4
python3 audio.py

# 音量の正規化(1パス目で計測 → 2パス目でゲインだけ調整)
M=$(ffmpeg -hide_banner -i output/mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i output/video_silent.mp4 -i output/mix.wav -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,volume=0.9dB" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "upload/$NAME.mp4"

cp output/subtitles_ja.srt upload/subtitles_ja.srt
node capture.js --thumb output/thumbnail.png >/dev/null
ffmpeg -y -hide_banner -loglevel error -i output/thumbnail.png -q:v 3 upload/thumbnail.jpg

echo "wrote upload/$NAME.mp4"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 "upload/$NAME.mp4"
ffmpeg -hide_banner -i "upload/$NAME.mp4" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
