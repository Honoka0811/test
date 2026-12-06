#!/bin/sh
# Regenerate all 24 frames deterministically (fixed seeds, no network, no external files).
# Optional: SCALE=0.5 for a fast preview, NPROC=n worker processes (default 3).
cd "$(dirname "$0")" && exec python3 render.py "${SCALE:-1.0}"
