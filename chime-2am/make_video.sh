#!/usr/bin/env bash
# 深夜2時のチャイム: build the whole film from code, in order.
#   ./make_video.sh           sound -> 3D plates -> face sprites -> compositing and encode -> checks -> upload/
#   ./make_video.sh --quick   reuse the 3D plates and face sprites if they are already rendered (the slow steps)
set -euo pipefail
cd "$(dirname "$0")"
QUICK=0
[ "${1:-}" = "--quick" ] && QUICK=1

python3 audio/build_audio.py                                   # output/audio.wav and timeline.json (the rattle times)
if [ "$QUICK" = 0 ] || [ ! -f output/plates/interior/I467.f32 ]; then
  ./render/render_all.sh                                       # corridor states, head lift, every genkan frame (WebGL2, headless Chromium)
fi
if [ "$QUICK" = 0 ] || [ ! -f face/frames/anim_23.png ]; then
  NPROC=4 ./face/make.sh                                       # the 24 face sprites
fi
python3 compose.py --workers 4                                 # output/video.mp4, then output/chime_2am.mp4 with sound
python3 tools/flash_check.py output/chime_2am.mp4              # photosensitivity (fails the build if it does not pass)
python3 tools/audio_check.py output/chime_2am.mp4
mkdir -p upload
cp output/chime_2am.mp4 upload/chime_2am.mp4
echo "upload/chime_2am.mp4"
