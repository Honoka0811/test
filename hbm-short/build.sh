#!/usr/bin/env bash
# 動画を最初から作り直す: ナレーション+BGM → 映像 → 合成(-14 LUFS に正規化)
# 事前に VOICEVOX_ORT / VOICEVOX_VVM / VOICEVOX_DICT を設定しておく(README 参照)
set -euo pipefail
cd "$(dirname "$0")"
[ -d node_modules ] || npm install
python3 narrate.py                       # output/mix.wav, timeline.js, 字幕SRT
node capture.js output/hbm_short_silent.mp4
SRC=output/hbm_short_silent.mp4; MIX=output/mix.wav; OUT=output/hbm_short.mp4
M=$(ffmpeg -hide_banner -i "$MIX" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i "$SRC" -i "$MIX" -map 0:v -map 1:a -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$OUT"
node capture.js --still 4.6 output/thumbnail.png
ffmpeg -y -hide_banner -loglevel error -i output/thumbnail.png -q:v 2 output/thumbnail.jpg && rm output/thumbnail.png
echo "wrote $OUT"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 "$OUT"
ffmpeg -hide_banner -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
