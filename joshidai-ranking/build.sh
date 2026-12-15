#!/usr/bin/env bash
# 一括ビルド: ナレーション合成 → フレーム撮影 → BGM/効果音ミックス → アップロード用書き出し
set -euo pipefail
cd "$(dirname "$0")"
python3 narrate.py
node capture.js
node capture.js --thumb output/thumbnail.png
python3 mix.py
./export_upload.sh
