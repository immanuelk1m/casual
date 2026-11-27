# 구리: 답지·db 수정 필요 사항

`docs/is_feature_causal/copper.ipynb`의 간선 주 scatter에서 외생변수 변화와 구리 수익률의 상관이 이상하게 나오는 변수가 있다. 원인을 답지의 `요인` 문구와 대조해 확인했다.

- **답지**: 뉴스 요인을 엉뚱한 변수에 붙인 매핑 문제가 있다.
- **db**: 뉴스가 말하는 양(기대치, 서프라이즈, 전년 대비)이 데이터에 없거나, 발표 시점·단위가 맞지 않는다.

괄호 안 숫자는 그 요인 문구가 나온 주 수다. 상태 표시는 다음과 같다.
- ✅ 구글 시트에 반영됨(2026-11-27)
- ◐ 일부 반영됨
- ☐ 남음

## 1. 답지(구글 시트 `commodity_weekly_drivers` › `구리`)에서 고칠 부분

| 상태 | 변수 (`col_name`) | 문제 | 예시 `요인` | 수정 방향 | 남은 작업 |
|---|---|---|---|---|---|
| ◐ | 비농업 고용 `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | 다른 고용 지표가 비농업 고용 하나로 합쳐져 있음 | 신규 실업수당 청구 예상 하회(9), ADP 고용 예상 하회(5), JOLTS 구인 감소(2) | 비농업 고용(NFP) 뉴스만 남기고 나머지는 NaN 처리 | ✅ 실업수당·ADP·JOLTS·구인 32행 비움. ☐ "고용시장 둔화" 같은 일반 서술 1건은 기사 확인 필요 |
| ☐ | 중국 제조업 PMI `Com_Econ_CN_pmi_mfg` | 민간 차이신 PMI가 공식 PMI에 매핑됨 | 차이신 PMI 호조(10), 차이신 PMI 예상 하회(5) | 차이신은 별도 변수로 분리 | 차이신 PMI 변수를 db에 추가할지 먼저 결정 |
| ◐ | ISM 제조업 PMI `Com_Econ_US_ism_manufacturing_pmi_official` | S&P글로벌 PMI와 제조업 수주가 ISM에 매핑됨 | S&P글로벌 PMI 잠정치 상승(6), 제조업 수주 부진(1) | NaN 처리 | ✅ S&P PMI·제조업 수주 10행 비움. ☐ "제조업 활동 지표 부진" 같은 일반 서술은 ISM 인용 여부 기사 확인 |
| ◐ | 미국 CPI 전월비 `Com_Econ_US_cpi_mom__release_actual` | PCE, 연준, 일반 인플레이션 서술까지 들어가 있음 | PCE 물가 예상 하회(2), 인플레이션 고착(2) | CPI 발표 뉴스만 남김 | ✅ PCE 4종 9행 비움. ☐ 연준 기대 2행은 기준금리 쪽으로 다시 매핑. ☐ "인플레이션 고착·압력" 같은 일반 서술은 기사 확인 |
| ◐ | 중국 산업생산 yoy `Com_Econ_CN_industrial_prod_yoy` | 소비, 소매판매, 투자 뉴스가 섞여 있음 | 중국 소비지출 증가(3), 산업생산·소매판매·고정자산투자 묶음(7) | 산업생산 단독 뉴스만 남김 | ✅ 소비·소매·고정자산투자·중국 외 지역 12행 비움. ☐ "중국 제조업 활동 위축" 1행은 PMI로 다시 매핑. ☐ 산업생산·소매·투자 묶음 발표 뉴스는 남길지 결정 |
| ☐ | 기준금리 상단 `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | 92주 중 대부분이 금리 기대나 연준 발언인데 실제 금리 수준 변수에 붙어 있음 | 인상 기대 강화(28), 인하 기대(27), 긴축 선호 발언(15), 결정 대기(13) | 실제 금리 결정 뉴스와 기대 뉴스를 구분하는 태그 추가. 기대 뉴스는 기대 변수로 옮김(2절 참고) | 기대 변수를 db에 추가해야 함 |
| ☐ | ICSG 재고 변화 `Com_ICSG_Cu_stock_change` | 거래소별 재고 뉴스가 ICSG 통계에 붙어 있음 | SHFE 재고 증가, LME·SHFE·COMEX 재고 증가, 미국 재고 증가 | `Com_SHFE_Cu_Inv`, `Com_CME_Cu_inv`, `Com_Westmetall_LME_Copper_Stock`로 다시 매핑 | 다시 매핑 |
| ☐ | ICSG 수급 균형 `Com_ICSG_Cu_refined_balance` | 일반적인 "공급 부족/과잉" 서술이 월간 ICSG 통계에 붙어 있음 | 글로벌 구리 공급 부족(43), 공급 과잉(19), COMEX 재고 급증·LME 재고 감소(1) | ICSG 발표를 직접 인용한 뉴스만 남기고 나머지는 NaN 처리 | 약 138행 기사 확인. 거래소 재고 1행은 다시 매핑 |
| ◐ | CME 재고 `Com_CME_Cu_inv` | 미국 외 지역이나 상하이 뉴스가 섞여 있음 | 미국 외 지역 재고 부족(4), 상하이 현물 공급 부족(1) | 제거하거나 다시 매핑 | ✅ 상하이 현물 공급 부족 1행 비움. ☐ "미국 외 지역 재고 부족" 7행은 COMEX 프리미엄 맥락인지 기사 확인 |
| ✅ | CFTC 투기 순매수 `Com_CFTC_Disaggregated_Combined_Copper_Managed_Money_Net_Long_Positions_All` | 다른 금속이나 차익거래 뉴스가 섞여 있음 | 백금 시장 순매수 청산(1), 은 ETF·옵션 청산(1), LME·SHFE 차익거래(1) | 제거 | 완료(3행 비움) |
| ◐ | 칠레 전체 생산 `Com_INE_Chile_Copper_Mine_Production_TMF` / Codelco 생산 `Com_Codelco_Own_Copper_Production_YTD_KTMF` | 생산사 단위가 섞여 있음 | INE 변수에 Codelco 생산 감소, Codelco 변수에 중국향 판매 프리미엄 인상 | Codelco 뉴스는 Codelco 변수로, 판매 프리미엄 뉴스는 제거 | ✅ 판매 프리미엄 1행 비움. ☐ INE에 붙은 "칠레 코델코 구리 생산 감소" 1행은 Codelco로 다시 매핑 |
| ◐ | Escondida 생산 `Com_Cochilco_Escondida_Copper_Production` | 넓은 공급 서술이 섞여 있음 | LME 현물 공급 부족, 글로벌 광산 공급 차질 | 제거 | ✅ 2행 비움. ☐ "칠레 구리 생산 감소·공급 차질 우려"는 INE로 다시 매핑할지 결정. ☐ "칠레 구리 광산 파업"은 기사 확인 |
| ☐ | LME live warrants `lme_daily_copper_live_warrants_tonnes` | "LME 현물 공급 부족"이 live warrants에 매핑되고, 분석 코드에서 다시 cancelled warrants로 바뀜 | LME 구리 현물 공급 부족(3) | 매핑 재검토 | 재검토 |
| ✅ | 달러 인덱스 `fed_h10_nominal_broad_dollar_index_daily` | 엉뚱한 요인 몇 건 | OPEC+ 감산, S&P PMI, 연준 발언, PCE, 관세 면제, 스위스 금리 인하 등 | 제거 | 완료(11행 비움) |
| ☐ | **열 추가** | `작용`은 그 주 구리 가격 방향뿐이라 외생변수가 어느 쪽으로 움직였는지 알 수 없음 | 같은 주의 모든 행이 같은 `작용` 값 | ① 외생변수 방향 열(증가/감소/상회/하회) ② 뉴스 성격 열(실제 발표 / 기대 / 서프라이즈) 추가 | 열 추가 |

## 2. db(`db/copper.parquet`)에서 고칠 부분

| 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|
| 발표 시점 | 날짜가 실제 발표일이 아니라 파일 값이 바뀐 시점으로 잡혀 있음. 그래서 간선 주에 몇 주 전 발표값이 쓰임(기준금리 66%, 중국 산업생산 62%가 3주 넘게 지난 값) | 월별·분기별 변수 전부 | 실제 발표일(release calendar) 열 추가. 주 t에 실제로 발표가 있었는지 표시 |
| 컨센서스 없음 | 뉴스는 "예상 상회/하회"를 말하는데 실제 값만 있음 | NFP, CPI, ISM, 중국 PMI, 중국 산업생산 | 컨센서스 값을 추가하고 서프라이즈(실제 − 예상) 열 생성 |
| 기대를 나타내는 변수 없음 | 기준금리 뉴스 대부분이 기대인데 실제 금리 수준만 있음 | 기준금리 | 연준 금리 기대를 반영하는 변수 추가(FedWatch 확률, 금리 선물 내재금리, 미국 2년물 금리 등) |
| 단위 불일치 | 생산량이 수준값이라 전월 대비 변화가 계절성 때문에 부호가 뒤집힘. 뉴스는 보통 전년 대비 증감을 말함 | 페루, INE 칠레, Escondida, El Teniente, Kamoa-Kakula | 전년 대비(yoy) 또는 계절조정 계열 추가 |
| 누적값 | 연초부터의 누적치(YTD)라 분기마다 리셋됨. E01은 코드에서 분기값으로 변환하고 있음 | Codelco YTD | db에 분기값을 따로 저장 |
| 값 유형 메타데이터 | 변수 값이 수준인지, 이미 변화량인지, 증가율인지 표시가 없음. 그래서 분석 코드가 변화량을 한 번 더 차분할 수 있음 | NFP 변화, ICSG balance·stock change, CPI mom, yoy 계열 | 변수마다 수준 / 변화 / 율 메타데이터 추가 |
| 빠진 변수 | 답지에 자주 나오는데 db에 없음 | 차이신 PMI, LME live warrants | 답지에서 제거하지 않을 거라면 db에 추가. 실업수당 청구, ADP, PCE, S&P PMI 뉴스는 답지에서 매핑을 지웠으므로 추가할 필요가 없음 |
| 구리 수익률 | 답지 등락률과 `copper_front` 수익률이 203주 중 2주는 부호가 다르고, 14주는 0.5%p 넘게 차이 남 | `copper_front` | 계약월, 거래소, 주간 집계 기준 확인 |

## 3. 처리 내역

### 2026-11-27: 구글 시트 오매핑 81행의 `col_name` 비움
- **대상**: [commodity_weekly_drivers › 구리](https://docs.google.com/spreadsheets/d/1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc/edit?gid=1950414144#gid=1950414144)
- **방법**: gws CLI `values batchUpdate`로 D열(`col_name`)만 빈칸으로 만들었다. 행, 요인, 링크, 서식은 그대로 두었다.
- **기준**: 매핑이 명백히 틀렸고, 옮길 대상 변수도 db에 없는 (`col_name`, `요인`) 쌍.
- **검증**: 수정 전후 시트를 비교했다. 바뀐 셀은 81개였고 모두 D열이었으며 값은 빈칸이었다. 나머지 셀은 같았다.

| col_name | 비운 `요인` | 행 |
|---|---|---|
| `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | 신규 실업수당 청구 건수 예상 하회 / 증가 / 발표 대기, ADP 민간 고용 증가폭 예상 하회 / 고용지표 호조 / 고용 감소, ADP 고용·실업수당 청구 감소폭 예상 상회, JOLTS 구인 건수 감소, 구인 건수 증가 | 32 |
| `Com_Econ_CN_industrial_prod_yoy` | 중국 소비지출 증가, 고정자산투자 증가세 둔화 / 감소, 소매판매 부진, 도시 건설·소비 지출 호조, 소매판매 예상 하회·조강생산·재정수입·부동산투자 감소, 중국 외 지역 산업활동 둔화 | 12 |
| `fed_h10_nominal_broad_dollar_index_daily` | 개인소비지출 물가지수 상승, 일부 수입품 관세 면제, OPEC+ 원유 생산 감축, 연준 통화정책 긴축 선호 발언, 케빈 워시 연준 의장 지명, S&P글로벌 제조업 PMI 잠정치 상승, 소매판매 증가율 예상 하회, 호르무즈 해협 개방 기대, 스위스 중앙은행 기준금리 인하 | 11 |
| `Com_Econ_US_ism_manufacturing_pmi_official` | S&P글로벌 제조업 PMI 잠정치 상승, 제조업 수주 부진, 제조업 수주 증가율 예상 상회 | 10 |
| `Com_Econ_US_cpi_mom__release_actual` | PCE 물가 상승률 예상 하회, 개인소비지출 물가지수 상승, PCE 물가지수 예상 부합, 근원 PCE 물가지수 발표 대기 | 9 |
| `Com_CFTC_Disaggregated_Combined_Copper_Managed_Money_Net_Long_Positions_All` | 백금 시장 투기세력·펀드 순매수 포지션 청산 가능성, 은 시장 ETF·옵션 포지션 청산, LME·SHFE 구리 선물 차익거래 | 3 |
| `Com_Cochilco_Escondida_Copper_Production` | LME 구리 현물 공급 부족, 글로벌 구리 광산 공급 차질 | 2 |
| `Com_Codelco_Own_Copper_Production_YTD_KTMF` | 코델코 중국향 전기동 판매 프리미엄 인상 | 1 |
| `Com_CME_Cu_inv` | 상하이 구리 현물 공급 부족 | 1 |
| **합계** | | **81** |

**아직 반영하지 않은 곳**: 로컬 `db/answer.xlsx`와 이 파일을 읽는 노트북(`docs/is_feature_causal/copper.ipynb`, `experiment/E0*.ipynb`)은 수정 전 답지 기준이다. 시트를 다시 내려받아야 반영된다.

## 우선순위 (남은 작업)
1. **답지 다시 매핑**: ICSG stock change를 거래소 재고 변수로, INE의 Codelco 뉴스를 Codelco 변수로, CPI의 연준 뉴스와 CN IP의 PMI 뉴스를 각각 해당 변수로 옮긴다. "뉴스 성격" 열도 추가한다.
2. **답지 기사 확인**: ICSG balance 일반 서술(약 138행), CME "미국 외 지역 재고 부족", 칠레 광산 파업, live warrants.
3. **db**: 실제 발표일과 컨센서스 추가. 이 둘이 없으면 서프라이즈를 말하는 뉴스는 검증할 수 없다.

## 참고: 노트북 쪽 이슈
`copper.ipynb` scatter의 x는 0 이하 값이 있는 계열을 차분한다. 그래서 이미 변화량인 변수(NFP 변화, ICSG stock change, CPI mom 등)가 한 번 더 차분된다. 답지나 db가 아니라 노트북 쪽에서 고칠 문제다.
