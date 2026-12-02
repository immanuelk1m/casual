# /// script
# dependencies = ["openpyxl", "pyyaml"]
# ///
"""Export weekly node selections after reconciling them with the published metrics."""

import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
import yaml

from export_snapshot import COMMON_ARMS, COMMON_START

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHEETS = {"copper": "구리", "corn": "옥수수", "oil": "WTI", "wheat": "밀", "gold": "금"}
CALENDAR = [(COMMON_START + timedelta(weeks=week)).isoformat() for week in range(196)]


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sheet_rows(workbook, name):
    rows = workbook[name].iter_rows(values_only=True)
    columns = next(rows)
    return [dict(zip(columns, row)) for row in rows]


def date_key(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value)[:10]


def read_selections(edges, windows, nodes, description):
    statuses = {row["date"]: row["status"] for row in windows}
    if len(windows) != len(CALENDAR) or set(statuses) != set(CALENDAR):
        raise ValueError(f"Window calendar mismatch in {description}")
    if not set(statuses.values()) <= {"ok", "untestable", "failed"}:
        raise ValueError(f"Unknown window status in {description}")
    selections = {day: set() if statuses[day] == "ok" else None for day in CALENDAR}
    indices = {name: index for index, name in enumerate(nodes)}
    for row in edges:
        day, variable = row["date"], row["variable"]
        if day not in selections or variable not in indices:
            raise ValueError(f"Unexpected prediction in {description}: {day}, {variable}")
        if selections[day] is not None:
            selections[day].add(indices[variable])
    return selections


def validate_counts(detail, rows):
    for position, entry in enumerate(detail["entries"]):
        truth_count = matched = selected_count = successful = 0
        for week in detail["weeks"]:
            truth, selected = set(week["truth"]), week["selected"][position]
            truth_count += len(truth)
            successful += selected is not None
            if selected is not None and truth:
                matched += len(truth.intersection(selected))
                selected_count += len(selected)
        observed = dict(truthPairs=truth_count, matchedPairs=matched,
                        selectedPairs=selected_count, windowsOk=successful,
                        windowsPlanned=len(detail["weeks"]))
        expected = rows[entry]
        for key, value in observed.items():
            if value != expected[key]:
                raise ValueError(f"Count mismatch for {detail['commodity']}/{entry}/{key}: "
                                 f"{value} != {expected[key]}")


def export(args):
    published = json.loads(args.leaderboard.read_text(encoding="utf-8"))["rows"]
    model, = {row["entry"] for row in published if row["evaluation"] == "MLEvolve_196_full"
              and row["entry"] != "all_candidate_edges"}
    submissions = list((args.model_workspace / "submission").glob(f"submission_{model}*.csv"))
    if len(submissions) != 1:
        raise ValueError("Expected one stored submission matching the published MLEvolve model")
    submission = submissions[0]
    node_id = submission.stem.removeprefix("submission_")
    model_edges = csv_rows(submission)
    model_windows = csv_rows(submission.with_name(f"windows_{node_id}.csv"))
    workbook_hash = hashlib.sha256(args.answer.read_bytes()).hexdigest()
    workbook = load_workbook(args.answer, read_only=True, data_only=True)
    payloads = {}
    try:
        for commodity, sheet in SHEETS.items():
            rows = {row["entry"]: row for row in published if row["commodity"] == commodity}
            entries = [*COMMON_ARMS, model, "all_candidate_edges"]
            if set(rows) != set(entries) or len(rows) != 14:
                raise ValueError(f"Unexpected published experiments for {commodity}")
            nodes = list(dict.fromkeys(row["col_name"].strip() for row in
                         sheet_rows(workbook, f"{sheet} 요인 빈도") if row.get("col_name")))
            indices = {name: index for index, name in enumerate(nodes)}
            truth = {day: set() for day in CALENDAR}
            for row in sheet_rows(workbook, sheet):
                day = date_key(row.get("주"))
                variable = str(row.get("col_name") or "").strip()
                if day in truth and variable in indices:
                    truth[day].add(indices[variable])
            workbook_pairs = {(day, nodes[index]) for day, values in truth.items() for index in values}
            selections = {}
            for entry in COMMON_ARMS:
                directory = args.common_runs / commodity / entry
                config = yaml.safe_load((directory / "resolved_config.yaml").read_text())
                if config["answer_sha256"] != workbook_hash or config["input_profile"] != "workbook":
                    raise ValueError(f"Workbook provenance mismatch in {directory}")
                if config["variables"] != [*nodes, f"{commodity}_front_pct"]:
                    raise ValueError(f"Candidate universe mismatch in {directory}")
                stored_truth = {(row["date"], row["variable"]) for row in
                                csv_rows(directory / "ground_truth.csv") if row["date"] in truth}
                if stored_truth != workbook_pairs:
                    raise ValueError(f"Workbook truth mismatch in {directory}")
                selections[entry] = read_selections(csv_rows(directory / "edges.csv"),
                                                   csv_rows(directory / "windows.csv"), nodes, directory)
            selections[model] = read_selections(
                [row for row in model_edges if row["commodity"] == commodity],
                [row for row in model_windows if row["commodity"] == commodity], nodes, f"MLEvolve/{commodity}")
            selections["all_candidate_edges"] = {day: set(range(len(nodes))) for day in CALENDAR}
            detail = {"commodity": commodity, "nodes": nodes, "entries": entries, "weeks": []}
            for day in CALENDAR:
                selected = [selections[entry][day] for entry in entries]
                detail["weeks"].append({"date": day, "truth": sorted(truth[day]),
                                        "selected": [None if values is None else sorted(values)
                                                     for values in selected]})
            validate_counts(detail, rows)
            payloads[commodity] = json.dumps(detail, ensure_ascii=False, separators=(",", ":")) + "\n"
    finally:
        workbook.close()
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output) as temporary:
        for commodity, payload in payloads.items():
            path = Path(temporary) / f"{commodity}.json"
            path.write_text(payload, encoding="utf-8")
        for commodity in payloads:
            (Path(temporary) / f"{commodity}.json").replace(args.output / f"{commodity}.json")
    print(f"Exported {len(payloads)} commodities, 196 weeks each; all 70 experiment counts match.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--leaderboard", type=Path, default=HERE / "data/leaderboard.json")
    parser.add_argument("--answer", type=Path, default=ROOT / "db/answer.xlsx")
    parser.add_argument("--common-runs", type=Path, default=ROOT / "experiment/runs/S05_common_196_window_filter")
    parser.add_argument("--model-workspace", type=Path,
                        default=ROOT / "MLEvolve/runs/20261202_115924_commoditycausal/workspace")
    parser.add_argument("--output", type=Path, default=HERE / "data/nodes")
    export(parser.parse_args())


if __name__ == "__main__":
    main()
