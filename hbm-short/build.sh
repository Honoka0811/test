#!/usr/bin/env bash
# 動画を最初から作り直す: ナレーション+BGM → 映像 → 合成(-14 LUFS に正規化)
# 使い方: ./build.sh [process|stacking|full]   (既定は process)
# 事前に VOICEVOX_ORT / VOICEVOX_VVM / VOICEVOX_DICT を設定しておく(README 参照)
set -euo pipefail
cd "$(dirname "$0")"
EP=${1:-process}
case "$EP" in
  process)  PRE=output/hbm_short;    THUMB_T=4.6 ;;
  stacking) PRE=output/hbm_stacking; THUMB_T=1.8 ;;
  full)     PRE=output/hbm_full;     THUMB_T=4.6 ;;
  *) echo "unknown episode: $EP" >&2; exit 1 ;;
esac
[ -d node_modules ] || npm install
python3 narrate.py "$EP"                 # ${PRE}_mix.wav, timeline_${EP}.js, 字幕SRT
node capture.js --ep "$EP" "${PRE}_silent.mp4"
SRC=${PRE}_silent.mp4; MIX=${PRE}_mix.wav; OUT=${PRE}.mp4
M=$(ffmpeg -hide_banner -i "$MIX" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i "$SRC" -i "$MIX" -map 0:v -map 1:a -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$OUT"
node capture.js --ep "$EP" --still "$THUMB_T" "${PRE}_thumbnail.png"
ffmpeg -y -hide_banner -loglevel error -i "${PRE}_thumbnail.png" -q:v 2 "${PRE}_thumbnail.jpg" && rm "${PRE}_thumbnail.png"
echo "wrote $OUT"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 "$OUT"
ffmpeg -hide_banner -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
