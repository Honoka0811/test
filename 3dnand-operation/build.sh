#!/bin/bash
# 「3D NAND の動作」動画を最初から作り直す。共有スクリプトは ../3dnand-process にある。
set -euo pipefail
cd "$(dirname "$0")"
P=../3dnand-process
python3 narrate.py
RENDER_HTML=render.html node $P/capture.js output/3dnand_operation_silent.mp4
VIDEO_OUT="$PWD/output" python3 $P/mix.py output/3dnand_operation_silent.mp4 output/3dnand_operation_short.mp4
