#!/usr/bin/env bash
# Rebuild the whole video. Usage: ./make.sh <voicevox_dir>
set -euo pipefail
cd "$(dirname "$0")"
VV="$1"

python3 synth.py "$VV"
DUR=$(python3 -c "import json; print(json.load(open('build/timeline.json'))['duration'])")
python3 bgm.py "$DUR"
node capture.js 30

ffmpeg -loglevel error -y -i build/video_noaudio.mp4 -i build/narration.wav -i build/bgm.wav -filter_complex "\
[1:a]aresample=44100,pan=stereo|c0=c0|c1=c0,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,volume=1.6,asplit=2[vo][sc];\
[2:a]volume=0.32[bg];\
[bg][sc]sidechaincompress=threshold=0.03:ratio=5:attack=20:release=350[duck];\
[vo][duck]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ar 44100 -shortest -movflags +faststart tetrapak_short.mp4
echo "wrote tetrapak_short.mp4"
