#!/usr/bin/env bash
# 動画を最初から作り直す: ナレーション合成 → 音声ミックス → 映像レンダリング → 合成(-14 LUFS に正規化)
set -euo pipefail
cd "$(dirname "$0")"
OUT=output
FINAL=$OUT/no_degree_high_income_top10.mp4

python3 narrate.py          # output/narration.wav, timeline.json/js, subtitles_ja.srt
python3 audio_mix.py        # output/mix.wav, bgm.wav
node capture.js             # output/video_silent.mp4

# 音量を -14 LUFS(YouTube 基準)に2パスで正規化し、ステレオ AAC で映像と合成
M=$(ffmpeg -hide_banner -i $OUT/mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$M" | python3 -I -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }
ffmpeg -y -hide_banner -loglevel error -i $OUT/video_silent.mp4 -i $OUT/mix.wav -map 0:v -map 1:a -c:v copy \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true" \
  -ac 2 -ar 48000 -c:a aac -b:a 192k -shortest -movflags +faststart "$FINAL"

# サムネイル(タイトル画面)
TH=$(python3 -I -c "import json; print('%.2f' % (json.load(open('$OUT/timeline.json'))['scenes'][0]['end'] - 0.7))")
node capture.js --stills "$TH" >/dev/null
ffmpeg -y -hide_banner -loglevel error -i $OUT/stills/*.jpg -q:v 2 $OUT/thumbnail.jpg
rm -rf $OUT/stills

echo "wrote $FINAL"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate:format=duration,size -of default=nw=1 "$FINAL"
ffmpeg -hide_banner -i "$FINAL" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
