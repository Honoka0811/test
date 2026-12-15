#!/usr/bin/env bash
# VOICEVOX CORE 一式(Python ラッパー / ONNX Runtime / 音声モデル 0.vvm = 四国めたん ほか / Open JTalk 辞書)を取得する
# 使い方: ./setup_voicevox.sh [展開先(既定 ~/vv)]
set -euo pipefail
DEST="${1:-$HOME/vv}"
mkdir -p "$DEST/ort" "$DEST/vvms" "$DEST/dl"
cd "$DEST/dl"
get() { [ -s "$2" ] || curl -fL --retry 3 -o "$2" "$1"; }
get https://github.com/VOICEVOX/voicevox_core/releases/download/0.16.0/voicevox_core-0.16.0-cp310-abi3-manylinux_2_34_x86_64.whl voicevox_core-0.16.0-cp310-abi3-manylinux_2_34_x86_64.whl
get https://github.com/VOICEVOX/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.17.3/voicevox_onnxruntime-linux-x64-1.17.3.tgz ort.tgz
get https://github.com/VOICEVOX/voicevox_vvm/releases/download/0.16.0/0.vvm 0.vvm
get https://github.com/r9y9/open_jtalk/releases/download/v1.11.1/open_jtalk_dic_utf_8-1.11.tar.gz dict.tar.gz
pip install -q voicevox_core-0.16.0-cp310-abi3-manylinux_2_34_x86_64.whl
tar xzf ort.tgz -C "$DEST/ort"
tar xzf dict.tar.gz -C "$DEST"
cp 0.vvm "$DEST/vvms/"
echo "VOICEVOX ready in $DEST"
