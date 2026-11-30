# /// script
# dependencies = ["pandas", "pyarrow", "psycopg[binary]"]
# ///
"""Rebuild db/coffee.parquet from the local `commodity` DB (same rules as build_copper_parquet.py).
Run: uv run db/build_coffee_parquet.py [out.parquet]
"""
from build_copper_parquet import build

COLUMNS = [  # = sheet tab '커피 요인 빈도' (col_name frequency >= Q3 in the 커피 answer tab, by frequency, 2026-11-30)
    "Com_ICE_Coffee_C_Certified_Stocks_Bags",
    "Com_Fed_H10_EX_BRL_USD",
    "fed_h10_nominal_broad_dollar_index_daily",
    "Com_EPU_Gpr_Daily_Gprd",
    "Com_Cecafe_Brazil_Total_Coffee_Exports_Million_60kg_Bags__release_actual",
    "Com_Conab_Brazil_Coffee_Total_Production_Estimate_Million_60kg_Bags",
    "Oil_EIA_Cushing_WTI_Spot_Price_Daily_USD_Per_Barrel",
]

if __name__ == "__main__":
    build("coffee", COLUMNS)
