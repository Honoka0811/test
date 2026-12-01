#!/usr/bin/env bash
# VOICEVOX CORE(ナレーション合成)一式を $VV_HOME(既定 /home/user/vv)に取得する
set -euo pipefail
VV_HOME="${VV_HOME:-/home/user/vv}"
mkdir -p "$VV_HOME/ort" "$VV_HOME/vvms" "$VV_HOME/dict"
cd "$VV_HOME"
dl() { [ -s "$2" ] || curl -fsSL --retry 4 -o "$2" "$1"; }
dl https://github.com/VOICEVOX/voicevox_core/releases/download/0.17.1/voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl
dl https://github.com/VOICEVOX/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.17.3/voicevox_onnxruntime-linux-x64-1.17.3.tgz ort.tgz
dl https://github.com/VOICEVOX/voicevox_vvm/releases/download/0.17.1/15.vvm vvms/15.vvm
dl https://github.com/r9y9/open_jtalk/releases/download/v1.11.1/open_jtalk_dic_utf_8-1.11.tar.gz dict.tgz
tar xzf ort.tgz -C ort
tar xzf dict.tgz -C dict
pip install -q numpy ./voicevox_core-0.17.1-cp310-abi3-manylinux_2_34_x86_64.whl
echo "VOICEVOX ready in $VV_HOME"
