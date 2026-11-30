#!/bin/bash
# usage: run.sh <job id>  → out/<id>.json (이미 있으면 건너뜀)
d=$(cd "$(dirname "$0")" && pwd); j=$1
[ -s "$d/out/$j.json" ] && exit 0
command codex exec -C "$d" -s read-only --skip-git-repo-check --ephemeral \
  -c model_reasoning_effort='"medium"' --output-schema "$d/schema.json" \
  -o "$d/out/$j.json" - < "$d/batches/$j.txt" > "$d/logs/$j.log" 2>&1
