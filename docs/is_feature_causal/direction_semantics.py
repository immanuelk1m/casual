"""Text-only direction semantics for (tab, variable, 요인) edge pairs -> docs/is_feature_causal/direction_semantics.csv.

expect: 1 / -1 / 0, or empty = no direction (unverifiable -> blank D).
basis: x (notebook scatter x) | surprise (actual - consensus) | prev (release vs previous release)
       | actual (sign of the released value) | yoy (vs 52 weeks earlier) | level50 (PMI vs 50).
Rules never look at data. Run from the repo root:
  uv run --with pandas --with pyarrow --with openpyxl python docs/is_feature_causal/direction_semantics.py docs/is_feature_causal/direction_semantics.csv
"""
import re, sys
import pandas as pd

TABS = [('copper', '구리'), ('corn', '옥수수'), ('gold', '금'), ('oil', 'WTI'), ('wheat', '밀'), ('coffee', '커피')]
GPR = 'Com_EPU_Gpr_Daily_Gprd'
PER_USD = ('Com_Fed_H10_EX_BRL_USD', 'Com_Fed_H10_EX_CNY_USD')  # local currency per USD
RATES = r'(?i)treasury|yield|10y'
UP = r'증가|상승|상회|상향|인상|매수|유입|강화|확대|급등|급증|강세|호조|확장|개선|회복|반등|최고|증산|고조|가속|매입|팽창|과다|풍작|양호|기록적|과열|부과|진행|가뭄'
DN = r'감소|하락|하회|하향|인하|청산|역성장|둔화|위축|급락|급감|약세|부진|악화|최저|축소|감산|유출|매도|반납|후퇴|냉각|약화|완화|해소|저조|부족|금지'
OBSERVE = r'대기|관망|주시|검토 예정|오보|불일치|경시|저평가|의존|집중|등락|혼조|정점|고수준|고점|중립|불확실|신중 기조 발표|우세|속보 발표|미공개 .*발표|발표$|공개$|경계$|안정$|환율 안정|지연$|인도 지연'

# GPR: risk index goes up on escalation, down on de-escalation; flow volumes are a mismapping (no direction for GPR)
G_FLOW = r'통항량|통과량|환적|수송량|저장량|원유 (수출|생산) (증가|감소)|(밀|곡물) 수출 (감소|증가|지속)|수출 감소|생산 감소|공급 감소|재고 감소|수송 지속|운항 지속|수출 재개$|우회 (수송|수출)|에너지 가격|원유 공급 회복|원유 수출 회복|대이란 곡물 수출 중단|원유 구매'
G_EVAC = r'(대사관|공관|외교 ?인력|외교관).*(철수|대피)|출국 권고|본사 대피'
G_FAIL = r'(교전|공격|군사 활동|전투) 재개|통항 회피|유지 (우려|불확실)|(휴전|평화|종전|협상|협정|합의|재개방|회담|협의|진전|해결|기대|안전 항행|흑해 곡물).*(차질|난항|교착|결렬|불발|무산|약화|불확실|부재|제한|거부|위반|붕괴|종료|탈퇴|중단|비판|불만|고수|이탈|불참|조건|시한|최후통첩|압박|위협|긴장 고조)|최후통첩|재개방 압박|기대 약화|협정 탈퇴|핵협정 탈퇴|IAEA 협력 중단|사용 기준 완화|지원 축소 우려'
G_CALM = r'보류|유예|회피|자제|연기|해제|부재|배제|중재|외교적 해결|조기 종결|대화 우선|재개통|복구|복귀|석방|철회|안전 (통과|개선|통항)|적응|우라늄 생산 제한|수출 제한 완화|공격 (일시 )?중단|억제 요청|경미|피해 제한|정상 운영|무장반란 종료|이탈$'
G_PEACE = r'평화|휴전|종전|진전|합의|타결|협정|재개방|개방|협상|회담|협의|완화|해소|철수|재개|정상화|개선|축소|하락|안정|확보'
G_ESC = r'충돌|봉쇄|공격|침공|격화|확전|위협|긴장|전쟁|폭격|교전|제재|나포|미사일|드론|테러|위기|분쟁|시위|쿠데타|군사|피격|보복|습격|점령|확산|장기화|지속|발발|고조|차질|피해|장악|갈등|기뢰|붕괴|침범|폐쇄|개입|배치|파병|사살|피살|사망|암살|폭발|화재|압박|보장 중단|제한|동원|훈련|대피|반란|계엄|비상사태|진격|대치|차단|대립|의구심|강경|경계태세|공습|침몰|교란|프리미엄 (상승|확대|반영|재반영)|보험료 상승|운임 상승|운송비 상승|핵|증강|요격|격추|승인|주장|요구|반출 거부|우려$|통항료|병력|진군|단절|함정|제한구역|무력|인질|납치|발사|사격|도발|전면전|참전|방해|통제 강화|관계 악화|합병|프리미엄 반등'


def gpr(t):
    if re.search(r'관망|주시|대기|오보|불일치|경시|저평가|의존|집중|검토 예정|전화 회담|호위|통항 협의 연기|해역 이탈', t) and not re.search(r'공격|피격|충돌', t):
        return None, '관찰·중립 문구'
    if re.search(G_FLOW, t): return None, 'GPR 오매핑: 물량·가격 문구'
    if re.search(G_EVAC, t): return 1, '철수·대피 → 위험 상승'
    if re.search(G_FAIL, t): return 1, '평화·협상 차질 → 위험 상승'
    if re.search(G_CALM, t): return -1, '공격 보류·자제·해제 → 위험 하락'
    if re.search(r'(우려|위험|긴장|충돌|확전|봉쇄|공격|피격|가능성).*(완화|해소|축소|하락|감소)', t): return -1, '위험 완화'
    if re.search(G_PEACE, t) and not re.search(r'충돌|공격|교전|격화|확전|위협|고조|보장 중단', t): return -1, '평화·완화 → 위험 하락'
    if re.search(G_ESC, t): return 1, '확전·공격·차질 → 위험 상승'
    if re.search(G_PEACE, t): return -1, '평화·완화 → 위험 하락'
    return None, 'GPR 무방향'


# explicit (variable regex, phrase regex) -> (expect, basis, note); first match wins
OVERRIDES = [
    # mismappings: phrase is about something else than the variable
    (r'nonfarm_payrolls', r'실업률', None, '', '실업률 문구를 고용 변수에 매핑'),
    (r'GACC|argaam', r'제조업 활동', None, '', '제조업 문구를 원유 수입·OSP에 매핑'),
    (r'EX_BRL_USD|Conab', r'커피 수출', None, '', '수출 문구를 환율·생산에 매핑'),
    (r'IGC', r'재고|EU ', None, '', '재고·EU 문구를 세계 생산에 매핑'),
    (r'World_Wheat_Ending', r'미국|캐나다', None, '', '국가 재고 문구를 세계 재고에 매핑'),
    (r'U_S_Wheat_Production', r'작황', None, '', '작황 문구를 생산 전망에 매핑'),
    (r'NASS_QuickStats_WHEAT_(WINTER|SPRING)', r'생산', None, '', '생산 문구를 작황·수확 진도에 매핑'),
    (r'Federal_Funds', r'bp 인하', -1, 'x', 'FOMC 인하 결정'),
    (r'Federal_Funds', r'bp 인상', 1, 'x', 'FOMC 인상 결정'),
    (r'Federal_Funds.*release_actual', r'우려|기대|전망', None, '', '금리 기대 문구를 FOMC 결정 계열에 매핑'),
    (r'Federal_Funds.*release_actual', r'신중 기조 발표', 0, 'x', 'FOMC 신중(동결)'),
    (r'Federal_Funds', r'신용 여건 완화', None, '', '신용 여건 문구'),
    (r'Excluding_SPR_Of_Crude|Field_Production', r'감산', None, '', 'OPEC 감산 문구를 미국 재고·생산에 매핑'),
    (r'Conab', r'미 농무부 전망 (상회|하회)', None, '', '기관 간 비교 문구'),
    (r'CORN_Progress', r'평년|풍작|지연|적기', None, '', '평년 대비·작황 문구는 주간 진도로 판정 불가'),
    (r'CORN_Progress', r'진전', 1, 'x', '파종 진도 증가'),
    (r'retail_sales_mom', r'호조', 1, 'surprise', '소매판매 호조 = 예상 상회'),
    (r'retail_sales_mom', r'부진', -1, 'surprise', '소매판매 부진 = 예상 하회'),
    (r'Excluding_SPR_Of_Crude', r'유가 강세 신호', -1, 'x', '강세 신호 = 재고 감소'),
    (r'Field_Production', r'둔화|보합|정점', None, '', '생산 증가세 둔화·보합은 x(전년비)로 판정 불가'),
    (r'Econ_US_cpi_yoy', r'상승세 지속|안정 기대|목표 상회', None, '', '상태 문구'),
    (r'cpi_mom', r'안정 기대|고수준|고착', None, '', '상태 문구'),
    # rate expectations (2Y/10Y)
    (RATES, r'인상 폭 축소|인상 종료|긴축 완화 전망|저금리|비둘기|물가상승률 둔화 평가', -1, 'x', '완화적 기대 → 금리 하락'),
    (RATES, r'인하 지연|완화 지연|완화 신중론|고금리 (장기|기조)|긴축 선호|매파|물가 안정 복원', 1, 'x', '긴축적 기대 → 금리 상승'),
    (RATES, r'불확실|유지 전망$|전망 유지', None, '', '방향 없는 금리 기대'),
    # labour market phrases on claims (inverse) and payrolls
    (r'Initial_Claims', r'노동시장 냉각', 1, 'x', '노동시장 냉각 = 청구 증가'),
    (r'Initial_Claims', r'노동시장 강세', -1, 'x', '노동시장 강세 = 청구 감소'),
    (r'Initial_Claims', r'고수준 유지', None, '', '상태 문구'),
    (r'Nonfarm|payrolls', r'하향 수정', None, '', '수정치 (데이터 없음)'),
    # specific level/state phrases with a clear direction
    (r'Of_Crude_Oil_In_SPR', r'재비축', 1, 'x', '재비축 = SPR 증가'),
    (r'FAS_Export_Sales', r'구매$', 1, 'x', '구매 = 판매 증가'),
    (r'CORN_GRAIN_STOCKS', r'약세 평가', 1, 'x', '약세 보고서 = 재고 많음'),
    (r'Econ_CN_pmi_mfg', r'하락으로 확장세 둔화', -1, 'x', 'PMI 하락'),
    (r'Econ_CN_pmi_mfg', r'상승으로 위축 완화', 1, 'x', 'PMI 상승'),
    (r'Certified_Stocks', r'재제출 금지|재고 부족', -1, 'x', '인증 재고 감소 요인'),
    (r'live_warrants|LME_Copper_Stock', r'부족', -1, 'x', '재고 부족'),
    (r'live_warrants|LME_Copper_Stock', r'공급 과잉', 1, 'x', '공급 과잉'),
    (r'WGC.*Net_Flows', r'순유입 둔화', -1, 'prev', '유입 규모 축소'),
    (r'nominal_broad_dollar', r'안전자산용 미 달러화 선호', 1, 'x', '달러 수요'),
    (r'Brent', r'원유 재고 급감에 따른 유가 상승', 1, 'x', '유가 상승'),
    (r'Oil_EIA_Cushing_WTI', r'군사 충돌|고점 근접', 1, 'x', '유가 상승 요인'),
]


def basic(var, t):
    """Generic lexicon; returns (expect, basis, note)."""
    if re.search(r'예상 (범위 )?부합|예상치 부합', t): return 0, 'surprise', '예상 부합'
    if re.search(r'예상 상회|예상치 상회|예상 범위 상단|시장 예상 상회', t): return 1, 'surprise', ''
    if re.search(r'예상 하회|예상치 하회|예상보다 큰 폭 하향', t): return -1, 'surprise', ''
    if re.search(r'동결|보합|변동 없|유지$', t) and not re.search(r'고수준|고금리', t):
        return 0, ('actual' if re.search(r'(?i)cpi|ppi|pce|retail', var) and '보합' in t else 'x'), '변화 없음'
    if re.search(r'(?i)pmi|ism', var):
        if re.search(r'연속 위축|활동 위축', t): return -1, 'level50', '위축 = 50 미만'
        if re.search(r'활동 확장', t): return 1, 'level50', '확장 = 50 초과'
    if re.search(r'(?i)cpi|ppi|pce|retail|CES|payrolls|NBS_China_Industrial|industrial_prod|Net_Flows|employment', var):
        if re.search(r'감소세 둔화', t): return 1, 'prev', '감소세 둔화'
        if re.search(r'(상승률|증가율|상승세|증가세|상승폭|증가폭|인플레이션|물가|고용|노동시장|고용시장).*(둔화|냉각)', t): return -1, 'prev', '직전 발표 대비 둔화'
        if re.search(r'(상승률|증가율|상승세|증가세|상승폭|증가폭).*(확대|가속)', t): return 1, 'prev', '직전 발표 대비 확대'
        if re.search(r'지수 (상승|하락)|전월 대비 (상승|하락)|예상 밖 하락|이익 (감소|증가)$|소매판매 감소', t):
            return (1 if re.search('상승|증가', t) else -1), 'actual', '발표값 부호'
    if re.search(RATES, var) or 'Federal_Funds' in var:
        m = re.search(r'(인하|인상|긴축|완화|매파|비둘기)[^,]*?(기대|전망|관측|가능성)\s*(강화|확대|고조|약화|후퇴|축소)?', t)
        if m:
            s = -1 if m.group(1) in ('인하', '완화', '비둘기') else 1
            if m.group(3) in ('약화', '후퇴', '축소'): s = -s
            return s, 'x', '금리 기대 문구'
    if re.search(r'Net_Sales|retail_sales_yoy', var) and re.search(r'호조|부진|증가|감소', t):
        return (1 if re.search(r'호조|증가', t) else -1), 'prev', '판매 수준(양수) 대신 직전 발표 대비'
    if re.search(OBSERVE, t): return None, '', '관찰·상태 문구'
    b = 'yoy' if re.search(r'전년 (동기 )?대비|전년비|y/y', t) else 'x'
    u, d = bool(re.search(UP, t)), bool(re.search(DN, t))
    if u == d:
        if re.search(r'강세 둔화', t): return None, '', '강세 둔화: 변화 부호 불명'
        if re.search(r'강세 완화|상승분 반납', t): return -1, b, '강세 완화'
        if re.search(r'하락세 (둔화|완화)', t): return 1, b, '하락세 둔화'
        if re.search(r'증가 전망 및 예상|상향 및 예상 상회', t): return 1, b, ''
        return None, '', '양방향/무방향'
    s = 1 if u else -1
    if var in PER_USD and re.search(r'헤알|위안', t) and not re.search('달러', t):
        return -s, b, '현지통화 강세 = USD당 현지통화 하락'
    return s, b, ''


def semantics(var, t):
    for vr, pr, ex, b, note in OVERRIDES:
        if re.search(vr, var) and re.search(pr, t): return ex, b, note
    if var == GPR:
        ex, note = gpr(t)
        return ex, ('x' if ex is not None else ''), note
    return basic(var, t)


if __name__ == '__main__':
    out, book = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else 'db/answer.xlsx')
    rows = []
    for k, tab in TABS:
        cols = set(pd.read_parquet(f'db/{k}.parquet').columns)
        a = pd.read_excel(book, sheet_name=tab); a['variable'] = a.col_name.astype(str).str.strip()
        for (v, txt), g in a[a.variable.isin(cols)].groupby(['variable', '요인']):
            ex, b, note = semantics(v, str(txt))
            rows.append((tab, v, txt, len(g), ex, b, note))
    d = pd.DataFrame(rows, columns=['tab', 'variable', '요인', 'n', 'expect', 'basis', 'note'])
    d['expect'] = d.expect.astype('Int64')
    d.to_csv(out, index=False)
    print(f'{len(d)} pairs / {d.n.sum()} rows · no direction {d.expect.isna().sum()} pairs / {d[d.expect.isna()].n.sum()} rows')
    print(d.groupby(['tab', 'basis'], dropna=False).n.sum().unstack(fill_value=0).to_string())
