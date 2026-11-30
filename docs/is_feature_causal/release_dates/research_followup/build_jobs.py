"""후속 조사 작업 → jobs/<id>.txt (+ schema_rel.json / schema_val.json)."""
import json
from pathlib import Path
import pandas as pd, psycopg

HERE = Path(__file__).parent
for d in ('jobs', 'out', 'logs'): (HERE / d).mkdir(exist_ok=True)
REL = {"type": "object", "additionalProperties": False, "required": ["releases", "notes"], "properties": {
    "releases": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "required": ["ref_dt", "release_dt", "value", "evidence_url", "tier", "note"], "properties": {
            "ref_dt": {"type": "string"}, "release_dt": {"type": "string"}, "value": {"type": "string"},
            "evidence_url": {"type": "string"},
            "tier": {"type": "string", "enum": ["official_page", "official_calendar", "news_secondary", "data_vendor", "none"]},
            "note": {"type": "string"}}}},
    "notes": {"type": "string"}}}
(HERE / 'schema.json').write_text(json.dumps(REL))
COMMON = """exa 웹 검색 도구로 공식 출처(발표 기관의 release 아카이브·보도자료·보고서 PDF 발행일)를 우선 확인하고, 없으면 당시 기사(Reuters, Bloomberg, MarketWatch, Investing.com, FXStreet, Interfax, TASS 등)로 확인한다. 셸 명령은 쓰지 않는다.
- `refs`의 기준기간마다 결과를 정확히 하나씩 낸다(ref_dt 그대로).
- release_dt는 그 기준기간 값이 **처음** 공개된 날(YYYY-MM-DD, 발표 기관 현지 날짜)이다. 확인하지 못하면 빈 문자열로 두고 note에 이유를 쓴다. 규칙으로 추측하지 않는다.
- value는 지시가 있을 때만 쓴다(숫자 문자열). 아니면 빈 문자열.
- tier: official_page / official_calendar / news_secondary / data_vendor(ALFRED, investing.com 등) / none.
"""
JOBS = {}
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    q = lambda sql, *p: pd.read_sql(sql, con, params=p, parse_dates=['dt'])
    # 1. Michigan preliminary
    fin = q("select dt, value from value where col_name='Macro_UMich_Surveys_Consumer_Sentiment_Index' and dt >= '2019-10-01' order by dt")
    pre = q("select dt, value from value where col_name='Econ_UMich_Consumer_Sentiment_Index_Preliminary_Release' order by dt")
    refs = pd.date_range('2019-10-01', '2026-11-01', freq='MS')
    JOBS['umich_prelim'] = ("University of Michigan Surveys of Consumers 소비자심리지수(Index of Consumer Sentiment)의 **예비치(preliminary)** 발표를 기준월마다 찾는다. 예비치는 보통 그 달 둘째 금요일께 나온다.\n- value에 예비치 지수 값을 쓴다(확정치가 아님).\n- `final`은 같은 달 확정치, `known_prelim`은 DB에 이미 있는 예비치(dt=발표일)다. 대조에 쓴다.",
        {'refs': [d.strftime('%Y-%m-%d') for d in refs],
         'final': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(fin.dt, fin.value)],
         'known_prelim': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(pre.dt, pre.value)]})
    # 2. Russia WGC quarterly: 2022 dates + new quarters
    wgc = q("select dt, value from value where col_name='Com_WGC_Central_Banks_Dashboard_Russia_Gold_Reserves_Tonnes' and dt >= '2021-12-31' order by dt")
    JOBS['russia_wgc'] = ("러시아 중앙은행(Bank of Russia)의 분기말 금 보유량(톤, World Gold Council central bank dashboard / IMF IFS 기준)이 처음 공개된 날을 찾는다.\n- `refs` 가운데 2022 분기는 값이 이미 DB에 있다(`known`). 공개일만 찾는다. 제재 뒤 공시가 중단됐다가 소급 공개됐으면 그 소급 공개일을 쓴다.\n- 2026-09-30 분기는 value(톤)와 공개일을 모두 찾는다. 2026-12-31은 아직 나오지 않았으면 빈칸으로 둔다.",
        {'refs': ['2022-03-31', '2022-06-30', '2022-09-30', '2022-12-31', '2026-09-30'],
         'known': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(wgc.dt, wgc.value)]})
    # 3. CBR monthly gold (physical) + USD series release dates
    usd = q("select dt, value from value where col_name='Com_CBR_Monthly_Gold_Reserves_USD_Mn' and dt >= '2019-09-30' order by dt")
    JOBS['cbr_gold_volume'] = ("러시아 중앙은행(CBR)이 공개하는 **월말 금 보유 실물량**(million troy ounces 또는 톤, 국제준비자산 구성 통계)을 기준월마다 찾는다.\n- value는 백만 트로이온스 단위로 쓴다(톤이면 1톤=0.0321507 백만 트로이온스로 환산하고 note에 원 단위를 적는다).\n- release_dt는 그 월 값이 CBR 통계(International reserves structure, 'Gold in physical terms')로 처음 공개된 날이다.\n- `usd`는 DB에 있는 같은 기간의 CBR 월말 금 보유액(USD 백만)이다. 대조에 쓴다.",
        {'refs': [d.strftime('%Y-%m-%d') for d in usd.dt], 'usd': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(usd.dt, usd.value)]})
    JOBS['cbr_gold_usd'] = ("러시아 중앙은행(CBR) 국제준비자산 구성 통계의 **월말 금 보유액(USD 백만)**이 기준월마다 처음 공개된 날을 찾는다. value는 빈 문자열.",
        {'refs': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(usd.dt, usd.value)]})
    # 4. EPU ALFRED
    epu = q("select dt, value from value where col_name='Com_EPU_Epu_Gepu_Current' and dt >= '2019-10-01' order by dt")
    JOBS['epu_alfred'] = ("Global Economic Policy Uncertainty Index(Current-price GDP-weighted, FRED 코드 GEPUCURRENT)의 기준월별 최초 공개일을 찾는다.\n- 원 출처(policyuncertainty.com) 날짜를 찾으면 그것을 tier official_page로 쓴다.\n- 없으면 ALFRED(https://alfred.stlouisfed.org/series?seid=GEPUCURRENT)의 vintage 날짜 목록에서 그 기준월 값이 처음 수록된 vintage 날짜를 tier data_vendor로 쓴다(공개일 상한). ALFRED의 'View All' vintage 목록·downloaddata 페이지를 확인한다.",
        {'refs': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(epu.dt, epu.value)]})
    # 5. gaps
    rel = pd.read_csv('/Users/sonet/Desktop/casual/docs/release_dates_monthly.csv', keep_default_na=False)
    for jid, col, desc in [('gap_mdic', 'Com_MDIC_ComexStat_Brazil_Corn_Exports_Million_Tonnes', 'Brazil MDIC/SECEX 월간 무역수지(balança comercial mensal) 발표'),
                           ('gap_unctad', 'Auto_unctadstat_unctad_org_ucpi__unctad_ucpi_monthly_all_groups_index_2015', 'UNCTAD Free market commodity price index(UCPI) 월간 발표')]:
        miss = rel[(rel.col_name == col) & (rel.release_dt == '')].ref_dt.tolist()
        JOBS[jid] = (f"{desc}의 기준월별 최초 공개일을 찾는다. 이전 조사에서 확인하지 못한 기준월만 다시 찾는다. 공식 일정표·보도자료(gov.br 등) 날짜, 당시 기사를 확인한다. value는 빈 문자열.", {'refs': miss})
    # 6. NASS misc
    for jid, col, desc in [('nass_crush', 'Com_USDA_NASS_QuickStats_CORN_FOR_FUEL_ALCOHOL_USAGE_MEASURED_IN_BU', 'USDA NASS Grain Crushings and Co-Products Production 월간 보고서(옥수수 에탄올용 사용량)'),
                           ('nass_agprices', 'Com_USDA_NASS_QuickStats_Corn_Grain_Sales_Pct_Of_Marketing_Year', 'USDA NASS Agricultural Prices 월간 보고서(옥수수 판매 비율)')]:
        r = q("select dt, value from value where col_name=%s and dt >= '2019-10-01' order by dt", col)
        JOBS[jid] = (f"{desc}의 기준월별 최초 공개일을 찾는다. NASS 보고서 아카이브(usda.library.cornell.edu)의 발행일을 우선한다. value는 빈 문자열.",
                     {'refs': [[d.strftime('%Y-%m-%d'), x] for d, x in zip(r.dt, r.value)]})
for jid, (desc, body) in JOBS.items():
    (HERE / 'jobs' / f'{jid}.txt').write_text(desc + '\n\n' + COMMON + '\n```json\n' + json.dumps(body, ensure_ascii=False) + '\n```\n')
    print(jid, len(body['refs']))
