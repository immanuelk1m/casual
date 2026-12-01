# /// script
# dependencies = ["pandas", "matplotlib", "wandb"]
# ///
"""Upload a clean Leaderboard_v1.2 run (tables + comparison charts) to W&B.

Reads WANDB_API_KEY from the environment (never hardcoded).
Usage:
  WANDB_API_KEY=... uv run experiment/wandb_leaderboard.py --entity sonet_krr --project causal
"""
import argparse
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import wandb

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
RESULTS_CSV = BASE / "results.csv"
META_JSON = ROOT / "db/meta.json"
COMMODITIES = ["copper", "corn", "gold", "oil", "wheat"]


def make_s01_chart(s1: pd.DataFrame, out_path: Path):
    arms = [f"E0{i}" for i in range(1, 9)]
    metrics = [
        ("adjacency_recall", "Adjacency Recall"),
        ("adjacency_precision", "Adjacency Precision"),
        ("directed_recall", "Directed Recall"),
        ("impact_hit_at_3", "Impact Hit@3"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(15, 9), dpi=150)
    x = np.arange(len(COMMODITIES))
    width = 0.10
    colors = plt.cm.tab10(np.linspace(0, 0.85, len(arms)))

    for ax, (col, title) in zip(axes.ravel(), metrics):
        piv = s1.pivot(index="commodity", columns="arm", values=col).reindex(index=COMMODITIES, columns=arms)
        for idx, arm in enumerate(arms):
            offset = (idx - (len(arms) - 1) / 2) * width
            ax.bar(x + offset, piv[arm].values, width, label=arm, color=colors[idx], alpha=0.9)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels([c.upper() for c in COMMODITIES], fontsize=9)
        ax.grid(axis="y", alpha=0.3, linestyle="--")
        ax.set_ylim(0, max(0.45, float(piv.max().max()) * 1.18))

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=8, frameon=False, bbox_to_anchor=(0.5, 0.985), fontsize=9)
    fig.suptitle("S01_baseline (v1.2): Commodity x Arm Comparison (E01-E08)", fontsize=14, fontweight="bold", y=1.02)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def make_s02_chart(s2: pd.DataFrame, out_path: Path):
    arms = ["e01_alpha05", "e01_alpha10", "hac_uniform", "hac_h52", "hac_h26"]
    metrics = [
        ("adjacency_recall", "Adjacency Recall"),
        ("adjacency_precision", "Adjacency Precision"),
        ("episodes_detected", "Episodes Detected"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), dpi=150)
    x = np.arange(len(COMMODITIES))
    width = 0.15
    colors = plt.cm.Set2(np.linspace(0, 0.85, len(arms)))

    for ax, (col, title) in zip(axes, metrics):
        piv = s2.pivot(index="commodity", columns="arm", values=col).reindex(index=COMMODITIES, columns=arms)
        for idx, arm in enumerate(arms):
            offset = (idx - (len(arms) - 1) / 2) * width
            ax.bar(x + offset, piv[arm].values, width, label=arm, color=colors[idx], edgecolor="0.3", linewidth=0.4)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels([c.upper() for c in COMMODITIES], fontsize=9)
        ax.grid(axis="y", alpha=0.3, linestyle="--")

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 0.97), fontsize=9)
    fig.suptitle("S02_recency (v1.2): Commodity x Arm Comparison", fontsize=13, fontweight="bold", y=1.03)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entity", default="sonet_krr")
    ap.add_argument("--project", default="causal")
    args = ap.parse_args()

    if not os.environ.get("WANDB_API_KEY"):
        raise SystemExit("WANDB_API_KEY environment variable is required")

    meta = json.loads(META_JSON.read_text()) if META_JSON.is_file() else {}
    ver = f"v{meta.get('version', '1.2')}"
    df = pd.read_csv(RESULTS_CSV)
    df = df[(df["status"] == "complete") & (df["limit_windows"].isna() | (df["limit_windows"].astype(str).str.strip() == ""))].copy()
    df["df_version"] = ver

    s1 = df[df["study"] == "S01_baseline"].copy()
    s2 = df[df["study"] == "S02_recency"].copy()

    # Best-by-commodity summary table
    best_rows = []
    for c in COMMODITIES:
        g1 = s1[s1["commodity"] == c]
        g2 = s2[s2["commodity"] == c]
        b1_r = g1.loc[g1["adjacency_recall"].idxmax()]
        b1_p = g1.loc[g1["adjacency_precision"].idxmax()]
        b1_d = g1.loc[g1["directed_recall"].idxmax()]
        b2_p = g2.loc[g2["adjacency_precision"].idxmax()]
        b2_e = g2.loc[g2["episodes_detected"].idxmax()]
        best_rows.append({
            "commodity": c,
            "df_version": ver,
            "success_windows": int(b1_r["n_success_windows"]),
            "S01_best_adj_recall_arm": b1_r["arm"],
            "S01_best_adj_recall": round(float(b1_r["adjacency_recall"]), 4),
            "S01_best_adj_prec_arm": b1_p["arm"],
            "S01_best_adj_prec": round(float(b1_p["adjacency_precision"]), 4),
            "S01_best_dir_recall_arm": b1_d["arm"],
            "S01_best_dir_recall": round(float(b1_d["directed_recall"]), 4),
            "S01_best_hit3": round(float(b1_d["impact_hit_at_3"]), 4),
            "S02_best_prec_arm": b2_p["arm"],
            "S02_best_prec": round(float(b2_p["adjacency_precision"]), 4),
            "S02_best_ep_arm": b2_e["arm"],
            "S02_best_episodes": int(b2_e["episodes_detected"]),
        })
    best_df = pd.DataFrame(best_rows)

    # Pivot tables
    s1_arms = [f"E0{i}" for i in range(1, 9)]
    s2_arms = ["e01_alpha05", "e01_alpha10", "hac_uniform", "hac_h52", "hac_h26"]
    def pivot_df(sub, col, arms):
        p = sub.pivot(index="commodity", columns="arm", values=col).reindex(index=COMMODITIES, columns=arms).round(4).reset_index()
        p.insert(1, "df_version", ver)
        return p

    # Charts
    chart_s01 = Path("/tmp/wandb_leaderboard_s01.png")
    chart_s02 = Path("/tmp/wandb_leaderboard_s02.png")
    make_s01_chart(s1, chart_s01)
    make_s02_chart(s2, chart_s02)

    run = wandb.init(
        entity=args.entity,
        project=args.project,
        id=f"leaderboard-{ver}",
        name=f"Leaderboard ({ver}) - 5 Commodities",
        group="Leaderboard",
        job_type="leaderboard",
        tags=["leaderboard", ver, "S01_baseline", "S02_recency"],
        config={"df_version": ver, "commodities": COMMODITIES, "n_runs": len(df)},
        resume="allow",
        reinit="finish_previous",
        settings=wandb.Settings(silent=True),
    )

    s1_clean = s1[["commodity", "arm", "df_version", "n_success_windows", "truth_pairs", "adjacency_recall", "adjacency_precision", "directed_recall", "baseline_hit_at_3", "impact_hit_at_3"]].sort_values(["commodity", "adjacency_recall"], ascending=[True, False])
    s2_clean = s2[["commodity", "arm", "df_version", "n_success_windows", "truth_pairs", "adjacency_recall", "adjacency_precision", "episodes_detected", "episodes_first_two"]].sort_values(["commodity", "adjacency_precision"], ascending=[True, False])

    best_tbl = wandb.Table(dataframe=best_df)
    run.log({
        "leaderboard/01_best_by_commodity": best_tbl,
        "leaderboard/02_s01_pivot_adj_recall": wandb.Table(dataframe=pivot_df(s1, "adjacency_recall", s1_arms)),
        "leaderboard/03_s01_pivot_adj_precision": wandb.Table(dataframe=pivot_df(s1, "adjacency_precision", s1_arms)),
        "leaderboard/04_s01_pivot_directed_recall": wandb.Table(dataframe=pivot_df(s1, "directed_recall", s1_arms)),
        "leaderboard/05_s01_pivot_hit_at_3": wandb.Table(dataframe=pivot_df(s1, "impact_hit_at_3", s1_arms)),
        "leaderboard/06_s02_pivot_adj_recall": wandb.Table(dataframe=pivot_df(s2, "adjacency_recall", s2_arms)),
        "leaderboard/07_s02_pivot_adj_precision": wandb.Table(dataframe=pivot_df(s2, "adjacency_precision", s2_arms)),
        "leaderboard/08_s02_pivot_episodes": wandb.Table(dataframe=pivot_df(s2, "episodes_detected", s2_arms)),
        "leaderboard/09_s01_all_40_runs": wandb.Table(dataframe=s1_clean),
        "leaderboard/10_s02_all_25_runs": wandb.Table(dataframe=s2_clean),
        "charts/S01_baseline_comparison": wandb.Image(str(chart_s01)),
        "charts/S02_recency_comparison": wandb.Image(str(chart_s02)),
        "charts/best_adj_recall_bar": wandb.plot.bar(best_tbl, "commodity", "S01_best_adj_recall", title=f"Best S01 Adjacency Recall by Commodity ({ver})"),
        "charts/best_adj_precision_bar": wandb.plot.bar(best_tbl, "commodity", "S02_best_prec", title=f"Best S02 Adjacency Precision by Commodity ({ver})"),
    })
    url = run.url
    run.finish()
    print("Uploaded leaderboard:", url)


if __name__ == "__main__":
    main()
