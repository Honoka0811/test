#!/usr/bin/env bash
# 音声 → 映像 → 合成 の順に全部作り直す
set -euo pipefail
cd "$(dirname "$0")"
python3 build_audio.py          # output/mix.wav, timeline.js, 字幕SRT
node capture.js                 # output/video_silent.mp4
node thumbnail.js               # output/thumbnail.png / .jpg
SRC=output/video_silent.mp4; MIX=output/mix.wav; DST=output/ai_datacenter_power_short.mp4
# 音量を -14 LUFS(YouTube 基準)に正規化してステレオ AAC で合成
M=$(ffmpeg -hide_banner -i "$MIX" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i "$SRC" -i "$MIX" -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$DST"
echo "wrote $DST"
