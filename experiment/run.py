# /// script
# dependencies = ["numpy", "pandas", "pyarrow", "openpyxl", "pyyaml", "joblib", "scipy", "statsmodels", "numba"]
# ///
"""Run a YAML study and write resumable weekly graph and evaluation results."""

import argparse
import csv
import fcntl
import importlib.metadata
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

# Match the notebook standardization and keep worker BLAS threads bounded.
for variable in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ[variable] = "1"

import numpy as np
import pandas as pd
import yaml

if __package__:
    from . import methods, pipeline
else:
    import methods
    import pipeline

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
SUMMARY_COLUMNS = (
    "study",
    "arm",
    "commodity",
    "git_sha",
    "input_parquet_sha256",
    "answer_sha256",
    "model_input_sha256",
    "tigramite_commit",
    "limit_windows",
    "n_success_windows",
    "n_untestable_windows",
    "n_failed_windows",
    "n_planned_windows",
    "truth_pairs",
    "adjacency_recall",
    "adjacency_precision",
    "directed_recall",
    "baseline_hit_at_3",
    "impact_hit_at_3",
    "episodes_detected",
    "episodes_first_two",
    "status",
    "timestamp",
)
SUMMARY_KEY = ("study", "arm", "commodity", "limit_windows")
DEFAULT_FORK = "/home/t-lab01/tigramite"
DEFAULTS = {
    "commodity": "copper",
    "input_profile": "workbook",
    "evaluation": "baseline",
    "method": "pcmci_plus",
    "ci_test": "analytic",
    "window": 78,
    "window_variable_filter": False,
    "tau_max": 1,
    "alpha": 0.05,
    "block_b_self_lags": False,
    "jobs": 6,
    "hac_lag": 4,
    "half_life": None,
    "max_p_global": None,
    "snapshot": None,
    "simulations": False,
}
OPTIONAL_KEYS = {"parquet", "answer", "tigramite_path", "eval_start", "eval_end", "scoring"}
LIBRARIES = (
    "numpy",
    "pandas",
    "scipy",
    "pyarrow",
    "openpyxl",
    "joblib",
    "statsmodels",
    "numba",
)


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def validate_name(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]*", value
    ):
        raise ValueError(f"Invalid study or arm name: {value!r}")


def validate_config(config):
    for key in ("window", "tau_max", "jobs"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    if config["window"] <= 2 * config["tau_max"] + 2:
        raise ValueError("window must leave at least three samples after lag alignment")
    if config["method"] not in methods.METHODS:
        raise ValueError(f"Unknown method: {config['method']}")
    if config["evaluation"] not in {"baseline", "recency"}:
        raise ValueError(f"Unknown evaluation: {config['evaluation']}")
    if config.get("scoring") not in {None, "episodes"}:
        raise ValueError("scoring must be episodes or omitted")
    start, end = (config.get(key) for key in ("eval_start", "eval_end"))
    if start is not None or end is not None:
        if start is None or end is None:
            raise ValueError("eval_start and eval_end must be set together")
        start, end = pd.Timestamp(start), pd.Timestamp(end)
        if pd.isna(start) or pd.isna(end) or start > end or any(
            day.day_of_week != 6 or day != day.normalize() or day.tz is not None
            for day in (start, end)
        ):
            raise ValueError("Evaluation bounds must be ordered Sunday dates")
    if config["ci_test"] not in {"analytic", "hac"}:
        raise ValueError(f"Unknown ci_test: {config['ci_test']}")
    if config["ci_test"] == "hac" and config["method"] != "pcmci_plus":
        raise ValueError("E09 HAC requires pcmci_plus")
    if not 0 < config["alpha"] < 1:
        raise ValueError("alpha must be between zero and one")
    for key in ("block_b_self_lags", "simulations", "window_variable_filter"):
        if type(config[key]) is not bool:
            raise ValueError(f"{key} must be a boolean")
    if type(config["hac_lag"]) is not int or config["hac_lag"] < 0:
        raise ValueError("hac_lag must be a nonnegative integer")
    half_life = config["half_life"]
    if half_life is not None and (not np.isfinite(half_life) or half_life <= 0):
        raise ValueError("half_life must be positive or null")
    max_p_global = config["max_p_global"]
    if max_p_global is not None and (type(max_p_global) is not int or max_p_global < 1):
        raise ValueError("max_p_global must be a positive integer or null")


def parse_commodities(value):
    if value == "all":
        return list(pipeline.COMMODITY_SHEETS)
    if not isinstance(value, list) or not value:
        raise ValueError("commodities must be a nonempty list or 'all'")
    seen = set()
    for name in value:
        if not isinstance(name, str) or name not in pipeline.COMMODITY_SHEETS:
            raise ValueError(f"Unknown commodity: {name!r}")
        if name in seen:
            raise ValueError(f"Duplicate commodity: {name!r}")
        seen.add(name)
    return value


def configured_commodities(settings):
    if "commodities" in settings:
        if "commodity" in settings:
            raise ValueError(
                "Specify either commodity or commodities in the same mapping"
            )
        return parse_commodities(settings["commodities"])
    if "commodity" in settings:
        return parse_commodities([settings["commodity"]])
    return None


def read_study(path, selection, commodity):
    with path.open() as stream:
        document = yaml.safe_load(stream)
    study = document["study"]
    validate_name(study)
    defaults = document.get("defaults", {})
    default_commodities = configured_commodities(defaults) or [DEFAULTS["commodity"]]
    override = None
    if commodity is not None:
        commodity = commodity.strip()
        override = parse_commodities(
            "all"
            if commodity == "all"
            else [name.strip() for name in commodity.split(",")]
        )
    arms = {}
    for arm in document["arms"]:
        name = arm["name"]
        validate_name(name)
        if name in arms:
            raise ValueError(f"Duplicate arm: {name}")
        merged = {**defaults, **arm}
        unknown = merged.keys() - DEFAULTS.keys() - OPTIONAL_KEYS - {"name", "commodities"}
        if unknown:
            raise ValueError(f"Unknown settings for {name}: {sorted(unknown)}")
        configured = configured_commodities(arm) or default_commodities
        merged.pop("commodities", None)
        arms[name] = []
        for target in override or configured:
            config = {**DEFAULTS, **merged, "commodity": target}
            if target not in configured or (
                config["input_profile"] == "legacy_copper" and target != "copper"
            ):
                config["input_profile"] = "workbook"
                config["snapshot"] = None
                config.pop("parquet", None)
                config.pop("answer", None)
            validate_config(config)
            arms[name].append(config)
    if not arms or (selection and selection not in arms):
        raise ValueError(
            f"Unknown or empty arm selection: {selection!r}. Available: {', '.join(arms)}"
        )
    if selection is not None:
        return study, arms[selection]
    return study, [config for configs in arms.values() for config in configs]


@contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


@contextmanager
def atomic_output(path):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        draft = Path(stream.name)
    try:
        yield draft
        draft.replace(path)
    finally:
        draft.unlink(missing_ok=True)


def write_text(path, content):
    with atomic_output(path) as draft:
        draft.write_text(content, encoding="utf-8")


def write_table(path, frame):
    with atomic_output(path) as draft:
        frame.to_csv(draft, index=False)


def upsert_summary(summary):
    path = BASE / "results.csv"
    with locked(BASE / "runs" / ".results.lock"):
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        key = tuple(str(summary.get(name) or "") for name in SUMMARY_KEY)
        rows = [row for row in rows if tuple(row[name] for name in SUMMARY_KEY) != key]
        rows.append(summary)
        rows.sort(
            key=lambda row: tuple(str(row.get(name) or "") for name in SUMMARY_KEY)
        )
        with (
            atomic_output(path) as draft,
            draft.open("w", newline="", encoding="utf-8") as stream,
        ):
            writer = csv.DictWriter(stream, SUMMARY_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def evaluate(data, config, dates, tables):
    truth = data.truth.loc[data.truth.date.isin(dates)]
    if config["evaluation"] == "baseline" and config.get("scoring") != "episodes":
        output = pipeline.evaluate_baseline(
            truth,
            dates,
            data.frequencies,
            data.target_audit,
            tables["windows"],
            tables["edges"],
            tables["scores"],
        )
        return output, output["evaluation"].query("cohort == 'available'").iloc[0]
    output = pipeline.evaluate_episodes(
        data.truth,
        dates,
        data.frequencies,
        pd.DataFrame({"configuration": [config["name"]]}),
        tables["windows"],
        tables["edges"],
    )
    return output, output["metrics"].query("cohort == 'full'").iloc[0]


def run_arm(study, config, data, provenance, args, git_sha, versions, code_hashes):
    name = config["name"]
    dates = data.dates
    if "eval_start" in config:
        start, end = (pd.Timestamp(config[key]) for key in ("eval_start", "eval_end"))
        requested = pd.date_range(start, end, freq="W-SUN")
        dates = dates[(dates >= start) & (dates <= end)]
        if not dates.equals(requested):
            raise ValueError(f"{config['commodity']}/{name} does not cover the requested Sundays")
    dates = dates[: args.limit_windows]
    config = {
        **config,
        "tigramite_path": provenance["path"],
        "jobs": min(os.cpu_count() or 1, config["jobs"], len(dates)),
    }
    arm_dir = BASE / "runs" / study / config["commodity"] / name
    output = (
        arm_dir
        if args.limit_windows is None
        else arm_dir / "smoke" / str(args.limit_windows)
    )
    output.mkdir(parents=True, exist_ok=True)
    resolved = {
        **config,
        **data.source_hashes,
        "study": study,
        "git_sha": git_sha,
        "tigramite": provenance,
        "library_versions": versions,
        "code_sha256": code_hashes,
        "variables": list(data.frame),
        "transformations": data.transformations,
        "frequencies": data.frequencies,
        "release_flags": data.release_flags,
        "b_variables": sorted(data.b_vars),
        "answer_counts": data.answer_counts,
        "answer_aliases": data.answer_aliases,
        "limit_windows": args.limit_windows,
        "first_week": str(dates[0].date()),
        "last_week": str(dates[-1].date()),
        "n_planned_windows": len(dates),
        "parquet": config.get("parquet", f"db/{config['commodity']}.parquet"),
        "answer": config.get("answer", "db/answer.xlsx"),
    }
    fit_settings = (
        "method",
        "ci_test",
        "window",
        "window_variable_filter",
        "tau_max",
        "alpha",
        "block_b_self_lags",
        "half_life",
        "hac_lag",
        "evaluation",
        "max_p_global",
    )
    fit_signature = {
        **{key: config[key] for key in fit_settings},
        "frame": data.source_hashes["model_input_sha256"],
        "b_variables": resolved["b_variables"],
        "tigramite": provenance,
        "library_versions": versions,
        "code_sha256": code_hashes["methods.py"],
    }
    fit_fingerprint = pipeline.sha256(
        json.dumps(fit_signature, sort_keys=True).encode()
    )
    resolved["fit_fingerprint"] = fit_fingerprint
    stable_settings = {
        key: value for key, value in resolved.items() if key not in {"jobs", "git_sha"}
    }
    run_fingerprint = pipeline.sha256(
        json.dumps(stable_settings, sort_keys=True).encode()
    )
    metrics_path = output / "metrics.json"
    with locked(arm_dir / ".lock"):
        if metrics_path.exists() and not args.force:
            metrics = json.loads(metrics_path.read_text())
            if metrics["run_fingerprint"] == run_fingerprint and metrics["status"] in {
                "complete",
                "smoke",
            }:
                upsert_summary(
                    {column: metrics.get(column) for column in SUMMARY_COLUMNS}
                )
                print(
                    f"{study}/{config['commodity']}/{name} skipped ({metrics['status']})",
                    flush=True,
                )
                return output, metrics
        metrics_path.unlink(missing_ok=True)
        write_text(
            output / "resolved_config.yaml",
            yaml.safe_dump(resolved, allow_unicode=True, sort_keys=False),
        )
        checks = methods.validate_numerics() if config["ci_test"] == "hac" else None
        fits = pipeline.run_windows(
            data,
            config,
            dates,
            arm_dir / "cache" / "checkpoint.sqlite",
            fit_fingerprint,
            args.force,
        )
        arrays, tables = pipeline.graph_tables(data, config, fits)
        evaluation, key_metrics = evaluate(data, config, dates, tables)
        if config["evaluation"] == "baseline" and config.get("scoring") != "episodes":
            tables["preprocessing"] = pipeline.preprocessing_audit(data)
            impacts = tables["impact_detail"]
            by_frequency = (
                impacts.assign(frequency=impacts.variable.map(data.frequencies))
                .groupby(["experiment", "frequency"])[["z_score", "impact_score"]]
                .agg(["count", "median", "min", "max"])
                .reset_index()
            )
            by_frequency.columns = [
                "_".join(filter(None, parts)) for parts in by_frequency.columns
            ]
            tables["freq_scores"] = by_frequency
        if checks is not None:
            tables["numerical_checks"] = checks
        if config["simulations"]:
            tables.update(methods.run_simulations(n_jobs=config["jobs"]))
        tables["ground_truth"] = data.truth.loc[data.truth.date.isin(dates)]
        tables["target_audit"] = data.target_audit.loc[dates].reset_index(names="date")
        for table, frame in {**tables, **evaluation}.items():
            write_table(output / f"{table}.csv", frame)
        with atomic_output(output / "graphs.npz") as draft, draft.open("wb") as stream:
            np.savez_compressed(stream, **arrays)

        counts = tables["windows"].status.value_counts()
        status = (
            "failed"
            if counts.get("failed", 0)
            else ("smoke" if args.limit_windows else "complete")
        )
        metrics = {
            **json.loads(key_metrics.to_json(date_format="iso", double_precision=15)),
            "study": study,
            "arm": name,
            "commodity": config["commodity"],
            "git_sha": git_sha,
            **data.source_hashes,
            "tigramite_commit": provenance["commit"],
            "limit_windows": args.limit_windows,
            "n_success_windows": int(counts.get("ok", 0)),
            "n_untestable_windows": int(counts.get("untestable", 0)),
            "n_failed_windows": int(counts.get("failed", 0)),
            "n_planned_windows": len(dates),
            "baseline_hit_at_3": key_metrics.get("baseline@3_hit_week_rate"),
            "impact_hit_at_3": key_metrics.get("impact@3_hit_week_rate"),
            "status": status,
            "timestamp": datetime.now(UTC).isoformat(),
            "run_fingerprint": run_fingerprint,
        }
        metrics = {
            key: None if pd.isna(value) else value for key, value in metrics.items()
        }
        write_text(metrics_path, json.dumps(metrics, indent=2, allow_nan=False) + "\n")
        upsert_summary({column: metrics.get(column) for column in SUMMARY_COLUMNS})
        print(
            f"{study}/{config['commodity']}/{name} {status}: "
            f"{metrics['n_success_windows']}/{len(dates)} successful",
            flush=True,
        )
        return output, metrics


def compare_recency(study, groups, limit_windows):
    for group in groups.values():
        if len(group) < 2:
            continue
        data, _, first_metrics = group[0]
        dates = data.dates[:limit_windows]
        windows = pd.concat([pd.read_csv(path / "windows.csv") for _, path, _ in group])
        edges = pd.concat([pd.read_csv(path / "edges.csv") for _, path, _ in group])
        configurations = pd.DataFrame(
            {"configuration": [metrics["arm"] for _, _, metrics in group]}
        )
        result = pipeline.evaluate_episodes(
            data.truth, dates, data.frequencies, configurations, windows, edges
        )
        output = BASE / "runs" / study / first_metrics["commodity"] / "comparison"
        if limit_windows:
            output = output / "smoke" / str(limit_windows)
        output.mkdir(parents=True, exist_ok=True)
        with locked(output / ".lock"):
            for name in ("pair_changes", "episode_changes", "episode_delta"):
                write_table(output / f"{name}.csv", result[name])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="Path to a study YAML")
    parser.add_argument("--arm", help="Run a single arm by name")
    parser.add_argument(
        "--commodity",
        metavar="A,B|all",
        help="Override study commodities with a comma-separated list or all",
    )
    parser.add_argument(
        "--force", action="store_true", help="Recompute all selected fits"
    )
    parser.add_argument(
        "--limit-windows",
        type=positive_int,
        help="Smoke test the first N evaluation weeks",
    )
    args = parser.parse_args()

    study, configs = read_study(args.study, args.arm, args.commodity)
    git_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    versions = {name: importlib.metadata.version(name) for name in LIBRARIES}
    code_hashes = {
        name: pipeline.sha256((BASE / name).read_bytes())
        for name in ("run.py", "pipeline.py", "methods.py")
    }
    inputs, forks, comparisons = {}, {}, {}
    failed = False
    for config in configs:
        key = tuple(
            config.get(name)
            for name in (
                "commodity", "input_profile", "snapshot", "parquet", "answer",
                "window_variable_filter",
            )
        )
        if key not in inputs:
            inputs[key] = pipeline.load_inputs(ROOT, config)
        path = config.get("tigramite_path") or os.environ.get(
            "TIGRAMITE_PATH", DEFAULT_FORK
        )
        if path not in forks:
            forks[path] = methods.configure_tigramite(path)
        output, metrics = run_arm(
            study,
            config,
            inputs[key],
            forks[path],
            args,
            git_sha,
            versions,
            code_hashes,
        )
        if config["evaluation"] == "recency" and "eval_start" not in config:
            comparisons.setdefault(key, []).append((inputs[key], output, metrics))
        failed |= metrics["status"] == "failed"
    compare_recency(study, comparisons, args.limit_windows)
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        subprocess.CalledProcessError,
        yaml.YAMLError,
    ) as exc:
        sys.exit(f"Experiment setup failed: {exc}")
