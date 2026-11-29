#!/bin/bash
# usage: run.sh <job dir> <batch>  → <job>/out/<batch>.json (있으면 건너뜀)
d=$(cd "$1" && pwd); b=$2
[ -s "$d/out/$b.json" ] && exit 0
command codex exec -C "$d" -s read-only --skip-git-repo-check --ephemeral \
  -c model_reasoning_effort='"medium"' --output-schema "$d/schema.json" \
  -o "$d/out/$b.json" - < "$d/batches/$b.txt" > "$d/logs/$b.log" 2>&1
