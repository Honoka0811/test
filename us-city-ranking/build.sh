#!/usr/bin/env bash
# 一括ビルド: ナレーション合成 → フレーム撮影 → BGM ミックス → 音量正規化して mp4 に合成
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build output
python3 narrate.py                      # build/narration.wav, build/timeline.{json,js}, output/subtitles_ja.srt
[ -n "${SKIP_CAPTURE:-}" ] || node capture.js build/video.mp4 4   # build/video.mp4(無音)。SKIP_CAPTURE=1 で省略
python3 mix.py                          # build/bgm.wav, build/mix.wav
# -14 LUFS(YouTube 基準)へ 2 パスで線形正規化
M=$(ffmpeg -hide_banner -i build/mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i build/video.mp4 -i build/mix.wav -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart output/us_city_population_top10.mp4
T=$(python3 -I -c "import json; s=json.load(open('build/timeline.json'))['scenes'][-2]; print(s['start']+s['dur']-1.2)")
node capture.js --frame "$T" build/thumbnail.png
ffmpeg -y -hide_banner -loglevel error -i build/thumbnail.png -q:v 2 output/thumbnail.jpg
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels:format=duration,size -of default=nw=1 output/us_city_population_top10.mp4
