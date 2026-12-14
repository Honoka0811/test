#!/usr/bin/env bash
# 画面の文字に使う Noto Sans JP(SIL Open Font License 1.1)を fonts/ に取得する
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p fonts
css=$(curl -fsS "https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@500;700;900")
for pair in 500:Medium 700:Bold 900:Black; do
  w=${pair%%:*}; name=${pair##*:}
  url=$(echo "$css" | awk -v w="$w" '$0 ~ "font-weight: " w {f=1} f && /src:/ {match($0, /https:[^)]+/); print substr($0, RSTART, RLENGTH); exit}')
  curl -fsS -o "fonts/NotoSansJP-$name.ttf" "$url"
  echo "fonts/NotoSansJP-$name.ttf"
done
