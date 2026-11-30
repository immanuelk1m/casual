"""발표 일정별 codex 조사 작업 → jobs/<id>.txt. 기준기간(ref_dt)마다 최초 공개일을 찾는다."""
import json
from pathlib import Path
import pandas as pd, psycopg

HERE = Path(__file__).parent
REF_START = '2019-10-01'
I = lambda s: f'Com_Econ_US_{s}__release_actual'
# id: (일정 설명, 대상 열, 기준기간 정의, 후보 날짜 계열 or 'self'(같은 계열의 1일이 아닌 행))
JOBS = {
    'bls_empsit': ('BLS Employment Situation (Nonfarm payrolls, unemployment rate)', ['Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons', 'Com_BLS_CPS_Unemployment_Rate_Pct'], '기준월', I('nonfarm_payrolls')),
    'bls_cpi': ('BLS Consumer Price Index news release', ['Com_Econ_US_cpi_yoy', 'Com_BLS_CPI_All_Items_US_MoM_Pct'], '기준월', I('cpi_mom')),
    'bls_ppi': ('BLS Producer Price Index news release (final demand)', ['Com_BLS_PPI_Final_Demand_MoM_Pct'], '기준월', I('ppi_yoy')),
    'bea_pce': ('BEA Personal Income and Outlays (PCE price index)', ['Macro_BEA_PCE_Price_Index_MoM_Pct'], '기준월', None),
    'bea_gdp': ('BEA GDP advance estimate (first release only)', ['Com_Econ_US_real_gdp_qoq_annual_rate'], '기준분기(dt=분기 첫날)', I('gdp_qoq')),
    'census_durable': ('Census Advance Report on Durable Goods Manufacturers\' Shipments, Inventories and Orders', ['Macro_Census_M3ADV_Durable_Goods_New_Orders_MoM_Pct_SA'], '기준월', None),
    'census_housing': ('Census New Residential Construction (housing starts)', ['Macro_Census_NRC_Housing_Starts_SAAR_Thousand_Units'], '기준월', None),
    'ism_mfg': ('ISM Manufacturing PMI Report On Business', ['Com_Econ_US_ism_manufacturing_pmi_official'], '기준월', I('ism_pmi')),
    'umich': ('University of Michigan Surveys of Consumers — FINAL index release (DB value is the final reading)', ['Com_Econ_US_michigan_sentiment'], '기준월', 'self'),
    'cb_consumer': ('Conference Board Consumer Confidence Index release', ['Com_Econ_US_cb_consumer'], '기준월', 'self'),
    'boe_mpc': ('Bank of England Monetary Policy Committee Bank Rate decisions/announcements. DB 월간 값 = 그 달 Bank Rate. ref_dt 월에 MPC 발표가 있으면 그 날짜, 없으면 빈칸', ['Com_Econ_UK_interest_rate'], '기준월', 'self'),
    'philly': ('Philadelphia Fed Manufacturing Business Outlook Survey (released within the survey month)', ['Macro_PhiladelphiaFed_MBOS_General_Activity_Current_Index'], '기준월(조사월, 같은 달 발표)', None),
    'empire': ('NY Fed Empire State Manufacturing Survey (released mid survey month)', ['Macro_NYFed_Empire_State_General_Business_Conditions_Index'], '기준월(dt=월말, 조사월. 같은 달 발표)', None),
    'nar_ehs': ('NAR Existing-Home Sales release', ['Auto_investing_com_economic__99'], '기준월', 'self'),
    'pboc_reserves': ('PBOC/SAFE official reserve assets & gold reserves monthly release (China gold reserves)', ['Macro_PBOC_China_Gold_Reserves_Million_Troy_Ounces'], '기준월(월말 보유량)', None),
    'wgc_gdt': ('World Gold Council Gold Demand Trends quarterly report release', ['Com_WGC_Gold_Demand_Trends_Central_Bank_Net_Purchases_Tonnes', 'Com_WGC_Gold_Demand_Trends_Investment_Demand_Tonnes'], '기준분기(dt=분기말)', None),
    'wgc_cb_russia': ('Russia gold reserves (World Gold Council central bank dashboard, sourced from IMF IFS / Bank of Russia). 분기말 보유량이 처음 공개된 날', ['Com_WGC_Central_Banks_Dashboard_Russia_Gold_Reserves_Tonnes'], '기준분기(dt=분기말)', None),
    'epu_global': ('Global Economic Policy Uncertainty Index (policyuncertainty.com) monthly update', ['Com_EPU_Epu_Gepu_Current'], '기준월', None),
    'unctad_ucpi': ('UNCTAD Free market commodity price index (monthly) release', ['Auto_unctadstat_unctad_org_ucpi__unctad_ucpi_monthly_all_groups_index_2015'], '기준월', None),
    'caixin_pmi': ('Caixin (RatingDog from 2025) / S&P Global China General Manufacturing PMI release', ['Com_PMI_Manufacturing_HSBC_China'], '기준월', None),
    'gacc_ore': ('China GACC detailed monthly import data by commodity (copper ores and concentrates quantity)', ['Com_GACC_Copper_Ores_And_Concentrates_Major_Import_Commodities_In_Quantity_And_Value_Current_Month_Quantity'], '기준월', None),
    'nbs_house': ('NBS 70 large and medium cities new home price release', ['Com_HousePrice_YoY_China'], '기준월', 'self'),
    'nass_stocks': ('USDA NASS Grain Stocks report (quarterly; stocks as of Dec 1, Mar 1, Jun 1, Sep 1)', ['Com_USDA_NASS_Quickstats_CORN_GRAIN_STOCKS_Measured_IN_BU'], '기준일(dt=재고 기준일)', None),
    'nass_acreage': ('USDA NASS Acreage report (late June) — corn planted acres', ['Com_USDA_NASS_QuickStats_Corn_June_Acreage_Acres'], '기준연도(dt=1/1). 그 해 6월 Acreage 보고서', None),
    'nass_pp': ('USDA NASS Prospective Plantings report (late March) — corn intended acres', ['Com_USDA_NASS_Prospective_Plantings_CORN_ACRES_Planted'], '기준연도(dt=1/1). 그 해 3월 Prospective Plantings 보고서', None),
    'wb_pinksheet': ('World Bank Commodity Markets "Pink Sheet" monthly prices release', ['Com_WorldBank_CMO_Monthly_Price_WheatUsSrw', 'Com_WorldBank_CMO_Monthly_Price_Soybeans', 'Com_WorldBank_CMO_Monthly_Index_Energy'], '기준월', None),
    'mdic': ('Brazil MDIC/SECEX Comex Stat monthly trade balance release (corn exports)', ['Com_MDIC_ComexStat_Brazil_Corn_Exports_Million_Tonnes'], '기준월', None),
}
PROMPT = """{desc}의 실제 **최초 공개일**을 기준기간마다 찾는다. exa 웹 검색 도구로 공식 출처(발표 기관의 release schedule 아카이브, 보도자료, 보고서 PDF의 발행일)를 우선 확인하고, 없으면 당시 기사(Reuters, Bloomberg, MarketWatch, Investing.com, FXStreet, DTN, farmdoc 등)로 확인한다. 셸 명령은 쓰지 않는다.

- 대상 열: {cols}
- 기준기간 정의: {refdef}
- 아래 `refs`의 기준기간마다 결과를 하나씩 낸다. 같은 보고서에서 대상 열이 함께 발표되면 날짜는 같다.
- `hints`는 다른 데이터 소스(investing.com 캘린더 등)에 있는 후보 발표일과 그 값이다. 어느 기준기간의 발표인지 직접 대응시키고 공식 일정으로 확인한다. 틀린 후보는 쓰지 않는다.
- 셧다운 등으로 늦어지거나 두 기간을 한 번에 공개했으면 실제 공개일을 그대로 쓴다. 이 경우 note에 적는다.
- 공식 연간 일정표 한 장으로 여러 기준기간을 확인할 수 있으면 그 URL을 반복해 써도 된다.
- 확인하지 못한 기준기간은 release_dt를 빈 문자열로 두고 note에 이유를 쓴다. 규칙으로 추측하지 않는다.
- tier: official_page(발표 기관), official_calendar(기관 일정표), news_secondary(기사), data_vendor(investing.com 등 캘린더).
- 날짜는 미국 기관은 미국 동부시간, 그 밖은 발표 기관 현지 날짜(YYYY-MM-DD)로 쓴다.

```json
{body}
```
"""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["releases", "notes"], "properties": {
    "releases": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "required": ["ref_dt", "release_dt", "evidence_url", "tier", "note"], "properties": {
            "ref_dt": {"type": "string"}, "release_dt": {"type": "string"}, "evidence_url": {"type": "string"},
            "tier": {"type": "string", "enum": ["official_page", "official_calendar", "news_secondary", "data_vendor", "none"]},
            "note": {"type": "string"}}}},
    "notes": {"type": "string"}}}

(HERE / 'jobs').mkdir(exist_ok=True); (HERE / 'out').mkdir(exist_ok=True); (HERE / 'logs').mkdir(exist_ok=True)
(HERE / 'schema.json').write_text(json.dumps(SCHEMA))
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    for jid, (desc, cols, refdef, hint) in JOBS.items():
        v = pd.read_sql("select col_name, dt, value from value where col_name = any(%s) and dt >= %s order by dt", con,
                        params=(cols, REF_START), parse_dates=['dt'])
        base = v[v.col_name == cols[0]]
        if hint == 'self':  # mixed series: ref rows are month starts, other rows are release occurrences
            refs = base[base.dt.dt.day == 1]
            hints = base[base.dt.dt.day != 1]
        else:
            refs = base
            hints = pd.read_sql("select dt, value from value where col_name = %s and dt >= %s order by dt", con,
                                params=(hint, REF_START), parse_dates=['dt']) if hint else base.iloc[:0]
        body = {'refs': [[d.strftime('%Y-%m-%d'), round(float(x), 4)] for d, x in zip(refs.dt, refs.value)],
                'hints': [[d.strftime('%Y-%m-%d'), round(float(x), 4)] for d, x in zip(hints.dt, hints.value)]}
        (HERE / 'jobs' / f'{jid}.txt').write_text(PROMPT.format(desc=desc, cols=', '.join(cols), refdef=refdef,
                                                                 body=json.dumps(body, ensure_ascii=False)))
        print(f'{jid:15s} refs {len(body["refs"]):3d} hints {len(body["hints"]):3d}')
json.dump({k: v[1] for k, v in JOBS.items()}, open(HERE / 'job_cols.json', 'w'))
