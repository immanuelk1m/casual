# /// script
# dependencies = ["pandas", "pyyaml", "wandb"]
# ///
"""Sync completed experiment runs from experiment/results.csv & runs/ to Weights & Biases.

Reads WANDB_API_KEY from the environment (never hardcoded).
Usage:
  WANDB_API_KEY=... uv run experiment/wandb_sync.py [--project causal] [--entity sonet_krr]
"""
import argparse
import json
import os
import re
from pathlib import Path

import pandas as pd
import wandb
import yaml

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
RESULTS_CSV = BASE / "results.csv"
RUNS_DIR = BASE / "runs"
META_JSON = ROOT / "db/meta.json"


def flatten_metrics(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}/{k}" if prefix else str(k)
            if isinstance(v, dict):
                out.update(flatten_metrics(v, key))
            elif isinstance(v, (int, float, bool)) and not isinstance(v, bool):
                if pd.notna(v):
                    out[key] = v
            elif isinstance(v, bool):
                out[key] = int(v)
    return out


def safe_id(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", text).strip("-")


def sync_all(entity: str | None, project: str, study_filter: str | None = None):
    if not os.environ.get("WANDB_API_KEY"):
        raise SystemExit("WANDB_API_KEY environment variable is required")
    if not RESULTS_CSV.is_file():
        raise SystemExit(f"Missing {RESULTS_CSV}")

    meta = json.loads(META_JSON.read_text()) if META_JSON.is_file() else {}
    df = pd.read_csv(RESULTS_CSV)
    # Keep only complete non-smoke runs
    df = df[(df["status"] == "complete") & (df["limit_windows"].isna() | (df["limit_windows"].astype(str).str.strip() == ""))]
    if study_filter:
        df = df[df["study"] == study_filter]

    print(f"Syncing {len(df)} completed runs to {entity or '<default>'}/{project}...")
    for r in df.itertuples(index=False):
        study = str(r.study)
        arm = str(r.arm)
        commodity = str(r.commodity)
        run_dir = RUNS_DIR / study / commodity / arm
        cfg_path = run_dir / "resolved_config.yaml"
        metrics_path = run_dir / "metrics.json"

        resolved = yaml.safe_load(cfg_path.read_text()) if cfg_path.is_file() else {}
        metrics = json.loads(metrics_path.read_text()) if metrics_path.is_file() else {}

        db_ver = (
            meta.get("parquets", {}).get(commodity, {}).get("db_version")
            or meta.get("version")
            or "unknown"
        )
        run_id = safe_id(f"{study}-{commodity}-{arm}-v{db_ver}")
        run_name = f"{study} | {commodity} | {arm} (v{db_ver})"

        config = {
            "study": study,
            "arm": arm,
            "commodity": commodity,
            "df_version": f"v{db_ver}",
            "db_version": str(db_ver),
            "git_sha": str(r.git_sha),
            "input_parquet_sha256": str(r.input_parquet_sha256),
            "answer_sha256": str(r.answer_sha256),
            "model_input_sha256": str(r.model_input_sha256),
            "tigramite_commit": str(r.tigramite_commit),
        }
        for k in (
            "input_profile",
            "evaluation",
            "method",
            "ci_test",
            "window",
            "tau_max",
            "alpha",
            "block_b_self_lags",
            "hac_lag",
            "half_life",
            "max_p_global",
            "jobs",
        ):
            if k in resolved:
                config[k] = resolved[k]

        summary = {
            "commodity": commodity,
            "df_version": f"v{db_ver}",
        }
        for col in (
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
        ):
            val = getattr(r, col, None)
            if pd.notna(val):
                summary[col] = float(val) if isinstance(val, float) else int(val)

        # Include detailed scalar metrics from metrics.json under detail/
        for mk, mv in flatten_metrics(metrics).items():
            if mk not in summary:
                summary[f"detail/{mk}"] = mv

        tags = [study, commodity, arm, f"v{db_ver}"]
        if resolved.get("method"):
            tags.append(str(resolved["method"]))
        if resolved.get("ci_test"):
            tags.append(str(resolved["ci_test"]))

        run = wandb.init(
            entity=entity,
            project=project,
            id=run_id,
            name=run_name,
            group=f"{study}_{commodity}",
            job_type=study,
            tags=tags,
            config=config,
            resume="allow",
            reinit="finish_previous",
            settings=wandb.Settings(silent=True),
        )
        run.config.update(config, allow_val_change=True)
        run.summary.update(summary)
        run.finish()
        print(f"  synced: {run_name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entity", default="sonet_krr")
    ap.add_argument("--project", default="causal")
    ap.add_argument("--study", default=None)
    args = ap.parse_args()
    sync_all(args.entity, args.project, args.study)


if __name__ == "__main__":
    main()
