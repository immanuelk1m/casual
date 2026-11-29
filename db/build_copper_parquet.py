# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/copper.parquet from the local `commodity` DB.

Week key = Sunday. A row lands on the first Sunday on/after its anchor:
M/Q rows anchor at the reference-period end (A: month end, Jan-1 rows year end), everything else (D/W/EVENT,
dt_basis=publication) at dt. Daily series take the week's last value (aligned with the
Friday-close copper return; GPR stays a weekly mean); other rows in a week are averaged, then LOCF.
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

COLUMNS = [
    # original 28 exogenous columns (order kept)
    "fed_h10_nominal_broad_dollar_index_daily", "Com_Westmetall_LME_Copper_Stock",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit", "Com_EPU_Gpr_Daily_Gprd", "Com_SHFE_Cu_Inv",
    "Com_ICSG_Cu_refined_balance",
    "Com_CFTC_Disaggregated_Combined_Copper_Managed_Money_Net_Long_Positions_All",
    "Com_Econ_CN_pmi_mfg", "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel", "Com_Copper_Import_China",
    "Com_Econ_CN_industrial_prod_yoy", "Com_Econ_US_cpi_mom__release_actual", "Com_CME_Cu_inv",
    "Com_Econ_US_ism_manufacturing_pmi_official", "Com_RealEstateDev_Investment_YoY_China",
    "Com_ICSG_Cu_stock_change", "Com_Copper_Prod_Peru_gov", "Com_ICSG_Cu_refined_usage",
    "Com_INE_Chile_Copper_Mine_Production_TMF", "Com_Cochilco_Escondida_Copper_Production",
    "Com_IvanhoeMines_Kamoa_Kakula_Quarterly_Copper_In_Concentrate_Produced_Tonnes",
    "lme_daily_copper_cancelled_warrant_tonnes", "Com_Codelco_Own_Copper_Production_YTD_KTMF",
    "Com_Fed_H10_EX_CNY_USD",
    "Com_Cochilco_Chile_Copper_Mine_Production_CodelcoElTeniente_Monthly_kMT_Cu",
    "Com_NBS_China_Industrial_Enterprises_Total_Profits_YTD_YoY_Pct",
]
EXTRA = [  # added 2026-11-27 (docs/issue_copper.md)
    # release-dated actuals (dt = official release day); new twins start 2019-10 reference periods (2026-11-28 backfill)
    *(f"{c}__release_actual" for c in [
        "Com_ICSG_Cu_refined_balance", "Com_ICSG_Cu_stock_change", "Com_ICSG_Cu_refined_usage",
        "Com_Copper_Import_China", "Com_NBS_China_Industrial_Enterprises_Total_Profits_YTD_YoY_Pct",
        "Com_RealEstateDev_Investment_YoY_China", "Com_INE_Chile_Copper_Mine_Production_TMF",
        "Com_Cochilco_Escondida_Copper_Production",
        "Com_Cochilco_Chile_Copper_Mine_Production_CodelcoElTeniente_Monthly_kMT_Cu",
        "Com_Copper_Prod_Peru_gov", "Com_Codelco_Own_Copper_Production_YTD_KTMF",
        "Com_IvanhoeMines_Kamoa_Kakula_Quarterly_Copper_In_Concentrate_Produced_Tonnes",
    ]),
    "Com_Econ_US_nonfarm_payrolls__release_actual", "Com_Econ_US_ism_pmi__release_actual",
    "Com_Econ_CN_pmi_mfg__release_actual", "Com_Econ_CN_industrial_prod_yoy__release_actual",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit__release_actual",  # FOMC announcement days, holds included
    # consensus (surprise = __release_actual - __release_forecast)
    "Com_Econ_US_nonfarm_payrolls__release_forecast", "Com_Econ_US_cpi_mom__release_forecast",
    "Com_Econ_US_ism_pmi__release_forecast", "Com_Econ_CN_pmi_mfg__release_forecast",
    "Com_Econ_CN_industrial_prod_yoy__release_forecast",
    # Fed rate expectation (fed funds futures history is paywalled -> 2Y Treasury)
    "Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury",
    # missing variables: Caixin (ex-HSBC, now RatingDog) mfg PMI, LME live warrants
    "Com_PMI_Manufacturing_HSBC_China", "lme_daily_copper_live_warrants_tonnes",
    # answer remap targets, round 10 (2026-11-28)
    "Com_GACC_Copper_Ores_And_Concentrates_Major_Import_Commodities_In_Quantity_And_Value_Current_Month_Quantity",
    "Com_SMM_China_Copper_Cathode_Social_Inventory_Major_Regions_MT", "Com_LME_Cu_Spread",
    "Com_HousePrice_YoY_China", "Com_Econ_US_cpi_yoy", "Com_Econ_US_core_cpi_mom__release_actual",
    "Com_Fed_H10_Federalreserve_Gov_H10_EX_EUR_USD",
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


def build(name: str, cols: list[str]) -> None:
    """Write db/<name>.parquet (or argv[1]): <name>_front, <name>_front_pct + cols."""
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name(f"{name}.parquet")
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        front = pd.read_sql(
            f"select week_end as dt, close as {name}_front, 100*pct as {name}_front_pct "
            "from raw.futures_front_weekly where commodity=%s and week_end >= %s order by 1",
            con, params=(name, START), parse_dates=["dt"]).set_index("dt")
        meta = pd.read_sql(
            "select col_name, update_freq, frequency_detail->>'dt_basis' = 'publication' as pub "
            "from value_manifest where col_name = any(%s)", con, params=(cols,)).set_index("col_name")
        missing = set(cols) - set(meta.index)
        assert not missing, f"not in value_manifest: {sorted(missing)}"
        vals = pd.read_sql("select col_name, dt, value from value where col_name = any(%s) and dt >= %s order by col_name, dt",
                           con, params=(cols, DATA_START), parse_dates=["dt"])
    out = front.copy()
    for c in cols:
        df = vals[vals.col_name == c]
        df = df.assign(week=week_end(anchor(df, meta.at[c, "update_freq"], bool(meta.at[c, "pub"]))))
        daily_close = meta.at[c, "update_freq"] == "D" and not meta.at[c, "pub"] and c not in MEAN_DAILY
        s = df.groupby("week").value.agg("last" if daily_close else "mean")
        out[c] = s.reindex(s.index.union(out.index)).ffill().reindex(out.index)
        if c.endswith("__release_actual"):
            out[f"{c}__is_release"] = out.index.isin(s.index).astype(int)
    out.reset_index().to_parquet(out_path, index=False)
    print(f"{out_path}: {out.shape[0]} weeks x {out.shape[1]} cols, {out.index.min().date()}~{out.index.max().date()}")


if __name__ == "__main__":
    build("copper", COLUMNS + [c for c in EXTRA if c not in COLUMNS])
