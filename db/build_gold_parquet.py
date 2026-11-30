# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/gold.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_gold_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [  # = sheet tab '금 요인 빈도' (col_name frequency >= Q3 in the gold answer tab, by frequency, 2026-11-30, 20차)
    "fed_h10_nominal_broad_dollar_index_daily",
    "Macro_FRED_US_10Y_Treasury_Yield",
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel",
    "Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury",
    "Com_WGC_Weekly_Gold_ETF_Global_Inflows_Net_Flows_USD",
    "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons__release_actual",
    "Com_Econ_US_cpi_mom__release_actual",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit__release_actual",
    "Com_WGC_Weekly_Gold_ETF_Net_Flows_USD",
    "Com_Home_Treasury_Gov_Daily_Treasury_Real_Yield_Curve_Rates_10_Year_TIPS",
    "Macro_DOL_US_Initial_Claims_SA_Persons",
    "Com_BLS_PPI_Final_Demand_MoM_Pct__release_actual",
    "Macro_PBOC_China_Gold_Reserves_Million_Troy_Ounces__release_actual",
    "Com_Econ_US_retail_sales_mom__release_actual",
    "Com_Econ_US_cpi_yoy__release_actual",
    "Com_Econ_US_ism_manufacturing_pmi_official__release_actual",
]
EXTRA = [  # consensus for rate variables: notebook scatter x = actual - forecast (2026-11-30)
    "Com_Econ_US_cpi_mom__release_forecast",
    "Com_Econ_US_retail_sales_mom__release_forecast",
]

if __name__ == "__main__":
    build("gold", COLUMNS + EXTRA)
