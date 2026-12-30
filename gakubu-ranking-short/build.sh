#!/usr/bin/env bash
# ショート動画を一括生成する: 依存物の取得 → 音声合成 → フレーム描画 → mp4 書き出し
# 必要なもの: python3, node + playwright(chromium), ffmpeg
set -euo pipefail
cd "$(dirname "$0")"
VV=.cache/vv; FONTS=.cache/fonts
mkdir -p "$VV" "$FONTS" build

# --- VOICEVOX コア一式(初回のみ) ※利用時は VOICEVOX / ずんだもんの利用規約に従うこと
dl() { [ -s "$2" ] || curl -fsSL --retry 3 -o "$2" "$1"; }
dl https://github.com/VOICEVOX/voicevox_core/releases/download/0.16.3/voicevox_core-0.16.3-cp310-abi3-manylinux_2_34_x86_64.whl "$VV/voicevox_core-0.16.3-cp310-abi3-manylinux_2_34_x86_64.whl"
dl https://github.com/VOICEVOX/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.17.3/voicevox_onnxruntime-linux-x64-1.17.3.tgz "$VV/ort.tgz"
dl https://github.com/r9y9/open_jtalk/releases/download/v1.11.1/open_jtalk_dic_utf_8-1.11.tar.gz "$VV/dict.tgz"
dl https://github.com/VOICEVOX/voicevox_vvm/releases/download/0.16.3/0.vvm "$VV/0.vvm"
[ -d "$VV/voicevox_onnxruntime-linux-x64-1.17.3" ] || tar xzf "$VV/ort.tgz" -C "$VV"
[ -d "$VV/open_jtalk_dic_utf_8-1.11" ] || tar xzf "$VV/dict.tgz" -C "$VV"
if [ ! -x "$VV/venv/bin/python" ]; then
  python3 -m venv "$VV/venv"
  "$VV/venv/bin/python" -m pip -q install "$VV"/voicevox_core-*.whl numpy scipy
fi
# --- フォント (M PLUS Rounded 1c / SIL OFL)
dl https://fonts.gstatic.com/s/mplusrounded1c/v22/VdGBAYIAV6gnpUpoWwNkYvrugw9RuM0m4psK.ttf "$FONTS/MPLUSRounded1c-ExtraBold.ttf"
dl https://fonts.gstatic.com/s/mplusrounded1c/v22/VdGBAYIAV6gnpUpoWwNkYvrugw9RuM0C45sK.ttf "$FONTS/MPLUSRounded1c-Black.ttf"

"$VV/venv/bin/python" make_audio.py      # build/audio.wav, build/timeline.json
node render.js                            # build/frames/*.jpg
ffmpeg -v error -y -framerate 30 -i build/frames/%05d.jpg -i build/audio.wav \
  -af "volume=5.5dB,alimiter=limit=0.8:level=false" \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest gakubu_ranking_short.mp4
rm -rf build/frames
echo "done: gakubu_ranking_short.mp4"
