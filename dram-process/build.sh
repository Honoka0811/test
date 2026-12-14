#!/usr/bin/env bash
# 動画を最初から作り直す。事前に VOICEVOX エンジンを起動しておくこと(README 参照)
set -euo pipefail
cd "$(dirname "$0")"
[ -f fonts/NotoSansJP-Black.ttf ] || ./fetch_fonts.sh
python3 narrate.py                              # 音声合成 → narration.wav / timeline.js / 字幕SRT
node capture.js                                 # 映像 → output/dram_process_silent.mp4
python3 mix.py                                  # BGM とミックス → output/dram_process_short.mp4
node capture.js --thumb output/thumbnail.jpg    # サムネイル
