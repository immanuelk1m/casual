#!/bin/bash
# usage: run1.sh b000  → out/b000.json (이미 있으면 건너뜀)
b=$1; d=$(cd "$(dirname "$0")" && pwd)
[ -s "$d/out/$b.json" ] && exit 0
command codex exec -C "$d" -s read-only --skip-git-repo-check --ephemeral \
  -c model_reasoning_effort='"medium"' --output-schema "$d/schema.json" \
  -o "$d/out/$b.json" - < "$d/batches/$b.txt" > "$d/logs/$b.log" 2>&1
