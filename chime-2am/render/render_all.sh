#!/usr/bin/env bash
# Render every 3D plate the film needs (corridor states, the far figure's head lift, every genkan frame).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 render/states.py
node tools/glrender.js --frag render/corridor.frag --states output/jobs/corridor.json --out output/plates/corridor --size 940 --spp 12
node tools/glrender.js --frag render/corridor.frag --states output/jobs/head.json --out output/plates/head --size 940 --spp 12 --rect 380,385,180,230
node tools/glrender.js --frag render/interior.frag --states output/jobs/interior.json --out output/plates/interior --size 540 --height 960 --spp 5
