#!/usr/bin/env bash
# 動画を最初から作り直す: ナレーション合成 → フレーム撮影 → BGM ミックス
set -euo pipefail
cd "$(dirname "$0")"
python3 narrate.py     # output/narration.wav, timeline.js, output/subtitles_ja.srt
node capture.js        # output/3dnand_process_silent.mp4
python3 mix.py         # output/3dnand_process_short.mp4 (-14 LUFS)
