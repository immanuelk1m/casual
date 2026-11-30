#!/bin/bash
d=$(cd "$(dirname "$0")" && pwd); j=$1
[ -s "$d/out/$j.json" ] && exit 0
command codex exec -C "$d" -s read-only --skip-git-repo-check --ephemeral \
  -c model_reasoning_effort='"high"' --output-schema "$d/schema.json" \
  -o "$d/out/$j.json" - < "$d/jobs/$j.txt" > "$d/logs/$j.log" 2>&1
