#!/usr/bin/env bash
# ショート動画を最初から作り直す。
# 前提: VOICEVOX ENGINE が 127.0.0.1:50021 で起動していること
#   docker run -d -p 127.0.0.1:50021:50021 voicevox/voicevox_engine:cpu-latest
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build out

[ -d node_modules ] || npm install --no-audit --no-fund
python3 src/tts.py            # ナレーション（四国めたん）→ build/narration.wav, build/timeline.json
python3 src/bgm.py            # BGM → build/bgm.wav
if [ "${1:-}" != "--audio-only" ]; then
  node src/render.mjs         # 映像のコマ → build/frames/
fi

# ナレーションが鳴っている間は BGM を自動で下げ（ダッキング）、全体を -14 LUFS にそろえる
ffmpeg -hide_banner -loglevel error -y -i build/narration.wav -i build/bgm.wav -filter_complex "
  [0:a]aformat=channel_layouts=stereo,asplit=2[v][sc];
  [1:a]volume=0.30[b];
  [b][sc]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350[bd];
  [v][bd]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]" \
  -map "[a]" build/mix.wav

ffmpeg -hide_banner -loglevel error -y -framerate 30 -i build/frames/f%05d.jpg -i build/mix.wav \
  -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -profile:v high -r 30 \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest out/semakimon-ranking-shorts.mp4
echo "done: out/semakimon-ranking-shorts.mp4"
