# Experiment Directory Guidelines

This directory holds the rolling-window causal discovery experiment framework. All new experiments, arms, and ablation studies MUST use the YAML + CLI workflow below rather than standalone scripts or notebooks.

## Folder Structure

```text
experiment/
├── AGENTS.md           # This file: rules for running and extending experiments
├── run.py              # Single CLI entrypoint (config resolution, execution, results.csv upsert)
├── pipeline.py         # Shared data loading, answer validation, preprocessing, rolling runner, evaluation
├── methods.py          # Registered causal discovery methods and CI tests (PCMCI+, LPCMCI, HAC recency)
├── results.csv         # [Git-tracked] Canonical summary table across studies, arms, and commodities
├── studies/            # [Git-tracked] One YAML per study (defaults + arms list)
│   ├── S01_baseline.yaml
│   └── S02_recency.yaml
└── runs/               # [Git-ignored] Raw outputs, SQLite checkpoints, graphs, and evaluation CSVs
    └── <study>/<commodity>/<arm>/
        ├── resolved_config.yaml
        ├── metrics.json
        ├── checkpoint.sqlite
        ├── graphs.npz
        └── *.csv
```

## Rules for Adding Studies, Arms, and Ablations

1. **No ad-hoc notebooks or duplicated runners**:
   - Do not create `.ipynb` files or copy `run.py`/`pipeline.py` per experiment.
   - Express parameter sweeps and ablations in `studies/S{NN}_{topic}.yaml`.
   - Only edit `methods.py` (registering a new method or CI test) or `pipeline.py` when a new algorithmic capability is needed, and keep existing arms numerically reproducible.

2. **Study & Arm Naming**:
   - Study files: `studies/S{NN}_{short_topic}.yaml` with matching `study: S{NN}_{short_topic}` (alphanumeric, `_`, `.`, `-` only).
   - Arm names: concise and descriptive of the change from `defaults` (e.g., `hac_h26`, `tau2_blockB`, `window_52`).
   - **One-change ablation rule**: Put shared settings in `defaults` and change only the target factor(s) in each arm so ablations stay comparable.
   - Keep `S01_baseline.yaml` and `S02_recency.yaml` historical copper snapshots intact as reference baselines. For new current-workbook studies, set `input_profile: workbook` and `snapshot: null`.

3. **Multi-Commodity Configuration**:
   - Supported commodities are defined in `pipeline.COMMODITY_SHEETS` (`copper`, `corn`, `gold`, `oil`, `wheat`, `coffee`).
   - Specify either `commodity: copper` or `commodities: [copper, oil, gold]` or `commodities: all` in `defaults` or per arm (never both keys in the same mapping; an arm's setting overrides `defaults`).
   - CLI override `--commodity` accepts a single name, a comma-separated list (`--commodity copper,oil`), or `all`.

4. **Output Layout & `results.csv` Hygiene**:
   - All run artifacts live under `experiment/runs/<study>/<commodity>/<arm>/` (smoke runs under `.../smoke/<limit_windows>/`).
   - Recency comparison tables live under `experiment/runs/<study>/<commodity>/comparison/` (with `smoke/<limit_windows>/` for smoke runs).
   - `results.csv` is keyed by `(study, arm, commodity, limit_windows)`. Read `results.csv` and the target study YAML first before proposing follow-up ablations.
   - **Keep `results.csv` clean before committing**: remove temporary `smoke` rows (`limit_windows` non-empty) unless explicitly requested, keeping only verified `complete` runs.

## Running and Validating

Run from the repository root with `TIGRAMITE_PATH` pointing to the Tigramite fork (which imports `six`):

```bash
# Syntax check after any code change
python3 -m compileall -q experiment

# Fast smoke test on 2 windows
TIGRAMITE_PATH=/path/to/tigramite uv run --with six experiment/run.py \
  experiment/studies/S01_baseline.yaml --arm E01 --limit-windows 2

# Full study run (skips already-completed arms unless --force is passed)
TIGRAMITE_PATH=/path/to/tigramite uv run --with six experiment/run.py \
  experiment/studies/S02_recency.yaml

# Multi-commodity override
TIGRAMITE_PATH=/path/to/tigramite uv run --with six experiment/run.py \
  experiment/studies/S02_recency.yaml --commodity copper,oil
```

Before concluding any experiment task, verify:
- `python3 -m compileall -q experiment` exits 0.
- `resolved_config.yaml`, input hashes, and `n_success_windows` / `n_untestable_windows` / `n_failed_windows` in `metrics.json` and `results.csv` are sensible (`n_failed_windows == 0`).
- No untracked scratch files or legacy notebooks are left in `experiment/`.
