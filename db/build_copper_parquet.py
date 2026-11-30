# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/copper.parquet from the local `commodity` DB.

Week key = Sunday. A row lands on the first Sunday on/after its anchor:
M/Q rows anchor at the reference-period end (A: month end, Jan-1 rows year end), everything else (D/W/EVENT,
dt_basis=publication) at dt. W rows (non-publication) then move `weekly_lag_nominal` weeks later, to the
release week (dt is the reporting-period end). Daily series take the week's last value (aligned with the
Friday-close copper return; GPR stays a weekly mean for corn/gold, copper takes its last value too); `__release_actual` takes the week's last release; other rows in a week are averaged, then LOCF.
Every `__release_actual` column gets a `<col>__is_release` 0/1 column: 1 if a release fell in week t.
Run: uv run db/build_copper_parquet.py [out.parquet]
"""
import sys
import warnings
from pathlib import Path

import pandas as pd
import psycopg

START = "2015-01-04"  # first week_end
DATA_START = "2015-01-01"  # rows before this are ignored (no carry-in)
warnings.filterwarnings("ignore")  # pandas read_sql on a raw psycopg connection

COLUMNS = [  # col_name frequency >= Q3(9) in the copper answer sheet, by frequency (2026-11-29); M vars and the FOMC target (round 19) use release-dated twins
    "fed_h10_nominal_broad_dollar_index_daily", "Com_Westmetall_LME_Copper_Stock",
    "Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury", "Com_SHFE_Cu_Inv",
    "Com_EPU_Gpr_Daily_Gprd", "lme_daily_copper_live_warrants_tonnes", "Com_PMI_Manufacturing_HSBC_China__release_actual",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel", "Com_Econ_CN_pmi_mfg__release_actual", "Com_CME_Cu_inv",
    "Com_Copper_Import_China__release_actual", "Com_Fed_H10_EX_CNY_USD", "Com_Econ_CN_industrial_prod_yoy__release_actual",
    "Macro_FRED_US_10Y_Treasury_Yield", "Com_Copper_Prod", "Com_FRED_Federal_Funds_Target_Range_Upper_Limit__release_actual",
    "Com_CFTC_Disaggregated_Combined_Copper_Managed_Money_Net_Long_Positions_All",
    "Com_Econ_US_gdp_qoq__release_actual", "Com_Econ_US_retail_sales_mom__release_actual",
    "Com_Copper_Prod_Peru_gov__release_actual", "Com_Econ_US_ppi_yoy__release_actual", "Com_ICSG_Cu_mine_prod_conc_sxew",
    "Com_NBS_China_Industrial_Enterprises_Total_Profits_YTD_YoY_Pct__release_actual", "Com_Petronet_Daily_Crude_Brent_Spot_USD_BBL",
]
EXTRA = [  # consensus for rate variables: notebook scatter x = actual - forecast (2026-11-30)
    "Com_Econ_CN_industrial_prod_yoy__release_forecast", "Com_Econ_US_gdp_qoq__release_forecast",
    "Com_Econ_US_retail_sales_mom__release_forecast", "Com_Econ_US_ppi_yoy__release_forecast",
]
MEAN_DAILY = {"Com_EPU_Gpr_Daily_Gprd"}  # article-count index: weekly mean; other daily series use the week's last value


def week_end(dates: pd.Series) -> pd.Series:
    return dates + pd.to_timedelta((6 - dates.dt.dayofweek) % 7, unit="D")


def anchor(df: pd.DataFrame, freq: str, publication: bool) -> pd.Series:
    if freq == "A" and not publication:  # Jan-1 dt = (marketing) year -> year end; else survey month -> month end
        return (df.dt + pd.offsets.MonthEnd(0)).where(df.dt.dt.month != 1, df.dt + pd.offsets.YearEnd(0))
    if publication or freq not in ("M", "Q"):
        return df.dt
    return (df.dt + (pd.offsets.QuarterEnd(0) if freq == "Q" else pd.offsets.MonthEnd(0)))


def build(name: str, cols: list[str], fronts: tuple[str, ...] = (), mean_daily=MEAN_DAILY) -> None:
    """Write db/<name>.parquet (or argv[1]): <name>_front, <name>_front_pct + cols (+ <f>_front close of other `fronts`)."""
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name(f"{name}.parquet")
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        front = pd.read_sql(
            f"select week_end as dt, close as {name}_front, 100*pct as {name}_front_pct "
            "from raw.futures_front_weekly where commodity=%s and week_end >= %s order by 1",
            con, params=(name, START), parse_dates=["dt"]).set_index("dt")
        for f in fronts:  # other commodities' front-month weekly close (raw.futures_front_weekly)
            front[f"{f}_front"] = pd.read_sql(
                "select week_end as dt, close from raw.futures_front_weekly where commodity=%s and week_end >= %s",
                con, params=(f, START), parse_dates=["dt"]).set_index("dt").close
        meta = pd.read_sql(
            "select col_name, update_freq, frequency_detail->>'dt_basis' = 'publication' as pub, "
            "coalesce(weekly_lag_nominal, 0) as lag "
            "from value_manifest where col_name = any(%s)", con, params=(cols,)).set_index("col_name")
        missing = set(cols) - set(meta.index)
        assert not missing, f"not in value_manifest: {sorted(missing)}"
        vals = pd.read_sql("select col_name, dt, value from value where col_name = any(%s) and dt >= %s order by col_name, dt",
                           con, params=(cols, DATA_START), parse_dates=["dt"])
    out = front.copy()
    for c in cols:
        df = vals[vals.col_name == c]
        df = df.assign(week=week_end(anchor(df, meta.at[c, "update_freq"], bool(meta.at[c, "pub"]))))
        if meta.at[c, "update_freq"] == "W" and not meta.at[c, "pub"]:
            df["week"] += pd.Timedelta(weeks=int(meta.at[c, "lag"]))
        daily_close = meta.at[c, "update_freq"] == "D" and not meta.at[c, "pub"] and c not in mean_daily
        last = daily_close or c.endswith("__release_actual")  # 2+ releases in a week (FAS catch-up): latest report
        s = df.groupby("week").value.agg("last" if last else "mean")
        out[c] = s.reindex(s.index.union(out.index)).ffill().reindex(out.index)
        if c.endswith("__release_actual"):
            out[f"{c}__is_release"] = out.index.isin(s.index).astype(int)
    out.reset_index().to_parquet(out_path, index=False)
    print(f"{out_path}: {out.shape[0]} weeks x {out.shape[1]} cols, {out.index.min().date()}~{out.index.max().date()}")


if __name__ == "__main__":
    # copper: GPR also takes the week's last value (round 16, 2026-11-29: answer GPR rows were judged on it)
    build("copper", COLUMNS + EXTRA, mean_daily=set())
