#!/bin/bash
# 全フレームを描画(2 プロセス並列)。frames/ に連番 JPEG を出力する
cd "$(dirname "$0")"
node capture.js 0 760 > /tmp/capA.log 2>&1 &
node capture.js 760 1521 > /tmp/capB.log 2>&1 &
wait
node capture.js 1521 1740 > /tmp/capC.log 2>&1
echo "frames: $(ls frames | wc -l)"
