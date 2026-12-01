# Repository Guidelines

## Project Structure

- `db/` contains Python builders for the copper, corn, gold, oil (WTI), wheat, and coffee weekly Parquet datasets. Each builder keeps exactly the variables in the answer sheet's `<탭> 요인 빈도` tab (col_name frequency ≥ Q3). Every exogenous column gets a `<col>__is_release` flag (a DB observation fell in that week). It also holds the generated datasets and the `answer.xlsx` reference workbook.
- `experiment/` contains the rolling-window CLI in `run.py`, shared preprocessing and evaluation in `pipeline.py`, and the Tigramite methods in `methods.py`. Study YAMLs define defaults and named arms in `studies/`. `S01_baseline` maps E01–E08 and `S02_recency` maps the five E09 configurations.
- `docs/` contains commodity issue notes, release-date evidence, feature-audit notebooks, and the scripts supporting those audits. The six-tab answer audit lives in `docs/is_feature_causal/final_audit/`.

## Build and Run

- `uv run db/build_copper_parquet.py /tmp/copper-check.parquet` rebuilds a copper dataset against the local `commodity` PostgreSQL database. Use an explicit output path when validating a change.
- Run `TIGRAMITE_PATH=/path/to/tigramite uv run --with six experiment/run.py experiment/studies/S01_baseline.yaml` from the repository root. The Tigramite fork imports `six`. Use `--arm E01 --limit-windows 2` for a smoke run and `--force` to recompute selected windows. Add a named arm to a study YAML for an ablation, changing the intended setting.
- Set `commodity: copper`, `commodities: [copper, oil]`, or `commodities: all` in study defaults or an arm. An arm's commodity setting overrides the defaults. Use `--commodity oil`, `--commodity copper,oil`, or `--commodity all` to override the YAML selection for every selected arm. The legacy copper profile uses its historical snapshot for copper. Other commodities expanded from that profile and commodities added by the CLI use the current workbook, its factor-frequency tab, and the matching Parquet. To use the current copper inputs, set `input_profile: workbook` and `snapshot: null` in the study.
- Arms write resolved settings, status, metrics, graph arrays, and edge and evaluation CSVs under `experiment/runs/<study>/<commodity>/<arm>/`, with `smoke/<limit_windows>/` appended for smoke runs. Recency comparisons use `experiment/runs/<study>/<commodity>/comparison/` with the same smoke suffix. The SQLite checkpoint resumes pending fits, and `experiment/results.csv` records the latest summary for each study, arm, commodity, and window limit.
- `python -m compileall -q db` checks builder syntax. See the `final_audit/audit.py` docstring for the full data-audit command and its saved-snapshot option. The live audit requires authenticated Google Sheets access and the local database.

## Coding and Validation

Use four spaces for Python indentation, `snake_case` for functions and variables, and uppercase names for constants. Follow the existing `build_<commodity>_parquet.py` and experiment study YAML patterns. Keep source-series identifiers exact and preserve the Sunday week key and the pairing of `__release_actual` with its `__is_release` flag.

Validate data changes by rebuilding the affected commodity and checking schema, date coverage, release flags, and return alignment. After any answer-sheet edit, run `uv run docs/is_feature_causal/check_direction.py <commodity>`: every notebook edge row must agree with its `direction_semantics.csv` expectation (100%). The checker reads release weeks from those flags and rejects a release older than one publication cycle as missing data. Backfill a genuine gap only in an existing `value` series, and log each value with its source in `docs/is_feature_causal/db_backfill_r23.csv`. Regenerate that table with `direction_semantics.py` when new (variable, 요인) pairs appear. For experiment changes, run `python -m compileall -q experiment` and the affected study arm. Check the resolved settings, input hashes, and successful, untestable, and failed window counts. The repository uses these checks in place of a configured automated test suite.

## Commits and Pull Requests

Follow history with concise scoped subjects such as `fix(copper): align weekly release dates` or `docs(corn): record audit findings`. Describe the affected commodity, changed inputs or methodology, and validation results. Link relevant issue notes and include before-and-after counts or metrics for data and experiment changes.
