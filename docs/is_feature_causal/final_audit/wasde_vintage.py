"""연간 FAS PSD 계열 → WASDE 발표 차수(dt = WASDE 발표일, 값 = 그 발표의 최신 시장연도 전망) 계열.
riotinto usda_gov__wasde handler를 그대로 쓰고(SeriesSpec만 추가), value_manifest/value에 넣는다. 처리표 plans/wasde.csv도 만든다.
usage (riotinto 루트에서): uv run python /Users/sonet/Desktop/casual/docs/is_feature_causal/final_audit/wasde_vintage.py [--load]
"""
import json, sys
from datetime import datetime
from pathlib import Path
import pandas as pd, psycopg
import handler.usda_gov__wasde._extract as w

HERE = Path(__file__).parent
FAS = "Com_USDA_FAS_Production_Supply_And_Distribution_PSD_Online_"
ATTR = {"Production": "Production", "Exports": "Exports", "Imports": "Imports", "Ending_Stocks": "Ending Stocks", "Domestic_Consumption": "Domestic Total"}
REG = {"Russia": "Russia", "Argentina": "Argentina", "European_Union": "European Union", "Ukraine": "Ukraine", "China": "China",
       "India": "India", "Brazil": "Brazil", "South_Africa": "South Africa", "Mexico": "Mexico", "Australia": "Australia",
       "United_States": "United States", "World": "World"}
COM = {"Wheat": ("Wheat", "World Wheat Supply and Use"), "Corn": ("Corn", "World Corn Supply and Use"),
       "Oilseed_Soybean": ("Oilseed, Soybean", "World Soybean Supply and Use")}
EXISTING = {  # already in DB (dt = WASDE release date)
    ("United States", "Wheat", "Production"): "Com_USDA_WASDE_U_S_Wheat_Production_Latest_Projected_Level",
    ("United States", "Wheat", "Ending Stocks"): "Com_USDA_WASDE_U_S_Wheat_Ending_Stocks_Latest_Projected_Level",
    ("World", "Wheat", "Ending Stocks"): "Com_USDA_WASDE_World_Wheat_Ending_Stocks_Latest_Projected_Level",
    ("World", "Wheat", "Exports"): "Com_USDA_WASDE_World_Wheat_Exports_Latest_Projected_Level",
    ("World", "Wheat", "Production"): "Com_USDA_WASDE_World_Wheat_Production_Latest_Projected_Level",
    ("Australia", "Wheat", "Production"): "Com_USDA_WASDE_Australia_Wheat_Production_Latest_Projected_Million_Metric_Tons",
    ("United States", "Corn", "Production"): "Com_USDA_WASDE_U_S_Corn_Production_Latest_Projected_Level",
}


def parse(col):
    rest = col[len(FAS):]
    for rk, rv in REG.items():
        if rest.startswith(rk + "_"):
            rest = rest[len(rk) + 1:]
            for ck, (cv, title) in COM.items():
                if rest.startswith(ck + "_") and rest[len(ck) + 1:] in ATTR:
                    return rv, cv, ATTR[rest[len(ck) + 1:]], title
    return None


def main(load):
    S = "/private/tmp/claude-501/-Users-sonet-Desktop-casual/a58ecce0-78dd-46fa-b76d-5c335cfbd529/scratchpad/final"
    T = {"WTI": "oil", "구리": "copper", "금": "gold", "옥수수": "corn", "밀": "wheat", "커피": "coffee"}
    sh = pd.concat([pd.read_pickle(f"{S}/{c}.pkl").assign(tab=t, row=lambda d: d.index + 2) for t, c in T.items()])
    fas = sh[sh.col_name.str.startswith(FAS)]
    target, new = {}, {}
    for c in fas.col_name.unique():
        p = parse(c)
        if p is None: print("no WASDE match:", c); continue
        reg, com, attr, title = p
        if (reg, com, attr) in EXISTING: target[c] = EXISTING[(reg, com, attr)]; continue
        nc = f"Com_USDA_WASDE_{reg.replace(' ', '_')}_{com.split(', ')[-1]}_{attr.replace(' ', '_')}_Latest_Projected_MMT"
        alias = nc.lower()
        w.SPECS[alias] = w.SeriesSpec(alias=alias, col_name=nc, name=f"USDA WASDE {reg} {com.split(', ')[-1].lower()} {attr.lower()} latest projected level",
                                      report_title=title, commodity=com, region=reg, attribute=attr, unit="Million Metric Tons",
                                      market_year_role="latest_projected", value_mode="level")
        target[c] = nc; new[nc] = (alias, reg, com, attr, c)
    rows = w.fetch_wasde_rows(start_date=datetime(2019, 1, 1), end_date=datetime(2026, 11, 30), aliases=[a for a, *_ in new.values()]) if new else []
    df = pd.DataFrame(rows)
    print(df.groupby("col_name").dt.agg(["count", "min", "max"]).to_string() if len(df) else "no rows")
    p = fas[fas.col_name.isin(target)].assign(action="set", new_col=lambda d: d.col_name.map(target), why="연간 FAS PSD → WASDE 발표 차수 계열")
    p[["tab", "row", "주", "요인", "grain_id", "col_name", "action", "new_col", "why"]].to_csv(HERE / "plans/wasde.csv", index=False)
    print("plan rows:", len(p))
    if not load: return
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con, con.transaction():
        for nc, (alias, reg, com, attr, fas_col) in new.items():
            con.execute("""insert into value_manifest (col_name, name, source, unit, currency, data_start, update_freq, source_name_ko, name_en, frequency_detail, metadata_json)
                select %s, %s, 'usda_gov__wasde', 'Million Metric Tons', null, '2019-01-01', 'M', source_name_ko, %s,
                  jsonb_build_object('dt_basis','publication','date_anchor','publication_date','wasde', jsonb_build_object('report_title',%s::text,'commodity',%s::text,'region',%s::text,'attribute',%s::text,'market_year_role','latest_projected'),
                    'note','dt = WASDE release date; value = latest projected market year in that release. Built 2026-11-30 from USDA historical WASDE report data via riotinto usda_gov__wasde (docs/is_feature_causal/final_audit/wasde_vintage.py). Monthly vintage of '||%s::text),
                  '{"storage_family": "non_derivative"}'::jsonb from value_manifest where col_name='Com_USDA_WASDE_Australia_Wheat_Production_Latest_Projected_Million_Metric_Tons'
                on conflict (col_name) do nothing""",
                        (nc, f"USDA WASDE {reg} {com} {attr} 최신 전망", w.SPECS[alias].name, w.SPECS[alias].report_title, com, reg, attr, fas_col))
        with con.cursor() as cur:
            cur.executemany("insert into value (col_name, dt, value) values (%s,%s,%s) on conflict (col_name, dt) do update set value=excluded.value, updated_at=now()",
                            [(r["col_name"], r["dt"], r["value"]) for r in rows])
    print("loaded", len(new), "cols", len(rows), "rows")


if __name__ == "__main__":
    sys.path.insert(0, ".")
    main("--load" in sys.argv)
