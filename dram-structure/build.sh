#!/usr/bin/env bash
# 動画を最初から作り直す。事前に VOICEVOX エンジンを起動しておくこと(README 参照)
set -euo pipefail
cd "$(dirname "$0")"
[ -f fonts/NotoSansJP-Black.ttf ] || ./fetch_fonts.sh
[ -d node_modules/three ] || npm install --no-audit --no-fund   # 3D 描画ライブラリ(three.js)
python3 narrate.py                              # 音声合成 → narration.wav / timeline.js / 字幕SRT
node capture.js                                 # 映像 → output/dram_structure_silent.mp4
python3 mix.py                                  # BGM とミックス → output/dram_structure_short.mp4
node capture.js --thumb output/thumbnail.jpg    # サムネイル(縦と横)
