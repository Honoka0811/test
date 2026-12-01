#!/bin/bash
# 全フレームをレンダリング → 効果音を合成 → mp4 に結合
# 使い方: ./build.sh [作業ディレクトリ]   (既定: ./build)
set -e
cd "$(dirname "$0")"
WORK=${1:-build}; W=${W:-720}; H=${H:-1280}; JOBS=${JOBS:-4}
TOTAL=$(python3 -c "import json;t=json.load(open('timeline.json'));print(round(t['duration']*t['fps']))")
mkdir -p "$WORK/frames"
for i in $(seq 0 $((JOBS-1))); do
  node render.mjs --w $W --h $H --mod $JOBS --rem $i --resume 1 --out "$WORK/frames" > "$WORK/render_$i.log" 2>&1 &
done
wait
python3 audio.py "$WORK/soundtrack.wav"
ffmpeg -y -loglevel error -framerate 30 -i "$WORK/frames/%05d.jpg" -i "$WORK/soundtrack.wav" \
  -vf "scale=1080:1920:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -crf 22 -maxrate 9M -bufsize 18M -profile:v high \
  -c:a aac -b:a 256k -movflags +faststart -shortest horror_short_404.mp4
echo "done: horror_short_404.mp4"
