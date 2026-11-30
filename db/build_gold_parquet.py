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
    # release-dated twins of M/Q/A variables (2026-11-29, docs/release_dates_monthly.csv)
    "Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons__release_actual",
    "Com_BLS_CPS_Unemployment_Rate_Pct__release_actual",
    "Com_BLS_CPI_All_Items_US_MoM_Pct__release_actual",
    "Com_Econ_US_cpi_yoy__release_actual",
    "Com_BLS_PPI_Final_Demand_MoM_Pct__release_actual",
    "Macro_BEA_PCE_Price_Index_MoM_Pct__release_actual",
    "Com_Econ_US_real_gdp_qoq_annual_rate__release_actual",
    "Macro_Census_M3ADV_Durable_Goods_New_Orders_MoM_Pct_SA__release_actual",
    "Macro_Census_NRC_Housing_Starts_SAAR_Thousand_Units__release_actual",
    "Com_Econ_US_ism_manufacturing_pmi_official__release_actual",
    "Com_Econ_US_michigan_sentiment__release_actual",
    "Com_Econ_US_cb_consumer__release_actual",
    "Com_Econ_UK_interest_rate__release_actual",
    "Macro_PhiladelphiaFed_MBOS_General_Activity_Current_Index__release_actual",
    "Macro_NYFed_Empire_State_General_Business_Conditions_Index__release_actual",
    "Auto_investing_com_economic__99__release_actual",
    "Macro_PBOC_China_Gold_Reserves_Million_Troy_Ounces__release_actual",
    "Com_WGC_Gold_Demand_Trends_Central_Bank_Net_Purchases_Tonnes__release_actual",
    "Com_WGC_Gold_Demand_Trends_Investment_Demand_Tonnes__release_actual",
    "Com_WGC_Central_Banks_Dashboard_Russia_Gold_Reserves_Tonnes__release_actual",
    "Auto_unctadstat_unctad_org_ucpi__unctad_ucpi_monthly_all_groups_index_2015__release_actual",
    # follow-up (2026-11-29): Michigan preliminary (dt = prelim release), EPU (ALFRED upper bound), CBR monthly physical gold
    "Econ_UMich_Consumer_Sentiment_Index_Preliminary_Release", "Com_EPU_Epu_Gepu_Current__release_actual",
    "Com_CBR_Monthly_Gold_Reserves_Volume_Mn_Troy_Oz__release_actual",
    # 2026-11-30: every remaining answer-sheet col_name not yet in parquet (docs/issue_gold.md)
    "Com_BAZG_Swiss_Gold_Exports_Total_Tonnes__release_actual",
    "Com_BLS_CES_Total_Private_Average_Hourly_Earnings_YoY_Pct__release_actual",
    "Com_BLS_Import_Price_All_Imports_MoM_Pct__release_actual",
    "Com_CFTC_Disaggregated_Combined_Gold_Swap_Dealer_Net_Short_Positions",
    "Com_CFTC_Disaggregated_Futures_Only_Gold_Managed_Money_Net_Long_Positions_All",
    "Com_CFTC_Disaggregated_Futures_Only_Gold_Swap_Dealer_Short_Positions_All",
    "Com_CFTC_Gold_COMEX_Commercial_Short",
    "Com_Construction_Spending_MoM_US__release_actual",
    "Com_Econ_CN_exports_yoy__release_actual",
    "Com_Econ_CN_gdp_yoy__release_actual",
    "Com_Econ_DE_ppi_yoy__release_actual",
    "Com_Econ_EU_pmi_mfg__release_actual",
    "Com_Econ_EU_ppi_yoy__release_actual",
    "Com_Econ_US_ism_pmi_nonmfg__release_actual",
    "Com_Econ_US_ism_services_prices__release_actual",
    "Com_Econ_US_new_home__release_actual",
    "Com_Econ_US_pce_price_index_yoy__release_actual",
    "Com_Fed_H10_EX_CAD_USD",
    "Com_Fed_H10_EX_GBP_USD",
    "Com_Fed_H10_EX_INR_USD",
    "Com_Fed_H10_EX_JPY_USD",
    "Com_Housing_Start_US__release_actual",
    "Com_KOMIS_Copper_LME_Cash_USD_T",
    "Com_LBMA_Palladium_Price_PM_USD_V_0",
    "Com_LME_Com_Tin_Opening_Stock",
    "Com_Perth_Mint_Monthly_Gold_Minted_Product_Sales_Troy_Ounces__release_actual",
    "Com_SPDR_Gold_Shares_GLD_Tonnes_Of_Gold",
    "Com_TradeStat_India_Gold_Imports_Tonnes",
    "Com_US_Census_U_S_Census_M3_Total_Manufacturing_New_Orders__release_actual",
    "Com_WGC_Weekly_Gold_ETF_Global_Outflows_Net_Flows_USD",
    "Com_WGC_Weekly_Gold_ETF_Net_Flows_Tonnes",
    "Com_statssa_za_mining_production_volume_index_gold__release_actual",
    "Econ_BLS_Productivity_Nonfarm_Business_Unit_Labor_Cost_QoQ_Pct__release_actual",
    "Macro_BLS_Productivity_Nonfarm_Business_Output_Per_Hour_QoQ_Pct__release_actual",
    "Macro_Census_Total_Construction_Spending_MoM_Pct__release_actual",
    "Macro_Census_US_Building_Permits_MoM_Pct_SA__release_actual",
    "Macro_DallasFed_TMOS_General_Business_Activity_Index_SA__release_actual",
    "Macro_Destatis_DE_CPI_Headline_YoY_Pct__release_actual",
    "Macro_Eurostat_Euro_Area_HICP_YoY_Percent__release_actual",
    "Macro_Eurostat_Euro_Area_Real_GDP_QoQ_Pct__release_actual",
    "Macro_FRED_US_10Y_2Y_Treasury_Spread",
    "Macro_FRED_US_M2_Money_Stock__release_actual",
    "Macro_ONS_UK_CPI_Annual_Rate_Pct__release_actual",
    "Com_Econ_CN_gdp_yoy__release_forecast",  # consensus: notebook scatter x = actual - forecast (2026-11-30)
]

if __name__ == "__main__":
    build("gold", COLUMNS + [c for c in EXTRA if c not in COLUMNS])
