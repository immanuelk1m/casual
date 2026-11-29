# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/gold.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_gold_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [
    # original 25 exogenous columns (order kept)
    "fed_h10_nominal_broad_dollar_index_daily", "Com_EPU_Gpr_Daily_Gprd",
    "Com_WGC_Gold_Demand_Trends_Central_Bank_Net_Purchases_Tonnes", "Macro_FRED_US_10Y_Treasury_Yield",
    "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel", "Com_Econ_US_cpi_mom__release_actual",
    "Macro_PBOC_China_Gold_Reserves_Million_Troy_Ounces",
    "Com_Home_Treasury_Gov_Daily_Treasury_Real_Yield_Curve_Rates_10_Year_TIPS",
    "Com_WGC_Weekly_Gold_ETF_Global_Inflows_Net_Flows_USD", "Com_WGC_Weekly_Gold_ETF_Net_Flows_USD",
    "Macro_BEA_PCE_Price_Index_MoM_Pct", "Macro_DOL_US_Initial_Claims_SA_Persons",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit", "Com_WGC_Gold_Demand_Trends_Investment_Demand_Tonnes",
    "Com_Econ_US_retail_sales_mom__release_actual", "Com_Econ_US_ism_manufacturing_pmi_official",
    "Com_Econ_US_cpi_yoy", "Macro_FRED_US_5Y5Y_Forward_Inflation_Expectation_Rate", "barchart_com.SPX",
    "Com_BLS_PPI_Final_Demand_MoM_Pct", "Com_Econ_US_real_gdp_qoq_annual_rate", "Com_Econ_US_gdp_qoq__release_actual",
    "Com_Econ_US_michigan_sentiment", "Com_Econ_US_cb_consumer",
]
EXTRA = [  # added 2026-11-28 (docs/issue_gold.md)
    # release-dated actuals that already exist in the DB
    "Com_Econ_US_nonfarm_payrolls__release_actual", "Com_Econ_US_ism_pmi__release_actual",
    "Com_Econ_US_unemployment__release_actual",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit__release_actual",  # FOMC announcement days, holds included
    # consensus (surprise = __release_actual - __release_forecast)
    "Com_Econ_US_nonfarm_payrolls__release_forecast", "Com_Econ_US_cpi_mom__release_forecast",
    "Com_Econ_US_retail_sales_mom__release_forecast", "Com_Econ_US_gdp_qoq__release_forecast",
    "Com_Econ_US_ism_pmi__release_forecast", "Com_Econ_US_unemployment__release_forecast",
    # answer-sheet variables with >=10 rows missing from parquet
    "Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury",
    "Macro_Census_M3ADV_Durable_Goods_New_Orders_MoM_Pct_SA", "Com_BLS_CPI_All_Items_US_MoM_Pct",
    "Com_LBMA_Silver_Price_USD_V_0", "Com_BLS_CPS_Unemployment_Rate_Pct",
    "Com_ECB_Deposit_Facility_Date_Of_Changes_Raw_Data_Level", "Com_CME_Group_COMEX_Gold_Open_Interest",
    "Com_Econ_UK_interest_rate", "Com_CME_Group_COMEX_Gold_Total_Volume",
    "Macro_PhiladelphiaFed_MBOS_General_Activity_Current_Index",
    "Com_WGC_Central_Banks_Dashboard_Russia_Gold_Reserves_Tonnes",
    "Macro_Census_NRC_Housing_Starts_SAAR_Thousand_Units",
    "Macro_NYFed_Empire_State_General_Business_Conditions_Index", "Com_Fed_H10_EX_CNY_USD",
    "Auto_unctadstat_unctad_org_ucpi__unctad_ucpi_monthly_all_groups_index_2015",
    "Com_EPU_Epu_Gepu_Current", "Auto_investing_com_economic__99",
]

if __name__ == "__main__":
    build("gold", COLUMNS + [c for c in EXTRA if c not in COLUMNS])
