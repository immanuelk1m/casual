"""Shared experiment pipeline and notebook-compatible evaluation."""

import hashlib
import io
import json
import re
import sqlite3
import subprocess
import warnings
from bisect import bisect_left, bisect_right
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass

import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config

WEEK = pd.Timedelta(weeks=1)


ANSWER_VARIABLES = [
    "fed_h10_nominal_broad_dollar_index_daily",
    "Com_Westmetall_LME_Copper_Stock",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit",
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_SHFE_Cu_Inv",
    "Com_ICSG_Cu_refined_balance",
    "Com_CFTC_Disaggregated_Combined_Copper_Managed_Money_Net_Long_Positions_All",
    "Com_Econ_CN_pmi_mfg",
    "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel",
    "Com_Copper_Import_China",
    "Com_Econ_CN_industrial_prod_yoy",
    "Com_Econ_US_cpi_mom__release_actual",
    "Com_CME_Cu_inv",
    "Com_Econ_US_ism_manufacturing_pmi_official",
    "Com_RealEstateDev_Investment_YoY_China",
    "Com_ICSG_Cu_stock_change",
    "Com_Copper_Prod_Peru_gov",
    "Com_ICSG_Cu_refined_usage",
    "Com_INE_Chile_Copper_Mine_Production_TMF",
    "Com_Cochilco_Escondida_Copper_Production",
    "Com_IvanhoeMines_Kamoa_Kakula_Quarterly_Copper_In_Concentrate_Produced_Tonnes",
    "lme_daily_copper_cancelled_warrant_tonnes",
    "Com_Codelco_Own_Copper_Production_YTD_KTMF",
    "Com_Fed_H10_EX_CNY_USD",
    "Com_Cochilco_Chile_Copper_Mine_Production_CodelcoElTeniente_Monthly_kMT_Cu",
    "Com_NBS_China_Industrial_Enterprises_Total_Profits_YTD_YoY_Pct",
]
# same as the is_feature_causal notebooks: names of series that already are changes or rates
CHANGE_PATTERN = re.compile(
    r"yoy|mom|qoq|annual_rate|change(?!s)|difference|net_sales|net_flows|net_purchases|inflows|outflows|payrolls",
    re.I,
)
B_VARIABLES = {
    "Com_Econ_CN_pmi_mfg",
    "Com_Copper_Import_China",
    "Com_Econ_US_ism_manufacturing_pmi_official",
    "Com_Copper_Prod_Peru_gov",
    "Com_ICSG_Cu_refined_usage",
    "Com_INE_Chile_Copper_Mine_Production_TMF",
    "Com_Cochilco_Escondida_Copper_Production",
    "Com_Cochilco_Chile_Copper_Mine_Production_CodelcoElTeniente_Monthly_kMT_Cu",
    "Com_IvanhoeMines_Kamoa_Kakula_Quarterly_Copper_In_Concentrate_Produced_Tonnes",
    "Com_Codelco_Own_Copper_Production_YTD_KTMF",
}
FREQUENCIES = {
    "Com_ICSG_Cu_refined_balance": "monthly",
    "Com_Econ_CN_pmi_mfg": "monthly",
    "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons": "monthly",
    "Com_Copper_Import_China": "monthly",
    "Com_Econ_CN_industrial_prod_yoy": "monthly",
    "Com_Econ_US_cpi_mom__release_actual": "monthly",
    "Com_Econ_US_ism_manufacturing_pmi_official": "monthly",
    "Com_RealEstateDev_Investment_YoY_China": "monthly",
    "Com_ICSG_Cu_stock_change": "monthly",
    "Com_Copper_Prod_Peru_gov": "monthly",
    "Com_ICSG_Cu_refined_usage": "monthly",
    "Com_INE_Chile_Copper_Mine_Production_TMF": "monthly",
    "Com_Cochilco_Escondida_Copper_Production": "monthly",
    "Com_Cochilco_Chile_Copper_Mine_Production_CodelcoElTeniente_Monthly_kMT_Cu": "monthly",
    "Com_NBS_China_Industrial_Enterprises_Total_Profits_YTD_YoY_Pct": "monthly",
    "Com_IvanhoeMines_Kamoa_Kakula_Quarterly_Copper_In_Concentrate_Produced_Tonnes": "quarterly",
    "Com_Codelco_Own_Copper_Production_YTD_KTMF": "quarterly",
    "lme_daily_copper_cancelled_warrant_tonnes": "daily",
}
FAST_WOW = {
    "fed_h10_nominal_broad_dollar_index_daily",
    "Com_Westmetall_LME_Copper_Stock",
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_SHFE_Cu_Inv",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel",
    "Com_CME_Cu_inv",
    "lme_daily_copper_cancelled_warrant_tonnes",
    "Com_Fed_H10_EX_CNY_USD",
}
FAST_DIFF = {
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit",
    "Com_CFTC_Disaggregated_Combined_Copper_Managed_Money_Net_Long_Positions_All",
}
ANSWER_TO_PARQUET = {
    "lme_daily_copper_live_warrants_tonnes": "lme_daily_copper_cancelled_warrant_tonnes"
}

COMMODITY_SHEETS = {
    "copper": "구리",
    "corn": "옥수수",
    "gold": "금",
    "oil": "WTI",
    "wheat": "밀",
    "coffee": "커피",
}


@dataclass
class StudyInput:
    raw: pd.DataFrame
    frame: pd.DataFrame
    truth: pd.DataFrame
    target_audit: pd.DataFrame
    dates: pd.DatetimeIndex
    file_updates: pd.DataFrame
    release_flags: dict
    b_vars: set
    frequencies: dict
    transformations: dict
    source_hashes: dict
    answer_counts: dict
    answer_aliases: dict
    target: str


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def frame_sha256(frame):
    values = pd.util.hash_pandas_object(frame, index=True).values.tobytes()
    return sha256(values + json.dumps(list(frame)).encode())


def read_input(root, path, snapshot):
    if snapshot:
        return subprocess.run(
            ["git", "show", f"{snapshot}:{path}"],
            cwd=root,
            capture_output=True,
            check=True,
        ).stdout
    return (root / path).read_bytes()


def quarterly_production_growth(releases):
    quarter = (releases.index - pd.Timedelta(days=7)).to_period("Q")
    end = quarter.to_timestamp(how="end").normalize()
    if not quarter.is_unique or abs((end - releases.index).days).max() > 7:
        raise ValueError(
            "Codelco YTD observations must fall within one week of distinct quarter ends"
        )
    ytd = releases.set_axis(quarter)
    quarterly = ytd.diff().where(quarter.quarter != 1, ytd)
    consecutive = pd.Series(quarter.asi8, index=quarter).diff() == 1
    quarterly = quarterly.where((quarter.quarter == 1) | consecutive)
    growth = quarterly.reindex(pd.period_range(quarter.min(), quarter.max(), freq="Q"))
    growth = growth.pct_change(fill_method=None) * 100
    return pd.Series(growth.reindex(quarter).values, index=releases.index)


def preprocess(
    raw, variables, target, close, transformations, release_flags,
    published_return=False, window_variable_filter=False,
):
    """Apply the selected series transformations on the original Sunday grid.

    published_return uses the Parquet's roll-adjusted `<commodity>_front_pct` (= answer 등락률) as the target
    instead of recomputing it from the front-month close, which jumps at contract rolls.
    """
    updates = raw[variables].notna() & raw[variables].ne(raw[variables].shift())
    frame = pd.DataFrame(index=raw.index)
    for name in variables:
        series = raw[name]
        method = transformations[name]
        if method == "published_state":
            frame[name] = series
        elif method == "WoW %":
            frame[name] = series.pct_change(fill_method=None).mul(100)
        elif method == "weekly difference":
            frame[name] = series.diff()
        else:
            mask = (
                raw[release_flags[name]].eq(1)
                if name in release_flags
                else updates[name]
            )
            releases = series[mask].copy()
            if method == "quarter production QoQ %":
                changes = quarterly_production_growth(releases)
            elif method == "release difference":
                changes = releases.diff()
            elif method == "release value":  # already a change/rate: the release itself, no second difference
                changes = releases
            else:
                changes = 100 * releases.pct_change(fill_method=None)
            frame[name] = 0.0
            frame.loc[series.isna(), name] = np.nan
            frame.loc[changes.index, name] = changes
    frame[target] = (
        raw[target] if published_return else 100 * raw[close].pct_change(fill_method=None)
    )
    if not window_variable_filter:
        common = raw[variables].dropna().index.min()
        if pd.isna(common):
            raise ValueError("No common input history across the selected series")
        frame = frame.loc[common:]
    frame = frame.replace([np.inf, -np.inf], np.nan).astype("float64")
    frame.index.name = "dt"
    return frame, updates.reindex(frame.index)


def load_inputs(root, config):
    commodity = config["commodity"]
    profile = config["input_profile"]
    snapshot = config.get("snapshot")
    parquet_path = config.get("parquet", f"db/{commodity}.parquet")
    answer_path = config.get("answer", "db/answer.xlsx")
    parquet = read_input(root, parquet_path, snapshot)
    answer_book = read_input(root, answer_path, snapshot)
    raw = pd.read_parquet(io.BytesIO(parquet)).set_index("dt").sort_index()
    raw.index = pd.to_datetime(raw.index)
    if (
        raw.empty
        or not raw.index.is_unique
        or not (raw.index.dayofweek == 6).all()
        or not raw.index.to_series().diff().dropna().eq(WEEK).all()
    ):
        raise ValueError("Parquet must have unique, consecutive Sunday week keys")

    sheet = COMMODITY_SHEETS[commodity]
    close, target = f"{commodity}_front", f"{commodity}_front_pct"
    answer = pd.read_excel(io.BytesIO(answer_book), sheet_name=sheet, engine="openpyxl")
    required = {"주", "col_name", "grain_id", "등락률(%)"}
    if missing := required - set(answer):
        raise ValueError(f"Missing answer columns on {sheet}: {sorted(missing)}")
    answer = answer.dropna(subset=["주"]).copy()
    answer["date"] = pd.to_datetime(answer["주"])
    if answer.empty or not (answer.date.dt.dayofweek == 6).all():
        raise ValueError(f"Answer sheet {sheet} must have Sunday week keys")
    if answer.groupby("date")["등락률(%)"].nunique().max() > 1:
        raise ValueError(
            f"Answer sheet {sheet} contains conflicting returns for a week"
        )
    answer["variable"] = answer.col_name.str.strip()

    if profile == "legacy_copper":
        if commodity != "copper":
            raise ValueError("legacy_copper requires commodity copper")
        variables = ANSWER_VARIABLES
        b_vars = B_VARIABLES
        frequencies = {v: FREQUENCIES.get(v, "daily") for v in variables}
        frequencies.update(
            {v: "weekly" for v in variables if "SHFE" in v or "CFTC" in v}
        )
        transformations = dict.fromkeys(variables, "published_state")
        transformations.update(dict.fromkeys(FAST_WOW, "WoW %"))
        transformations.update(dict.fromkeys(FAST_DIFF, "weekly difference"))
        for name in b_vars:
            if "YTD_KTMF" in name:
                transformations[name] = "quarter production QoQ %"
            elif "pmi" in name.lower() or "Escondida" in name:
                transformations[name] = "release difference"
            else:
                transformations[name] = (
                    f"release {'QoQ' if frequencies[name] == 'quarterly' else 'MoM'} %"
                )
        answer_aliases = ANSWER_TO_PARQUET
        answer["variable"] = answer.variable.replace(answer_aliases)
    elif profile == "workbook":
        answer_aliases = {}
        frequency_tab = pd.read_excel(
            io.BytesIO(answer_book),
            sheet_name=f"{sheet} 요인 빈도",
            engine="openpyxl",
        )
        # Builders already apply the frequency threshold before populating this tab.
        variables = (
            frequency_tab["col_name"].dropna().str.strip().drop_duplicates().tolist()
        )
        if not variables:
            raise ValueError(f"No variables listed on {sheet} 요인 빈도")
        # Start with weekly differences for unclassified series. Use actual
        # release flags and differences between releases for release series.
        b_vars = {v for v in variables if v.endswith("__release_actual")}
        frequencies = {v: "release" if v in b_vars else "weekly" for v in variables}
        # Series that already are changes or rates (weekly differences, net flows, YoY/MoM) are used as
        # published; differencing them again would feed the model their acceleration.
        transformations = {
            v: (
                ("release value" if CHANGE_PATTERN.search(v) else "release difference")
                if v in b_vars
                else ("published_state" if CHANGE_PATTERN.search(v) else "weekly difference")
            )
            for v in variables
        }
    else:
        raise ValueError(f"Unknown input_profile: {profile}")

    if missing := {*variables, close, target} - set(raw):
        raise ValueError(
            f"Missing Parquet columns for {profile}/{commodity}: {sorted(missing)}"
        )
    release_flags = {}
    for name in variables:
        if not name.endswith("__release_actual"):
            continue
        flag = f"{name}__is_release"
        if flag not in raw:
            if profile == "legacy_copper":
                continue
            raise ValueError(f"Missing release flag: {flag}")
        if not raw[flag].isin([0, 1]).all():
            raise ValueError(f"Expected 0/1 values in {flag}")
        release_flags[name] = flag

    eligible = answer.loc[answer.variable.isin(variables)]
    truth = (
        eligible.groupby(["date", "variable"])
        .agg(
            news_count=("grain_id", "nunique"),
            label_rows=("variable", "size"),
        )
        .reset_index()
    )
    dates = raw.index[
        (raw.index >= answer.date.min()) & (raw.index <= answer.date.max())
    ]
    if dates.empty:
        raise ValueError(f"Answer sheet {sheet} has no weeks on the Parquet grid")
    target_audit = pd.DataFrame(
        {
            "raw_return_pct": raw[target],
            "model_return_pct": (
                raw[target]
                if profile == "workbook"
                else 100 * raw[close].pct_change(fill_method=None)
            ),
            "answer_pct": 100 * answer.groupby("date")["등락률(%)"].first(),
        }
    ).loc[dates]
    target_audit["diff_pp"] = target_audit.model_return_pct - target_audit.answer_pct
    target_audit["sign_mismatch"] = (
        np.sign(target_audit.model_return_pct) != np.sign(target_audit.answer_pct)
    ).where(target_audit.answer_pct.notna())
    flags_for_model = release_flags if profile == "workbook" else {}
    frame, file_updates = preprocess(
        raw,
        variables,
        target,
        close,
        transformations,
        flags_for_model,
        published_return=profile == "workbook",
        window_variable_filter=config.get("window_variable_filter", False),
    )
    return StudyInput(
        raw,
        frame,
        truth,
        target_audit,
        dates,
        file_updates,
        release_flags,
        b_vars,
        frequencies,
        transformations,
        {
            "input_parquet_sha256": sha256(parquet),
            "answer_sha256": sha256(answer_book),
            "model_input_sha256": frame_sha256(frame),
        },
        {
            "eligible_rows": len(eligible),
            "missing_col_name_rows": int(answer.col_name.isna().sum()),
            "outside_universe_rows": int(
                (answer.col_name.notna() & ~answer.variable.isin(variables)).sum()
            ),
            "observed_answer_weeks": int(answer.date.nunique()),
        },
        answer_aliases,
        target,
    )


def preprocessing_audit(data):
    """Reproduce the baseline raw/transformed stationarity diagnostics."""
    from statsmodels.tsa.stattools import adfuller, kpss

    rows = []
    for variable in data.frame:
        source = variable.removesuffix("_pct") if variable == data.target else variable
        method = data.transformations.get(variable, "WoW %")
        group = (
            "B"
            if variable in data.b_vars
            else "A"
            if method == "published_state"
            else "weekly model input"
        )
        answer_column = next(
            (
                alias
                for alias, model in data.answer_aliases.items()
                if model == variable
            ),
            variable,
        )
        labels = data.truth.loc[data.truth.variable.eq(variable)]
        for stage, series in (
            ("raw", data.raw[source]),
            ("transformed", data.frame[variable]),
        ):
            series = series.loc[data.frame.index.min() :]
            for period, sample in (
                ("initial", series.loc[: data.dates.min()]),
                ("full_common", series),
            ):
                values = sample.dropna()
                row = {
                    "variable": variable,
                    "stage": stage,
                    "period": period,
                    "method": method,
                    "group": group,
                    "answer_column": answer_column,
                    "release_timing": (
                        "release flag"
                        if variable in data.release_flags
                        else "file changes only"
                        if group in {"A", "B"}
                        else "weekly grid"
                    ),
                    "frequency": data.frequencies.get(variable, "weekly"),
                    "source_column": source,
                    "mean": values.mean(),
                    "std": values.std(ddof=0),
                    "rows": len(sample),
                    "missing": sample.isna().sum(),
                    "changes": sample.diff().dropna().ne(0).sum(),
                    "zero_fraction": values.eq(0).mean(),
                }
                if answer_column != variable:
                    row["mapping"] = f"{answer_column} → {variable}"
                if variable != data.target:
                    row["answer_rows"] = labels.label_rows.sum()
                    row["news_weeks"] = len(labels)
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        row["adf_stat"], row["adf_p"] = adfuller(values, autolag="AIC")[
                            :2
                        ]
                        row["kpss_stat"], row["kpss_p"] = kpss(
                            values, regression="c", nlags="auto"
                        )[:2]
                    if row["adf_p"] < 0.05 <= row["kpss_p"]:
                        row["stationarity"] = "both support"
                    elif row["kpss_p"] < 0.05 <= row["adf_p"]:
                        row["stationarity"] = "both oppose"
                    else:
                        row["stationarity"] = "mixed"
                except ValueError as exc:
                    row["stationarity"] = str(exc)
                rows.append(row)
    return pd.DataFrame(rows)


def run_windows(data, config, dates, checkpoint_path, fingerprint, force):
    """Commit each fit as it finishes. Failed fits are retried on the next run."""
    frame = data.frame
    names = list(frame)
    target_index = names.index(data.target)
    b_indices = {names.index(v) for v in data.b_vars}
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(checkpoint_path)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS fits (
                fingerprint TEXT, date TEXT, status TEXT, reason TEXT,
                graph BLOB, degenerate_tests INTEGER, seconds REAL,
                PRIMARY KEY (fingerprint, date)
            )
        """)
        date_keys = [date.date().isoformat() for date in dates]
        if force:
            with db:
                db.executemany(
                    "DELETE FROM fits WHERE fingerprint = ? AND date = ?",
                    [(fingerprint, day) for day in date_keys],
                )
        cached = {
            row[0]: row
            for row in db.execute(
                "SELECT date, status, reason, graph, degenerate_tests, seconds "
                "FROM fits WHERE fingerprint = ? AND status != 'failed'",
                (fingerprint,),
            )
        }
        pending = [
            (date, key) for date, key in zip(dates, date_keys) if key not in cached
        ]
        if pending:
            with parallel_config(backend="loky", inner_max_num_threads=1):
                results = Parallel(
                    n_jobs=config["jobs"],
                    return_as="generator_unordered",
                    batch_size=1,
                )(
                    delayed(_fit_date)(
                        key,
                        frame.loc[:date].tail(config["window"]).to_numpy(),
                        names,
                        b_indices,
                        config,
                        target_index,
                    )
                    for date, key in pending
                )
                for row in results:
                    with db:
                        db.execute(
                            "INSERT OR REPLACE INTO fits VALUES (?,?,?,?,?,?,?)",
                            (fingerprint, *row),
                        )
                    cached[row[0]] = row
    return [cached[key] for key in date_keys]


def _fit_date(key, values, names, b_indices, config, target_index):
    if __package__:
        from .methods import fit_window
    else:
        from methods import fit_window

    return (key, *fit_window(values, names, b_indices, config, target_index))


def graph_tables(data, config, fits):
    names = list(data.frame)
    price = names.index(data.target)
    windows, edges, impacts, self_edges = [], [], [], []
    graphs, values, p_values, graph_dates = [], [], [], []
    common = ["experiment", "configuration", "date", "window_start", "window_size"]
    common += ["method", "tau_max", "tau_min", "pc_alpha", "block_b_self_lags"]
    for day, status, reason, blob, degenerate, seconds in fits:
        date = pd.Timestamp(day)
        window = data.frame.loc[:date].tail(config["window"])
        meta = {
            "experiment": config["name"],
            "configuration": config["name"],
            "date": date,
            "window_start": window.index.min(),
            "window_size": len(window),
            "method": config["method"],
            "tau_max": config["tau_max"],
            "tau_min": 0,
            "pc_alpha": config["alpha"],
            "block_b_self_lags": config["block_b_self_lags"],
        }
        windows.append(
            dict(
                **meta,
                status=status,
                reason=reason,
                seconds=seconds,
                degenerate_tests=degenerate,
            )
        )
        if status != "ok":
            continue
        with np.load(io.BytesIO(blob)) as arrays:
            graph, val, p = arrays["graph"], arrays["val"], arrays["p"]
        graphs.append(graph)
        values.append(val)
        p_values.append(p)
        graph_dates.append(day)
        for index, variable in enumerate(names[:price]):
            for lag in range(config["tau_max"] + 1):
                if lag and variable in data.b_vars:
                    self_edges.append(
                        dict(
                            **meta,
                            variable=variable,
                            lag=lag,
                            edge_type=str(graph[index, index, lag]),
                        )
                    )
                directions = (
                    [(index, price), (price, index)] if lag else [(index, price)]
                )
                for src, dst in directions:
                    mark = str(graph[src, dst, lag])
                    if not mark:
                        continue
                    directed = src == index and mark == "-->"
                    stat, pval = float(val[src, dst, lag]), float(p[src, dst, lag])
                    usable = np.isfinite(stat) and np.isfinite(pval) and 0 <= pval <= 1
                    edges.append(
                        dict(
                            **meta,
                            variable=variable,
                            source=names[src],
                            target=names[dst],
                            lag=lag,
                            edge_type=mark,
                            directed=directed,
                            testable=usable,
                            parcorr=stat,
                            p_value=pval,
                        )
                    )
                    if not directed:
                        continue
                    input_date = window.index[-lag - 1]
                    x = window[variable]
                    z = (x[input_date] - x.mean()) / x.std(ddof=0)
                    flag = data.release_flags.get(variable)
                    impacts.append(
                        dict(
                            **meta,
                            variable=variable,
                            lag=lag,
                            lag_input_date=input_date,
                            lag_input_value=x[input_date],
                            lag_input_is_release=bool(data.raw.at[input_date, flag])
                            if flag
                            else None,
                            lag_input_is_file_update=bool(
                                data.file_updates.at[input_date, variable]
                            ),
                            window_mean=x.mean(),
                            window_std=x.std(ddof=0),
                            z_score=z,
                            parcorr_value=stat,
                            impact_score=z * stat if usable else np.nan,
                        )
                    )
    windows = pd.DataFrame(
        windows, columns=common + ["status", "reason", "seconds", "degenerate_tests"]
    )
    edges = pd.DataFrame(
        edges,
        columns=common
        + [
            "variable",
            "source",
            "target",
            "lag",
            "edge_type",
            "directed",
            "testable",
            "parcorr",
            "p_value",
        ],
    )
    self_edges = pd.DataFrame(
        self_edges, columns=common + ["variable", "lag", "edge_type"]
    )
    impacts = pd.DataFrame(
        impacts,
        columns=common
        + [
            "variable",
            "lag",
            "lag_input_date",
            "lag_input_value",
            "lag_input_is_release",
            "lag_input_is_file_update",
            "window_mean",
            "window_std",
            "z_score",
            "parcorr_value",
            "impact_score",
        ],
    )
    keys = ["experiment", "date", "variable"]
    valid = (
        impacts.groupby(keys).filter(lambda group: group.impact_score.notna().all())
        if len(impacts)
        else impacts
    )
    scores = (
        valid.assign(absolute_parcorr=valid.parcorr_value.abs())
        .groupby(keys, as_index=False)
        .agg(impact=("impact_score", "sum"), baseline=("absolute_parcorr", "max"))
    )
    for metric in ("impact", "baseline"):
        scores[f"{metric}_rank"] = (
            scores.assign(order=scores[metric].abs())
            .groupby(["experiment", "date"])
            .order.rank(method="first", ascending=False)
        )
    shape = (0, len(names), len(names), config["tau_max"] + 1)
    arrays = {
        "date": np.asarray(graph_dates, dtype="U10"),
        "names": np.asarray(names),
        "graph": np.stack(graphs) if graphs else np.empty(shape, dtype="U3"),
        "val": np.stack(values) if values else np.empty(shape),
        "p": np.stack(p_values) if p_values else np.empty(shape),
    }
    return arrays, {
        "windows": windows,
        "edges": edges,
        "self_edges": self_edges,
        "impact_detail": impacts,
        "scores": scores,
    }


def evaluate_baseline(
    truth, evaluation_dates, frequencies, target_audit, windows, edges, scores
):
    """Evaluate E01-E08 adjacency, incoming-edge rankings, and temporal matching.

    The available cohort uses successful windows. The matched_target cohort
    additionally requires the recomputed target to agree with the answer return.
    Positive temporal matches count at boundaries; unresolved misses are censored.
    """
    experiment_names = windows.experiment.drop_duplicates().tolist()
    step = pd.Timedelta(weeks=1)
    truth_pairs = set(truth[["date", "variable"]].itertuples(index=False, name=None))
    news_dates = set(truth.date)
    calendar = set(evaluation_dates)
    by_exp = {
        e: set(
            windows.loc[(windows.experiment == e) & (windows.status == "ok"), "date"]
        )
        for e in experiment_names
    }

    def ratio(num, den):
        return num / den if den else np.nan

    def calendar_by_variable(pairs):
        result = defaultdict(list)
        for d, v in sorted(pairs):
            result[v].append(d)
        return result

    def distance_record(t, dates, anchor):
        i = bisect_left(dates, t)
        j = bisect_right(dates, t)
        before = dates[i - 1] if i else None
        after = dates[j] if j < len(dates) else None
        same = i != j
        sign = 1 if anchor == "news" else -1
        delta = lambda d: int((d - t) / step) * sign
        closest = (
            [t]
            if same
            else sorted(
                [d for d in (before, after) if d is not None],
                key=lambda d: abs(delta(d)),
            )
        )
        tied = len(closest) > 1 and abs(delta(closest[0])) == abs(delta(closest[1]))
        return {
            "previous_match": before,
            "next_match": after,
            "previous_distance": delta(before) if before else None,
            "next_distance": delta(after) if after else None,
            "same_week": same,
            "nearest_match": closest[0] if closest else None,
            "nearest_distance": delta(closest[0]) if closest else None,
            "also_nearest": closest[1] if tied else None,
            "tie": tied,
            "any_observed_match": bool(closest),
        }

    summary_rows = []
    metric_rows = []
    temporal_rows = []
    frequency_rows = []
    top_rows = []
    for exp in experiment_names:
        graph_edges = edges.loc[edges.experiment == exp]
        ranked = scores.loc[scores.experiment == exp]
        sets = {
            "adjacency": set(
                graph_edges[["date", "variable"]].itertuples(index=False, name=None)
            ),
            "directed": set(
                graph_edges.loc[
                    graph_edges.directed == True, ["date", "variable"]
                ].itertuples(index=False, name=None)
            ),
        }
        for mode in ("impact", "baseline"):
            for k in (1, 3, 5):
                sets[f"{mode}@{k}"] = set(
                    ranked.loc[
                        ranked[mode + "_rank"] <= k, ["date", "variable"]
                    ].itertuples(index=False, name=None)
                )
        aligned = set(target_audit.index[target_audit.diff_pp.abs() <= 1e-06])
        for cohort, allowed in [
            ("available", by_exp[exp]),
            ("matched_target", by_exp[exp] & aligned),
        ]:
            dates = allowed & news_dates
            gt = {(d, v) for d, v in truth_pairs if d in dates}
            result = {
                "experiment": exp,
                "cohort": cohort,
                "total_windows": len(calendar),
                "successful_windows": len(allowed),
                "eligible_news_weeks": len(dates),
                "truth_pairs": len(gt),
                "news_pair_coverage": ratio(len(gt), len(truth_pairs)),
                "excluded_news_pairs": len(truth_pairs) - len(gt),
            }
            for label, all_pairs in sets.items():
                pred = {(d, v) for d, v in all_pairs if d in allowed}
                scored = {(d, v) for d, v in pred if d in dates}
                tp = len(scored & gt)
                row = {
                    "experiment": exp,
                    "cohort": cohort,
                    "selection": label,
                    "strict_recall": ratio(tp, len(gt)),
                    "strict_precision": ratio(tp, len(scored)),
                    "matched": tp,
                    "selected": len(scored),
                    "hit_week_rate": ratio(
                        len({d for d, v in scored & gt}), len(dates)
                    ),
                }
                if "@" in label:
                    k = int(label.split("@")[1])
                    counts = pd.Series(
                        [d for d, v in scored], dtype="datetime64[ns]"
                    ).value_counts()
                    row["k_fulfilled_weeks"] = int(counts.ge(k).sum())
                    if cohort == "available":
                        for day in sorted(dates):
                            chosen = {v for d, v in scored if d == day}
                            top_rows.append(
                                {
                                    "experiment": exp,
                                    "date": day,
                                    "selection": label,
                                    "k": k,
                                    "selected": len(chosen),
                                    "fulfilled": len(chosen) == k,
                                    "hit": any((day, v) in gt for v in chosen),
                                }
                            )
                byv = calendar_by_variable(pred)
                for mode, offsets in [("forward", range(5)), ("relaxed", range(-4, 5))]:
                    hits = known = 0
                    for d, v in gt:
                        possible = [d + j * step for j in offsets]
                        found = any((t, v) in pred for t in possible)
                        hits += found
                        known += found or all(t in allowed for t in possible)
                    row[mode + "_recall"] = ratio(hits, known)
                    row[mode + "_censored"] = len(gt) - known
                    model_hits = model_known = 0
                    for d, v in scored:
                        possible = [d - j * step for j in offsets]
                        found = any((t, v) in truth_pairs for t in possible)
                        model_hits += found
                        model_known += found or all(t in dates for t in possible)
                    row[mode + "_precision"] = ratio(model_hits, model_known)
                metric_rows.append(row)
                if label in ("directed", "adjacency"):
                    result[label + "_recall"] = row["strict_recall"]
                    result[label + "_precision"] = row["strict_precision"]
                if label in ("baseline@3", "impact@3"):
                    for m in ("hit_week_rate", "strict_recall", "strict_precision"):
                        result[label + "_" + m] = row[m]
                if cohort == "available":
                    news_by_var = calendar_by_variable(truth_pairs)
                    for anchor, pairs, other in [
                        ("news", gt, byv),
                        ("model", pred, news_by_var),
                    ]:
                        for d, v in sorted(pairs):
                            nearest = distance_record(d, other[v], anchor)
                            support = allowed if anchor == "news" else news_dates
                            temporal_rows.append(
                                dict(
                                    experiment=exp,
                                    selection=label,
                                    anchor=anchor,
                                    date=d,
                                    variable=v,
                                    boundary_4w=any(
                                        d + j * step not in support
                                        for j in range(-4, 5)
                                    ),
                                    **nearest,
                                )
                            )
                    for f in sorted(set(frequencies.values())):
                        pg = {p for p in scored if frequencies[p[1]] == f}
                        tg = {p for p in gt if frequencies[p[1]] == f}
                        frequency_rows.append(
                            {
                                "experiment": exp,
                                "selection": label,
                                "frequency": f,
                                "news_pairs": len(tg),
                                "selected": len(pg),
                                "hits": len(pg & tg),
                                "recall": ratio(len(pg & tg), len(tg)),
                                "precision": ratio(len(pg & tg), len(pg)),
                                "share": ratio(len(pg), len(scored)),
                            }
                        )
            summary_rows.append(result)
    evaluation = pd.DataFrame(summary_rows)
    metrics = pd.DataFrame(metric_rows)
    matching_results = pd.DataFrame(
        temporal_rows,
        columns=[
            "experiment",
            "selection",
            "anchor",
            "date",
            "variable",
            "boundary_4w",
            "previous_match",
            "next_match",
            "previous_distance",
            "next_distance",
            "same_week",
            "nearest_match",
            "nearest_distance",
            "also_nearest",
            "tie",
            "any_observed_match",
        ],
    )
    freq_summary = pd.DataFrame(frequency_rows)
    top_weeks = pd.DataFrame(top_rows)
    dist_bins = []
    for keys, g in matching_results.groupby(["experiment", "selection", "anchor"]):
        valid = g.nearest_distance.dropna()
        for h in [0, 1, 2, 4]:
            hit = g.nearest_distance.abs().le(h)
            support = by_exp[keys[0]] if keys[2] == "news" else news_dates
            complete = g.date.map(
                lambda d, support=support, h=h: all(
                    d + j * step in support for j in range(-h, h + 1)
                )
            )
            known = hit | complete
            dist_bins.append(
                {
                    "experiment": keys[0],
                    "selection": keys[1],
                    "anchor": keys[2],
                    "weeks": h,
                    "hits": hit.sum(),
                    "anchors": len(g),
                    "boundary_or_gap_excluded": (~known).sum(),
                    "fraction": ratio(hit.sum(), known.sum()),
                    "median": valid.median() if len(valid) else np.nan,
                }
            )
    distance_summary = pd.DataFrame(dist_bins)
    return {
        "evaluation": evaluation,
        "metrics": metrics,
        "matching_results": matching_results,
        "freq_summary": freq_summary,
        "top_weeks": top_weeks,
        "distance_summary": distance_summary,
    }


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else np.nan


def _episode_summary(details):
    repeated = details.loc[details.weeks.ge(2)]
    detected = repeated.loc[repeated.detected]
    return {
        "episodes": len(repeated),
        "episodes_detected": int(repeated.detected.sum()),
        "episode_detection_rate": _ratio(repeated.detected.sum(), len(repeated)),
        "episodes_first_two": int(repeated.first_two.sum()),
        "episode_first_two_rate": _ratio(repeated.first_two.sum(), len(repeated)),
        "episodes_missed": int((~repeated.detected).sum()),
        "episodes_all_weeks": int(repeated.all_weeks.sum()),
        "episodes_full_fit_coverage": int(repeated.all_windows_ok.sum()),
        "median_first_hit_delay_detected": detected.first_hit_delay.median(),
        "episodes_previous_week_detected": int(repeated.previous_week_detected.sum()),
    }


def evaluate_episodes(
    truth, evaluation_dates, frequencies, configurations, windows, edges
):
    """Return evaluation tables, scoring each unique date/variable adjacency.

    Precision uses news weeks. Episode metrics use fully contained episodes
    lasting at least two weeks. Edges from unsuccessful windows are excluded.
    """
    calendar = pd.DatetimeIndex(pd.to_datetime(evaluation_dates)).unique().sort_values()
    if len(calendar) == 0:
        raise ValueError("evaluation_dates must contain at least one week")
    names = configurations.configuration.tolist()
    if len(set(names)) != len(names):
        raise ValueError("configuration names must be unique")
    truth = truth[["date", "variable"]].copy()
    truth["date"] = pd.to_datetime(truth.date)
    truth = truth.drop_duplicates().sort_values(["variable", "date"])
    if truth.variable.isna().any() or truth.date.isna().any():
        raise ValueError("truth must have nonmissing dates and variables")
    windows = windows.copy()
    windows["date"] = pd.to_datetime(windows.date)
    if windows.duplicated(["configuration", "date"]).any():
        raise ValueError("windows must have one status per configuration/date")
    edges = edges.copy()
    edges["date"] = pd.to_datetime(edges.date)
    unknown = (set(windows.configuration) | set(edges.configuration)) - set(names)
    if unknown:
        raise ValueError(f"unknown configurations: {sorted(unknown)}")

    week = pd.Timedelta(weeks=1)
    truth["episode_id"] = truth.groupby("variable").date.diff().ne(week).cumsum()
    episode_groups = list(truth.groupby("episode_id", sort=True))
    cohorts = {
        "full": set(calendar),
        "last52": set(calendar[calendar >= calendar.max() - 51 * week]),
    }
    truth_pairs = set(truth[["date", "variable"]].itertuples(index=False, name=None))
    prediction_sets = {}
    success_dates = {}
    for name in names:
        success_dates[name] = set(
            windows.loc[
                windows.configuration.eq(name) & windows.status.eq("ok"), "date"
            ]
        ) & set(calendar)
        selected = edges.loc[
            edges.configuration.eq(name) & edges.date.isin(success_dates[name])
        ]
        prediction_sets[name] = set(
            selected[["date", "variable"]].itertuples(index=False, name=None)
        )

    metrics_rows, frequency_rows, weekly_rows, detail_rows, streak_rows = (
        [],
        [],
        [],
        [],
        [],
    )
    detail_columns = [
        "configuration",
        "cohort",
        "episode_id",
        "variable",
        "frequency",
        "start",
        "end",
        "weeks",
        "matched_weeks",
        "detected",
        "first_hit_date",
        "first_hit_delay",
        "first_two",
        "all_weeks",
        "successful_windows",
        "all_windows_ok",
        "previous_week_available",
        "previous_week_detected",
        "touches_evaluation_boundary",
    ]
    for cohort, dates in cohorts.items():
        cohort_truth = {pair for pair in truth_pairs if pair[0] in dates}
        news_dates = {date for date, _ in cohort_truth}
        contained = [
            (number, group)
            for number, group in episode_groups
            if set(group.date).issubset(dates)
        ]
        for name in names:
            predictions = {
                pair for pair in prediction_sets[name] if pair[0] in news_dates
            }
            matched = predictions & cohort_truth
            metadata = {"configuration": name, "cohort": cohort}
            for date in sorted(dates):
                gt = {variable for day, variable in cohort_truth if day == date}
                pred = {
                    variable for day, variable in prediction_sets[name] if day == date
                }
                weekly_rows.append(
                    {
                        **metadata,
                        "date": date,
                        "has_news": bool(gt),
                        "window_ok": date in success_dates[name],
                        "truth_pairs": len(gt),
                        "selected": len(pred),
                        "matched": len(gt & pred),
                        "recall": _ratio(len(gt & pred), len(gt)),
                        "precision": _ratio(len(gt & pred), len(pred))
                        if gt
                        else np.nan,
                    }
                )
            current_details = []
            for episode_id, group in contained:
                variable = group.variable.iloc[0]
                episode_dates = group.date.tolist()
                hits = [
                    date
                    for date in episode_dates
                    if (date, variable) in prediction_sets[name]
                ]
                start, end = episode_dates[0], episode_dates[-1]
                first_delay = (hits[0] - start).days // 7 if hits else np.nan
                detail = {
                    **metadata,
                    "episode_id": episode_id,
                    "variable": variable,
                    "frequency": frequencies.get(variable, "unknown"),
                    "start": start,
                    "end": end,
                    "weeks": len(episode_dates),
                    "matched_weeks": len(hits),
                    "detected": bool(hits),
                    "first_hit_date": hits[0] if hits else pd.NaT,
                    "first_hit_delay": first_delay,
                    "first_two": bool(hits) and first_delay <= 1,
                    "all_weeks": len(hits) == len(episode_dates),
                    "successful_windows": sum(
                        date in success_dates[name] for date in episode_dates
                    ),
                    "all_windows_ok": all(
                        date in success_dates[name] for date in episode_dates
                    ),
                    "previous_week_available": start - week in success_dates[name],
                    "previous_week_detected": (start - week, variable)
                    in prediction_sets[name],
                    "touches_evaluation_boundary": start <= calendar.min()
                    or end >= calendar.max(),
                }
                current_details.append(detail)
                detail_rows.append(detail)
            details = pd.DataFrame(current_details, columns=detail_columns)
            for column in (
                "detected",
                "first_two",
                "all_weeks",
                "all_windows_ok",
                "previous_week_detected",
            ):
                details[column] = details[column].astype(bool)
            status = windows.loc[
                windows.configuration.eq(name) & windows.date.isin(dates)
            ]
            metrics_rows.append(
                {
                    **metadata,
                    "start": min(dates),
                    "end": max(dates),
                    "planned_windows": len(dates),
                    "successful_windows": len(success_dates[name] & dates),
                    "unsuccessful_or_missing_windows": len(dates - success_dates[name]),
                    "missing_windows": len(dates - set(status.date)),
                    "news_weeks": len(news_dates),
                    "truth_pairs": len(cohort_truth),
                    "truth_pairs_on_successful_windows": sum(
                        day in success_dates[name] for day, _ in cohort_truth
                    ),
                    "matched": len(matched),
                    "selected": len(predictions),
                    "adjacency_recall": _ratio(len(matched), len(cohort_truth)),
                    "adjacency_precision": _ratio(len(matched), len(predictions)),
                    "candidates_per_news_week": _ratio(
                        len(predictions), len(news_dates)
                    ),
                    "hit_week_rate": _ratio(
                        len({day for day, _ in matched}), len(news_dates)
                    ),
                    **_episode_summary(details),
                }
            )
            for frequency in sorted(set(frequencies.values()) | {"unknown"}):
                gt = {
                    pair
                    for pair in cohort_truth
                    if frequencies.get(pair[1], "unknown") == frequency
                }
                pred = {
                    pair
                    for pair in predictions
                    if frequencies.get(pair[1], "unknown") == frequency
                }
                if not gt and not pred:
                    continue
                frequency_rows.append(
                    {
                        **metadata,
                        "frequency": frequency,
                        "truth_pairs": len(gt),
                        "selected": len(pred),
                        "matched": len(gt & pred),
                        "adjacency_recall": _ratio(len(gt & pred), len(gt)),
                        "adjacency_precision": _ratio(len(gt & pred), len(pred)),
                        **_episode_summary(
                            details.loc[details.frequency.eq(frequency)]
                        ),
                    }
                )
            for length, sub in details.groupby(details.weeks.clip(upper=5)):
                count = int(sub.weeks.sum())
                hits = int(sub.matched_weeks.sum())
                streak_rows.append(
                    {
                        **metadata,
                        "total_episode_length": "5+" if length == 5 else str(length),
                        "episodes": len(sub),
                        "truth_pairs": count,
                        "matched": hits,
                        "adjacency_recall": _ratio(hits, count),
                    }
                )

    metrics = pd.DataFrame(metrics_rows)
    episode_details = pd.DataFrame(detail_rows, columns=detail_columns)
    pair_changes, episode_changes = [], []
    for cohort, dates in cohorts.items():
        gt = {pair for pair in truth_pairs if pair[0] in dates}
        for reference in ("e01_alpha05", "hac_uniform"):
            if reference not in names:
                continue
            reference_hits = prediction_sets[reference] & gt
            for name in names:
                if name == reference:
                    continue
                hits = prediction_sets[name] & gt
                pair_changes.append(
                    {
                        "configuration": name,
                        "reference": reference,
                        "cohort": cohort,
                        "gained_truth_pairs": len(hits - reference_hits),
                        "lost_truth_pairs": len(reference_hits - hits),
                        "retained_truth_pairs": len(hits & reference_hits),
                        "net_truth_pairs": len(hits) - len(reference_hits),
                    }
                )
                ref = episode_details.loc[
                    episode_details.configuration.eq(reference)
                    & episode_details.cohort.eq(cohort)
                    & episode_details.weeks.ge(2)
                ].set_index("episode_id")
                new = episode_details.loc[
                    episode_details.configuration.eq(name)
                    & episode_details.cohort.eq(cohort)
                    & episode_details.weeks.ge(2)
                ].set_index("episode_id")
                for episode_id, row in new.iterrows():
                    old = ref.loc[episode_id]
                    episode_changes.append(
                        {
                            "configuration": name,
                            "reference": reference,
                            "cohort": cohort,
                            "episode_id": episode_id,
                            "variable": row.variable,
                            "start": row.start,
                            "end": row.end,
                            "weeks": row.weeks,
                            "reference_detected": old.detected,
                            "detected": row.detected,
                            "gained": row.detected and not old.detected,
                            "lost": old.detected and not row.detected,
                            "first_two_gained": row.first_two and not old.first_two,
                            "first_two_lost": old.first_two and not row.first_two,
                            "reference_first_hit_delay": old.first_hit_delay,
                            "first_hit_delay": row.first_hit_delay,
                        }
                    )
    episode_changes = pd.DataFrame(
        episode_changes,
        columns=[
            "configuration",
            "reference",
            "cohort",
            "episode_id",
            "variable",
            "start",
            "end",
            "weeks",
            "reference_detected",
            "detected",
            "gained",
            "lost",
            "first_two_gained",
            "first_two_lost",
            "reference_first_hit_delay",
            "first_hit_delay",
        ],
    )
    episode_delta = (
        episode_changes.groupby(["reference", "configuration", "cohort"], sort=False)[
            ["gained", "lost", "first_two_gained", "first_two_lost"]
        ]
        .sum()
        .reset_index()
    )
    return {
        "episode_delta": episode_delta,
        "metrics": metrics,
        "frequency_metrics": pd.DataFrame(frequency_rows),
        "weekly_metrics": pd.DataFrame(weekly_rows),
        "episode_details": episode_details,
        "streak_metrics": pd.DataFrame(streak_rows),
        "pair_changes": pd.DataFrame(pair_changes),
        "episode_changes": episode_changes,
    }
