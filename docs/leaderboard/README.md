---
title: Commodity Causal Leaderboard
emoji: 📊
colorFrom: yellow
colorTo: gray
sdk: static
app_file: index.html
---

# Commodity Causal Leaderboard

A Korean-language research leaderboard for weekly commodity driver detection. All 14 methods use the same 196 evaluation weeks from 2023-01-01 through 2026-09-27, the same source data and truth snapshots, and the same scorer. E01–E09 retain their 78-week windows and omit explanatory variables with missing or constant values from each fit. Ground-truth edges for those variables remain in the recall denominator. The table ranks all methods within the selected commodity and retains those ranks when an experiment group is selected.

From the repository root, preview with `python3 -m http.server 8765 --bind 127.0.0.1 --directory docs/leaderboard`.
Open http://127.0.0.1:8765/.

Run the E01–E09 variants with `TIGRAMITE_PATH=/path/to/tigramite uv run --with six experiment/run.py experiment/studies/S05_common_196_window_filter.yaml`. The earlier complete-case runs are available under `experiment/runs/S04_common_196/`.

To refresh the published snapshot, run `python3 docs/leaderboard/export_snapshot.py --common-runs experiment/runs/S05_common_196_window_filter --model-journal <journal.json> --as-of <ISO-timestamp-with-timezone>`. Supply a journal from the shared 196-week benchmark. The current snapshot uses `MLEvolve/runs/20261202_115924_commoditycausal/logs/journal.json`. The export checks metrics against their counts and writes the JSON and both ranked CSVs together.

Generate the weekly node comparison data with `uv run docs/leaderboard/export_node_details.py`. It writes `data/nodes/{commodity}.json` after checking the workbook hash and ground truth against every experiment and reconciling all 70 commodity/experiment counts with the published leaderboard. The model submission is selected by the published model ID, so subsequent MLEvolve search results do not change this snapshot. Each file contains canonical node names, ordered experiment IDs, and 196 weekly records. Node indices in `truth` identify labeled nodes; `selected` aligns with the experiment IDs and contains selected node indices, or `null` when a window has no result. Weeks without truth labels remain available to inspect and contribute no selected pairs to the precision denominator.

To publish, set `HF_TOKEN` to a current organization write token in your shell and set `LEADERBOARD_SPACE=ComdtyCasualX/commodity-causal-leaderboard`. Upload the Space files with:

```sh
hf upload "$LEADERBOARD_SPACE" docs/leaderboard . --type space \
  --include README.md --include index.html --include styles.css --include app.js --include 'data/*' --include 'data/nodes/*'
```
