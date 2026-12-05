#!/usr/bin/env bash
# 「はい。ひとりです。」を最初から書き出す: 音 → 映像 → 合成 → アップロード用一式(upload/)
#   ./make_video.sh            すべて作り直す
#   ./make_video.sh --no-audio 音は output/audio.wav をそのまま使う(映像だけ直したとき)
set -euo pipefail
cd "$(dirname "$0")"
NAME=hai_hitori_desu

if [[ "${1:-}" != "--no-audio" ]]; then
  python3 audio/build_audio.py                      # output/audio.wav と timeline.json / timeline.js
fi

# 映像(真っ黒な画面に細い線と文字だけなので、粒状感の保護は付けない。
# 適応量子化も切る: 既定のままだと平らな黒に符号量が回り、文字や輪の縁が粗くなって、キーフレームのたびに縁が 1 コマ揺れる。
# 切ると、同じ区間の実測で PSNR が 59.3 → 61.6dB、キーフレームでの縁の最大誤差が 51 → 4 階調になる。ファイルは 2 割ほど大きくなる)
node tools/capture.js render.html output/video.mp4 --workers 3 --crf 12 --preset slow --tune none --x264 "aq-mode=0"
python3 tools/flash_check.py output/video.mp4      # 光の点滅が安全基準内か(だめなら終了コード 1 で止まる)

# 合成。立体音響(左右の時間差・ささやきの息)を壊さないよう、AAC の強度ステレオと雑音置換は切る
mkdir -p upload
ffmpeg -y -hide_banner -loglevel error -i output/video.mp4 -i output/audio.wav -map 0:v -map 1:a \
  -c:v copy -c:a aac -b:a 320k -aac_is 0 -aac_pns 0 -ar 48000 -ac 2 -movflags +faststart "upload/$NAME.mp4"

# サムネイル(冒頭の返事が出ているコマ)
node tools/capture.js render.html --stills 0.6 --outdir output/thumb > /dev/null
ffmpeg -y -hide_banner -loglevel error -i output/thumb/t000.60.png -q:v 2 upload/thumbnail.jpg

echo "wrote upload/$NAME.mp4"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate,bit_rate:format=duration,size \
  -of default=nw=1 "upload/$NAME.mp4"
ffmpeg -hide_banner -nostats -i "upload/$NAME.mp4" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):" | tr -s ' '
