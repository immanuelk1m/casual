# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/corn.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_corn_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [  # = sheet tab '옥수수 요인 빈도' (col_name frequency >= Q3 in the corn answer tab, by frequency, 2026-11-30); wheat_front comes from fronts
    "fed_h10_nominal_broad_dollar_index_daily",
    "Oil_EIA_Cushing_WTI_Spot_Price_Daily_USD_Per_Barrel",
    "Com_USDA_WASDE_U_S_Corn_Ending_Stocks_Latest_Projected_Level",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_CORN_Unmilled_401_Weekly_Net_Sales__release_actual",
    "Com_Barchart_Cash_National_Soybean_Index",
    "Com_USDA_WASDE_U_S_Corn_Production_Latest_Projected_Level",
    "Com_EIA_Oil_Weekly_U_S_Oxygenate_Plant_Production_Of_Fuel_Ethanol_Thousand_Barrels_Per_Day",
    "Com_USDA_AMS_Grains_Inspected_And_Or_Weighed_For_Export_CORN_Current_Week",
    "Com_USDA_WASDE_World_Corn_Ending_Stocks_Latest_Projected_Level",
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_USDA_WASDE_U_S_Corn_Exports_Latest_Projected_Level",
    "Com_USDA_WASDE_U_S_Corn_Yield_Latest_Projected_Level",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Of_Fuel_Ethanol_Thousand_Barrels",
    "Com_Conab_Brazil_Corn_Production_Estimate_Million_Tonnes",
]

if __name__ == "__main__":
    build("corn", COLUMNS, fronts=("wheat",))  # wheat_front: CBOT SRW wheat
