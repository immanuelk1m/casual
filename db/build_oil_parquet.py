# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/oil.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_oil_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [  # = sheet tab 'WTI 요인 빈도' (col_name frequency >= Q3 in the WTI answer tab, by frequency, 2026-11-30, 20차)
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Excluding_SPR_Of_Crude_Oil_Weekly_Difference_Million_Barrels",
    "fed_h10_nominal_broad_dollar_index_daily",
    "Com_API_WSB_US_Crude_Oil_Stocks_Weekly_Change_MMbbl",
    "Com_EIA_Oil_Weekly_Cushing_OK_Ending_Stocks_Excluding_SPR_Of_Crude_Oil_Weekly_Difference_Million_Barrels",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Of_Total_Gasoline_Weekly_Difference_Million_Barrels",
    "Com_EIA_Oil_Weekly_U_S_Field_Production_Of_Crude_Oil_Thousand_Barrels_Per_Day",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Of_Distillate_Fuel_Oil_Weekly_Difference_Million_Barrels",
    "Com_GACC_Crude_Petroleum_Oils_Major_Import_Commodities_In_Quantity_And_Value_Current_Month_Quantity__release_actual",
    "barchart_com.SPX",
    "Macro_IEA_OMR_World_Oil_Demand_Growth_Forecast_Mbd",
    "Com_BakerHughes_Baker_Hughes_North_America_Rotary_Rig_Count_U_S_Oil",
    "Com_OPEC_Total_DoC_Crude_Production_Secondary_Sources_Mbd__release_actual",
    "Com_Econ_CN_pmi_mfg__release_actual",
    "Com_Econ_US_ism_pmi__release_actual",
    "Com_Econ_US_cpi_yoy__release_actual",
    "Com_Econ_US_nonfarm_payrolls__release_actual",
    "Com_EIA_Oil_Weekly_U_S_Percent_Utilization_Of_Refinery_Operable_Capacity_Percent",
    "Com_OPEC_Total_Crude_Production_Secondary_Sources_Mbd__release_actual",
    "Com_EIA_Oil_Weekly_U_S_Exports_Of_Crude_Oil_Thousand_Barrels_Per_Day",
    "argaam_aramco_osp_arab_light_asia_usd_bbl__release_actual",
    "Com_OPEC_Saudi_Arabia_Crude_Production_Secondary_Sources_Mbd__release_actual",
    "Com_Econ_US_cb_consumer__release_actual",
    "Com_NBS_China_Output_Of_Processing_Volume_Of_Crude_Oil_Current_Period__release_actual",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Of_Crude_Oil_In_SPR_Weekly_Difference_Million_Barrels",
    "Com_FRED_Federal_Funds_Target_Range_Upper_Limit__release_actual",
    "Com_EIA_Oil_Weekly_U_S_Ending_Stocks_Excluding_SPR_Of_Crude_Oil_Thousand_Barrels",
]
EXTRA = [  # consensus for rate variables: notebook scatter x = actual - forecast (2026-11-30)
    "Com_Econ_US_nonfarm_payrolls__release_forecast",
    "Com_Econ_CN_pmi_mfg__release_forecast",
    "Com_Econ_US_ism_pmi__release_forecast",
]


if __name__ == "__main__":
    build("oil", COLUMNS + EXTRA)
