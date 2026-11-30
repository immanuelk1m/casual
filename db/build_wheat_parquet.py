# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/wheat.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_wheat_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [  # = sheet tab '밀 요인 빈도' (col_name frequency >= Q3 in the 밀 answer tab, by frequency, 2026-11-30, 20차)
    "fed_h10_nominal_broad_dollar_index_daily",
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_ALL_WHEAT_107_Weekly_Net_Sales",
    "Com_Petronet_Daily_Crude_WTI_Spot_USD_BBL",
    "Com_USDA_NASS_QuickStats_WHEAT_WINTER_Condition_Good_Excellent_Percent",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_ALL_WHEAT_107_Weekly_Export",
    "Com_Barchart_Cash_National_Corn_Index",
    "Com_USDM_AgInDrought_Winter_Wheat_Production_D1_D4_Pct",
    "Com_USDA_WASDE_U_S_Wheat_Ending_Stocks_Latest_Projected_Level",
    "Com_USDA_WASDE_U_S_Wheat_Production_Latest_Projected_Level",
    "Com_USDA_WASDE_World_Wheat_Ending_Stocks_Latest_Projected_Level",
    "Com_USDA_NASS_QuickStats_WHEAT_WINTER_Harvest_Progress_Percent",
    "Com_USDA_NASS_QuickStats_WHEAT_SPRING_EXCL_DURUM_Condition_Good_Excellent_Percent",
    "Com_USDA_WASDE_World_Wheat_Production_Latest_Projected_Level",
    "Com_USDA_WASDE_Russia_Wheat_Exports_Latest_Projected_MMT",
    "Com_USDA_AMS_Grains_Inspected_And_Or_Weighed_For_Export_WHEAT_Current_Week",
    "Com_EC_Cereals_TAXUD_Exports_Common_Wheat_Weekly_Flow_Tonnes",
    "Com_USDA_WASDE_Russia_Wheat_Production_Latest_Projected_MMT",
    "mcx_russia_wheat_export_duty_rub_t",
    "Food_IGC_GMR_World_Wheat_Production_Current_Forecast_MMT",
    "mcx_russia_wheat_export_indicative_price_fob_novorossiysk_usd_t",
    "Com_USDA_NASS_QuickStats_WHEAT_SPRING_EXCL_DURUM_PROGRESS_MEASURED_IN_PCT_PLANTED",
    "Com_USDA_NASS_Quickstats_WHEAT_STOCKS_Measured_IN_BU__release_actual",
]

if __name__ == "__main__":
    build("wheat", COLUMNS)
