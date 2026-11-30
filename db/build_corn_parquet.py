# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/corn.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_corn_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [
    # original 26 exogenous columns (order kept)
    "fed_h10_nominal_broad_dollar_index_daily",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_CORN_Unmilled_401_Weekly_Net_Sales",
    "Com_EPU_Gpr_Daily_Gprd", "Com_USDA_WASDE_U_S_Corn_Ending_Stocks_Latest_Projected_Level",
    "Oil_EIA_Cushing_WTI_Spot_Price_Daily_USD_Per_Barrel", "Com_WorldBank_CMO_Monthly_Price_WheatUsSrw",
    "Com_USDA_WASDE_U_S_Corn_Production_Latest_Projected_Change_From_Previous_Release",
    "Com_WorldBank_CMO_Monthly_Price_Soybeans", "Com_Conab_Brazil_Corn_Production_Estimate_Million_Tonnes",
    "Com_USDA_WASDE_U_S_Corn_Production_Latest_Projected_Level",
    "Com_USDA_WASDE_World_Corn_Ending_Stocks_Latest_Projected_Level",
    "Com_EIA_Oil_Weekly_U_S_Oxygenate_Plant_Production_Of_Fuel_Ethanol_Thousand_Barrels_Per_Day",
    "Com_USDA_NASS_QuickStats_Corn_June_Acreage_Acres", "Com_USDA_NASS_Quickstats_CORN_GRAIN_STOCKS_Measured_IN_BU",
    "Com_USDA_AMS_Grains_Inspected_And_Or_Weighed_For_Export_CORN_Current_Week",
    "Com_USDA_NASS_Quickstats_CORN_Progress_Measured_IN_PCT_Planted",
    "Com_USDA_WASDE_U_S_Corn_Exports_Latest_Projected_Level",
    "Com_USDA_NASS_QuickStats_CORN_FOR_FUEL_ALCOHOL_USAGE_MEASURED_IN_BU",
    "Com_USDA_NASS_QuickStats_Corn_Grain_Sales_Pct_Of_Marketing_Year",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Of_Fuel_Ethanol_Thousand_Barrels",
    "nass_weekly_crop_progress_corn_harvested_18_states_pct", "Com_USDA_NASS_Prospective_Plantings_CORN_ACRES_Planted",
    "Com_MDIC_ComexStat_Brazil_Corn_Exports_Million_Tonnes",
    "Com_USDA_WASDE_World_Corn_Production_Latest_Projected_Level",
    "conab_weekly_brazil_safrinha_corn_planting_progress_pct",
]
EXTRA = [  # added 2026-11-28 (docs/issue_corn.md): answer-sheet variables with >=10 rows missing from parquet
    "Com_USDA_WASDE_U_S_Corn_Yield_Latest_Projected_Level",
    "Com_EC_Cereals_Exports_And_Imports_Data_Customs_Surveillance_Imports_Maize",
    "Com_USDA_NASS_QuickStats_CORN_CONDITION_MEASURED_IN_PCT_GOOD_EXCELLENT",
    "Com_NASS_Crop_Progress_Corn_Condition_18_States_Good_Excellent_Pct",
    "Com_WorldBank_CMO_Monthly_Index_Energy",
    "Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury",
    "Com_CME_Group_Corn_Open_Interest",
    "Com_CFTC_Commitments_Of_Traders_Legacy_Report_CORN_Chicago_BOARD_OF_TRADE_Commercial_Long_Positions_All",
    # round 5 (2026-11-29): World Bank monthly soybean price rows -> daily cash index; FAS net sales with actual release dates
    "Com_Barchart_Cash_National_Soybean_Index",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_CORN_Unmilled_401_Weekly_Net_Sales__release_actual",
    # round 5 remap targets (codex, docs/issue_corn.md 5차)
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_CORN_Unmilled_401_Total_Commitments",
    "Com_USDA_FAS_ESR_401_Standard_AccumulatedExport_MT", "Com_USDA_FAS_ESR_401_Standard_NextYearOutstandingSales_MT",
    "Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel", "Com_Barchart_Cash_Soft_Red_Wheat_Index",
    # release-dated twins of M/Q/A variables (2026-11-29, docs/release_dates_monthly.csv)
    "Com_USDA_NASS_Quickstats_CORN_GRAIN_STOCKS_Measured_IN_BU__release_actual",
    "Com_USDA_NASS_QuickStats_Corn_June_Acreage_Acres__release_actual",
    "Com_USDA_NASS_Prospective_Plantings_CORN_ACRES_Planted__release_actual",
    "Com_WorldBank_CMO_Monthly_Price_WheatUsSrw__release_actual",
    "Com_WorldBank_CMO_Monthly_Price_Soybeans__release_actual",
    "Com_WorldBank_CMO_Monthly_Index_Energy__release_actual",
    "Com_MDIC_ComexStat_Brazil_Corn_Exports_Million_Tonnes__release_actual",
    "Com_USDA_NASS_QuickStats_CORN_FOR_FUEL_ALCOHOL_USAGE_MEASURED_IN_BU__release_actual",
    "Com_USDA_NASS_QuickStats_Corn_Grain_Sales_Pct_Of_Marketing_Year__release_actual",
    # FAS PSD annual (US production/consumption, world consumption, China imports) removed 2026-11-29: 0 answer rows, no vintage history
    # 2026-11-30: every remaining answer-sheet col_name not yet in parquet (docs/issue_corn.md)
    "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons__release_actual",
    "Com_Barchart_US_Corn_Basis_Index",
    "Com_Bolsa_de_Cereales_Argentina_Commercial_Grain_Maize_Planting_Progress_Pct",
    "Com_Census_US_Total_Ethanol_Exports_Million_Gallons__release_actual",
    "Com_Conab_Brazil_Corn_Second_Season_Production_Estimate_Million_Tonnes",
    "Com_Conab_Brazil_Soybean_Harvest_Progress_Pct",
    "Com_EC_Cereals_Exports_And_Imports_Data_Customs_Surveillance_Exports_Maize",
    "Com_EIA_Daily_New_York_Harbor_No_2_Heating_Oil_Spot_Price_FOB_USD_Per_Gallon",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Excluding_SPR_Of_Crude_Oil_Weekly_Difference_Million_Barrels",
    "Com_Econ_CN_gdp_yoy__release_actual",
    "Com_Econ_US_retail_sales_mom__release_actual",
    "Com_Esmis_Nal_Usda_Cattle_On_Feed_Placements_By_Month_And_Year_1_000_Capacity_Feedlots_US__release_actual",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit",
    "Com_Fed_H10_EX_BRL_USD",
    "Com_Franceagrimer_Fr_Balance_Sheet_FranceAgriMer_French_Grain_Maize_Market_Ending_Stocks_Forecast",
    "Com_LBMA_Silver_Price_USD_V_0",
    "Com_NASS_Crop_Progress_Winter_Wheat_Condition_18_States_Good_Excellent_Pct",
    "Com_NBS_China_Pork_Production_YTD_10K_Tonnes__release_actual",
    "Com_Petronet_Daily_Crude_WTI_Spot_USD_BBL",
    "Com_StatCan_Statistics_Canada_Table_32_10_0359_01_Corn_For_Grain_Seeded_Area_Canada__release_actual",
    "Com_UN_Comtrade_Monthly_Ukraine_Exports_Of_HS_1005_Maize_Corn_Partner_World_Net_Weight__release_actual",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_ALL_WHEAT_107_Weekly_Net_Sales",
    "Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_Soybeans_801_Weekly_Export",
    "Com_USDA_NASS_QuickStats_HOGS_INVENTORY_TOTAL_NATIONAL__release_actual",
    "Com_USDA_NASS_Quickstats_Soybeans_Progress_Measured_IN_PCT_Planted",
    "Com_USDA_WASDE_Brazil_Corn_Domestic_Total_Latest_Projected_MMT",
    "Com_USDA_WASDE_Brazil_Soybean_Production_Latest_Projected_MMT",
    "Com_USDA_WASDE_China_Corn_Production_Latest_Projected_MMT",
    "Com_USDA_WASDE_Mexico_Corn_Production_Latest_Projected_MMT",
    "Com_USDA_WASDE_South_Africa_Corn_Production_Latest_Projected_MMT",
    "Com_USDA_WASDE_Ukraine_Corn_Production_Latest_Projected_MMT",
    "Com_USDA_WASDE_World_Wheat_Ending_Stocks_Latest_Projected_Level",
    "Com_WorldBank_CMO_Monthly_Index_NonEnergyFertilizers__release_actual",
    "Com_WorldBank_CMO_Monthly_Index_PreciousMetals__release_actual",
    "Com_WorldBank_CMO_Monthly_Price_CrudeOilAverage__release_actual",
    "Com_WorldBank_CMO_Monthly_Price_SoybeanOil__release_actual",
    "Macro_FRED_US_10Y_Treasury_Yield",
    "barchart_com.SPX",
    "conab_weekly_brazil_first_crop_corn_harvest_progress_pct",
    "conab_weekly_brazil_safrinha_corn_harvest_progress_pct",
    "usda_nass_monthly_us_corn_consumed_for_fuel_alcohol_bu__release_actual",
    # consensus for rate variables: notebook scatter x = actual - forecast (2026-11-30)
    "Com_Econ_CN_gdp_yoy__release_forecast", "Com_Econ_US_retail_sales_mom__release_forecast",
]

if __name__ == "__main__":
    build("corn", COLUMNS + [c for c in EXTRA if c not in COLUMNS], fronts=("wheat",))  # wheat_front: CBOT SRW wheat
