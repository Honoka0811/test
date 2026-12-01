#!/usr/bin/env bash
# frames/ の連番 JPEG と output/mix.wav から完成動画を書き出す。
# 音量は「測ってから一定のゲインをかける」だけで、強弱(静寂 → 絶叫)は潰さない。
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p output
TARGET=-14
I=$(ffmpeg -hide_banner -nostats -i output/mix.wav -af ebur128 -f null - 2>&1 | awk '/Integrated loudness/{f=1} f&&/I:/{print $2; exit}')
GAIN=$(python3 -c "print(round($TARGET - ($I), 2))")
echo "measured I=$I LUFS → gain ${GAIN} dB"
ffmpeg -y -hide_banner -loglevel error -framerate 30 -i frames/%05d.jpg -i output/mix.wav \
  -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -profile:v high -r 30 -g 60 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -af "volume=${GAIN}dB,alimiter=limit=0.89:attack=2:release=60:level=false" \
  -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart -shortest output/furikaeruna.mp4
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 output/furikaeruna.mp4
ffmpeg -hide_banner -nostats -i output/furikaeruna.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
