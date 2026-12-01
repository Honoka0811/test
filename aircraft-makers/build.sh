#!/usr/bin/env bash
# 一括ビルド: ナレーション合成 → コマ撮り → 音声合成(-14 LUFS)→ サムネイル → upload/ へ書き出し
# 使い方: ./build.sh          全部やり直す
#         ./build.sh mux      撮影済みの無音動画と音声から最終版だけ作り直す
set -euo pipefail
cd "$(dirname "$0")"
OUT=output; UP=upload; NAME=aircraft_makers
mkdir -p "$OUT" "$UP"

if [ "${1:-all}" != "mux" ]; then
  python3 narrate.py                       # timeline.js / narration.wav / mix.wav / subtitles_ja.srt
  node capture.js "$OUT/${NAME}_silent.mp4"
fi

# 音量を -14 LUFS(YouTube 基準)へ 2 パスで正規化し、ステレオ AAC で多重化
M=$(ffmpeg -hide_banner -i "$OUT/mix.wav" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i "$OUT/${NAME}_silent.mp4" -i "$OUT/mix.wav" -map 0:v -map 1:a -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,volume=1.5dB" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$UP/${NAME}_final.mp4"

NOSUB=1 node capture.js --stills 6.5 "$OUT/stills" >/dev/null
ffmpeg -y -hide_banner -loglevel error -i "$OUT/stills/t0006.5.png" -q:v 2 "$UP/thumbnail.jpg"
cp "$OUT/subtitles_ja.srt" "$UP/subtitles_ja.srt"

echo "wrote $UP/"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 "$UP/${NAME}_final.mp4"
ffmpeg -hide_banner -i "$UP/${NAME}_final.mp4" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
