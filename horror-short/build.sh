#!/usr/bin/env bash
# frames/ の連番 JPEG と output/mix.wav から完成動画を書き出す。
# 音量は「測ってから一定のゲインをかける」だけで、強弱(静寂 → 絶叫)は潰さない。
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p output
TARGET=-14
if [ "${1:-}" = "--audio-only" ]; then AUDIO_ONLY=1; else AUDIO_ONLY=0; fi
I=$(ffmpeg -hide_banner -nostats -i output/mix.wav -af ebur128 -f null - 2>&1 | awk '/Integrated loudness/{f=1} f&&/I:/{print $2; exit}')
GAIN=$(python3 -c "print(round($TARGET - ($I), 2))")
echo "measured I=$I LUFS → gain ${GAIN} dB"
AF="volume=${GAIN}dB,aresample=192000,alimiter=limit=0.8:attack=1:release=50:level=false,aresample=48000"
if [ $AUDIO_ONLY = 1 ]; then   # 映像はそのまま、音だけ差し替える
  ffmpeg -y -hide_banner -loglevel error -i output/furikaeruna.mp4 -i output/mix.wav -map 0:v -map 1:a -c:v copy -af "$AF" -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart -shortest output/_tmp.mp4
  mv output/_tmp.mp4 output/furikaeruna.mp4
else
# フィルムグレインはビットレートを大きく食うので、軽いノイズ低減 + 2 パスでサイズを抑える
VF="hqdn3d=1.2:1.2:3:3,format=yuv420p"
VOPT="-c:v libx264 -preset slow -b:v 6500k -maxrate 11000k -bufsize 22000k -tune film -profile:v high -r 30 -g 60 -color_primaries bt709 -color_trc bt709 -colorspace bt709"
ffmpeg -y -hide_banner -loglevel error -framerate 30 -i frames/%05d.jpg -vf "$VF" $VOPT -pass 1 -passlogfile /tmp/furikaeruna_2pass -an -f null /dev/null
ffmpeg -y -hide_banner -loglevel error -framerate 30 -i frames/%05d.jpg -i output/mix.wav -vf "$VF" $VOPT -pass 2 -passlogfile /tmp/furikaeruna_2pass \
  -af "$AF" \
  -c:a aac -b:a 256k -ar 48000 -ac 2 -movflags +faststart -shortest output/furikaeruna.mp4
fi
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 output/furikaeruna.mp4
ffmpeg -hide_banner -nostats -i output/furikaeruna.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
