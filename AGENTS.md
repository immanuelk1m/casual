# Repository Guidelines

## Project Structure

- `db/` contains Python builders for the copper, corn, and gold weekly Parquet datasets. It also holds the generated datasets and the `answer.xlsx` reference workbook.
- `experiment/` contains copper rolling-window notebooks E01–E09, covering PCMCI+, LPCMCI, and recency weighting. Keep each experiment's configuration and generated results identifiable by experiment and input version.
- `docs/` contains commodity issue notes, release-date evidence, feature-audit notebooks, and the scripts supporting those audits. The six-tab answer audit lives in `docs/is_feature_causal/final_audit/`.

## Build and Run

- `uv run db/build_copper_parquet.py /tmp/copper-check.parquet` rebuilds a copper dataset against the local `commodity` PostgreSQL database. Use an explicit output path when validating a change.
- Open the relevant notebook in Jupyter from the repository root and run its cells in order. Confirm that its configured Tigramite fork is available and that its expected columns match the input Parquet schema.
- `python -m compileall -q db` checks builder syntax. See the `final_audit/audit.py` docstring for the full data-audit command and its saved-snapshot option. The live audit requires authenticated Google Sheets access and the local database.

## Coding and Validation

Use four spaces for Python indentation, `snake_case` for functions and variables, and uppercase names for constants. Follow the existing `build_<commodity>_parquet.py` and `E##_Algorithm_setting.ipynb` patterns. Keep source-series identifiers exact and preserve the Sunday week key and the pairing of `__release_actual` with its `__is_release` flag.

Validate data changes by rebuilding the affected commodity and checking schema, date coverage, release flags, and return alignment. For experiment changes, run the affected notebook and record input hashes, settings, and successful or untestable window counts. The repository uses these checks in place of a configured automated test suite.

## Commits and Pull Requests

Follow history with concise scoped subjects such as `fix(copper): align weekly release dates` or `docs(corn): record audit findings`. Describe the affected commodity, changed inputs or methodology, and validation results. Link relevant issue notes and include before-and-after counts or metrics for data and experiment changes.
