"""Export public leaderboard metrics from the integrated and commodity CSVs."""
import argparse
import csv
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
RUNS = HERE.parents[1] / "MLEvolve" / "runs"
COMMODITIES = {"copper", "corn", "oil", "wheat", "gold"}
COHORT_SIZES = {"MLEvolve_196_full": 2, "S01_available": 8, "S02_full": 4}
COMMON_COHORT_SIZES = {"MLEvolve_196_full": 2, "S01_196_full": 8, "S02_196_full": 4}
COMMON_START = date(2023, 1, 1)
COMMON_END = date(2026, 9, 27)
COMMON_ARMS = {
    **{f"E{i:02}": "S01_196_full" for i in range(1, 9)},
    **{name: "S02_196_full" for name in ("e01_alpha10", "hac_uniform", "hac_h52", "hac_h26")},
}
COUNT_FIELDS = {
    "truthPairs": "truth_pairs",
    "matchedPairs": "matched_pairs",
    "selectedPairs": "selected_pairs",
    "windowsOk": "windows_ok",
    "windowsPlanned": "windows_planned",
}
METRICS = ("f1", "precision", "recall")
RANK_FIELDS = {"score": "scoreRank", "f1": "f1Rank",
               "precision": "precisionRank", "recall": "recallRank"}


def load_rows(path, *, overall):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for source in csv.DictReader(stream):
            row = {
                "commodity": "all" if overall else source["commodity"],
                "entry": source["entry"],
                "evaluation": source["evaluation"],
                "score": float(source["score"]),
            }
            metric_fields = ("pooled_adj_f", "pooled_adj_precision", "pooled_adj_recall") if overall else METRICS
            row.update({name: float(source[field]) for name, field in zip(METRICS, metric_fields)})
            for name, field in COUNT_FIELDS.items():
                column = f"pooled_{field}" if overall and name.endswith("Pairs") else field
                row[name] = int(source[column])
            yield row


def check_metrics(row):
    truth, matched, selected = (row[key] for key in ("truthPairs", "matchedPairs", "selectedPairs"))
    if not (0 <= matched <= min(truth, selected) and 0 <= row["windowsOk"] <= row["windowsPlanned"]):
        raise ValueError(f"Invalid counts for {row['entry']} / {row['commodity']}")
    expected = (
        2 * matched / (truth + selected) if truth + selected else 0,
        matched / selected if selected else 0,
        matched / truth if truth else 0,
    )
    if not all(math.isclose(row[key], value, abs_tol=1e-12) for key, value in zip(METRICS, expected)):
        raise ValueError(f"Metrics and counts disagree for {row['entry']} / {row['commodity']}")
    if not 0 <= row["score"] <= 1:
        raise ValueError(f"Invalid score for {row['entry']} / {row['commodity']}")


def validate(overall, commodity_rows, *, common=False):
    entries = {row["entry"]: row for row in overall}
    model, = (row for row in overall if row["evaluation"] == "MLEvolve_196_full"
              and row["entry"] != "all_candidate_edges")
    expected_entries = {model["entry"], "all_candidate_edges", *(f"E{i:02}" for i in range(1, 9)),
                        "e01_alpha10", "hac_uniform", "hac_h52", "hac_h26"}
    if len(overall) != 14 or entries.keys() != expected_entries:
        raise ValueError("Expected the 14 published experiments exactly once")
    by_entry = {}
    for row in commodity_rows:
        by_entry.setdefault(row["entry"], []).append(row)
    if by_entry.keys() != entries.keys():
        raise ValueError("Integrated and commodity experiment lists disagree")

    for row in [*overall, *commodity_rows]:
        check_metrics(row)
    cohort_sizes = COMMON_COHORT_SIZES if common else COHORT_SIZES
    for cohort, size in cohort_sizes.items():
        if sum(row["evaluation"] == cohort for row in overall) != size:
            raise ValueError(f"Invalid cohort size for {cohort}")
    for entry, rows in by_entry.items():
        total = entries[entry]
        if len(rows) != len(COMMODITIES) or {row["commodity"] for row in rows} != COMMODITIES:
            raise ValueError(f"Missing or duplicate commodities for {entry}")
        if any(row["evaluation"] != total["evaluation"] for row in rows):
            raise ValueError(f"Evaluation cohort disagrees for {entry}")
        if any(total[key] != sum(row[key] for row in rows) for key in COUNT_FIELDS):
            raise ValueError(f"Integrated counts disagree for {entry}")
        for row in rows:
            score = sum(min(row[key], 0.8) / 0.8 for key in METRICS) / len(METRICS)
            if not math.isclose(row["score"], score, abs_tol=1e-12):
                raise ValueError(f"Commodity score disagrees for {entry}")
        if not math.isclose(total["score"], sum(row["score"] for row in rows) / len(rows), abs_tol=1e-12):
            raise ValueError(f"Integrated score disagrees for {entry}")
    for entry in (model["entry"], "all_candidate_edges"):
        if any(row["evaluation"] != "MLEvolve_196_full" or row["windowsPlanned"] != 196 for row in by_entry[entry]):
            raise ValueError(f"Invalid common evaluation period for {entry}")
    if any(row["recall"] != 1 for row in by_entry["all_candidate_edges"]):
        raise ValueError("Full-selection baseline must cover every labeled pair")
    if common:
        reference = {row["commodity"]: row for row in by_entry[model["entry"]]}
        for row in commodity_rows:
            if row["windowsPlanned"] != 196 or row["truthPairs"] != reference[row["commodity"]]["truthPairs"]:
                raise ValueError(f"Common evaluation population disagrees for {row['entry']} / {row['commodity']}")


def count_metrics(row):
    """Compute public metrics from exact pair counts."""
    truth, matched, selected = (row[key] for key in ("truthPairs", "matchedPairs", "selectedPairs"))
    return {
        "f1": 2 * matched / (truth + selected) if truth + selected else 0,
        "precision": matched / selected if selected else 0,
        "recall": matched / truth if truth else 0,
    }


def replace_model(journal, overall, commodity_rows):
    """Use the highest-scoring valid node in the supplied run journal."""
    nodes = json.loads(journal.read_text(encoding="utf-8"))["nodes"]
    best = max(
        (node for node in nodes if node.get("is_buggy") is False and node.get("task_scores")),
        key=lambda node: node["metric"]["value"],
    )
    scored = best["task_scores"]["per_commodity"]
    if scored.keys() != COMMODITIES:
        raise ValueError("MLEvolve model must cover all five commodities")
    selected = []
    for commodity in sorted(COMMODITIES):
        metrics = scored[commodity]
        if metrics["n_failed_windows"] != 0:
            raise ValueError(f"MLEvolve model has failed fits for {commodity}")
        row = {
            "commodity": commodity, "entry": best["id"][:8], "evaluation": "MLEvolve_196_full",
            "truthPairs": metrics["truth_pairs"], "matchedPairs": metrics["matched"],
            "selectedPairs": metrics["selected"], "windowsOk": metrics["n_success_windows"],
            "windowsPlanned": metrics["n_planned_windows"], "step": best["step"],
        }
        row.update(count_metrics(row))
        row["score"] = sum(min(row[key], 0.8) / 0.8 for key in METRICS) / len(METRICS)
        selected.append(row)
    total = {key: selected[0][key] for key in ("entry", "evaluation", "step")}
    total["commodity"] = "all"
    total.update({key: sum(row[key] for row in selected) for key in COUNT_FIELDS})
    total.update(count_metrics(total))
    total["score"] = sum(row["score"] for row in selected) / len(selected)
    old_model, = (row for row in overall if row["evaluation"] == "MLEvolve_196_full"
                  and row["entry"] != "all_candidate_edges")
    if (not math.isclose(total["score"], best["metric"]["value"], abs_tol=1e-12)
            or total["score"] + 1e-12 < old_model["score"]):
        raise ValueError("Journal score disagrees with counts or is below the published model")
    return (
        [total, *(row for row in overall if row["entry"] != old_model["entry"])],
        [*selected, *(row for row in commodity_rows if row["entry"] != old_model["entry"])],
    )


def add_ranks(rows):
    for commodity in sorted({row["commodity"] for row in rows}):
        group = [row for row in rows if row["commodity"] == commodity]
        for metric, field in RANK_FIELDS.items():
            previous = None
            for position, row in enumerate(sorted(group, key=lambda item: -item[metric]), 1):
                value = row[metric]
                if previous is None or abs(value - previous) >= 1e-12:
                    rank = position
                row[field] = rank
                previous = value


def common_results(run_root, overall, commodity_rows):
    """Replace historical experiment rows with completed common-period fits."""
    overall = [row for row in overall if row["evaluation"] == "MLEvolve_196_full"]
    commodity_rows = [row for row in commodity_rows if row["evaluation"] == "MLEvolve_196_full"]
    calendar = {COMMON_START + timedelta(weeks=week) for week in range(196)}
    for arm, cohort in COMMON_ARMS.items():
        rows = []
        for commodity in sorted(COMMODITIES):
            path = run_root / commodity / arm / "metrics.json"
            result = json.loads(path.read_text(encoding="utf-8"))
            if (result["status"] != "complete" or result["cohort"] != "full"
                    or result["arm"] != arm or result["commodity"] != commodity
                    or result.get("limit_windows") is not None):
                raise ValueError(f"Incomplete or mismatched common evaluation in {path}")
            if (datetime.fromisoformat(result["start"]).date() != COMMON_START
                    or datetime.fromisoformat(result["end"]).date() != COMMON_END
                    or result["n_planned_windows"] != 196
                    or result["n_failed_windows"] != 0
                    or result["n_success_windows"] + result["n_untestable_windows"] != 196):
                raise ValueError(f"Invalid common calendar or window status in {path}")
            windows_path = path.with_name("windows.csv")
            if windows_path.exists():
                with windows_path.open(encoding="utf-8-sig", newline="") as stream:
                    windows = list(csv.DictReader(stream))
                dates = [datetime.fromisoformat(row["date"]).date() for row in windows]
                statuses = [row["status"] for row in windows]
                if (len(dates) != 196 or set(dates) != calendar
                        or statuses.count("ok") != result["n_success_windows"]
                        or statuses.count("untestable") != result["n_untestable_windows"]):
                    raise ValueError(f"Window records disagree with metrics in {windows_path}")
            row = {
                "commodity": commodity, "entry": arm, "evaluation": cohort,
                "truthPairs": result["truth_pairs"], "matchedPairs": result["matched"],
                "selectedPairs": result["selected"], "windowsOk": result["n_success_windows"],
                "windowsPlanned": result["n_planned_windows"],
            }
            if any(type(row[key]) is not int for key in COUNT_FIELDS):
                raise ValueError(f"Pair and window counts must be integers in {path}")
            row.update(count_metrics(row))
            for metric, field in (("recall", "adjacency_recall"), ("precision", "adjacency_precision")):
                observed = result[field]
                if observed is None and row["selectedPairs"] == 0 and metric == "precision":
                    observed = 0
                if observed is None or not math.isclose(row[metric], observed, abs_tol=1e-12):
                    raise ValueError(f"Stored {field} disagrees with counts in {path}")
            row["score"] = sum(min(row[key], 0.8) / 0.8 for key in METRICS) / len(METRICS)
            check_metrics(row)
            rows.append(row)
        total = {"commodity": "all", "entry": arm, "evaluation": cohort}
        total.update({key: sum(row[key] for row in rows) for key in COUNT_FIELDS})
        total.update(count_metrics(total))
        total["score"] = sum(row["score"] for row in rows) / len(rows)
        overall.append(total)
        commodity_rows.extend(rows)
    return overall, commodity_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overall", type=Path, default=RUNS / "leaderboard_all_metrics_20261202.csv")
    parser.add_argument("--commodities", type=Path, default=RUNS / "leaderboard_by_commodity_20261202.csv")
    parser.add_argument("--output", type=Path, default=HERE / "data")
    parser.add_argument("--common-runs", type=Path,
                        help="Root of completed common-196-week runs, e.g. experiment/runs/S04_common_196")
    parser.add_argument("--model-journal", type=Path,
                        help="Use this run journal's top valid MLEvolve model in the common evaluation")
    parser.add_argument("--as-of", required=True, type=datetime.fromisoformat)
    args = parser.parse_args()
    if args.as_of.utcoffset() is None:
        parser.error("--as-of must include a timezone offset")
    overall = list(load_rows(args.overall, overall=True))
    commodity_rows = list(load_rows(args.commodities, overall=False))
    if args.common_runs is not None:
        overall, commodity_rows = common_results(args.common_runs, overall, commodity_rows)
    with args.overall.open(encoding="utf-8-sig", newline="") as stream:
        steps = {row["entry"]: row.get("step", "") for row in csv.DictReader(stream)}
    for row in (*overall, *commodity_rows):
        step = steps.get(row["entry"])
        row["step"] = int(step) if step else None
    if args.model_journal is not None:
        if args.common_runs is None:
            parser.error("--model-journal requires --common-runs")
        overall, commodity_rows = replace_model(args.model_journal, overall, commodity_rows)
    validate(overall, commodity_rows, common=args.common_runs is not None)
    add_ranks([*overall, *commodity_rows])
    overall.sort(key=lambda row: (row["f1Rank"], row["entry"]))
    commodity_rows.sort(key=lambda row: (row["commodity"], row["f1Rank"], row["entry"]))
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as temp:
        stage = Path(temp)
        snapshot = {"asOf": args.as_of.isoformat(), "rows": [*overall, *commodity_rows]}
        (stage / "leaderboard.json").write_text(json.dumps(snapshot, separators=(",", ":")) + "\n", encoding="utf-8")
        for name, rows in (("overall.csv", overall), ("commodities.csv", commodity_rows)):
            with (stage / name).open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
        for path in stage.iterdir():
            path.replace(args.output / path.name)


if __name__ == "__main__":
    main()
