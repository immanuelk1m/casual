# 구리: 답지·db 수정 필요 사항

`docs/is_feature_causal/copper.ipynb`의 간선 주 scatter에서 외생변수 변화와 구리 수익률의 상관이 이상하게 나오는 변수가 있다. 원인을 답지의 `요인` 문구와 대조해 확인했다.

- **답지**: 뉴스 요인을 엉뚱한 변수에 붙인 매핑 문제가 있다.
- **db**: 뉴스가 말하는 양(기대치, 서프라이즈, 전년 대비)이 데이터에 없거나, 발표 시점·단위가 맞지 않는다.

괄호 안 숫자는 그 요인 문구가 나온 주 수다. 상태 표시는 다음과 같다.
- ◐ 일부 반영됨
- ⏸ 보류
- ☐ 남음

## 1. 답지(구글 시트 `commodity_weekly_drivers` › `구리`)에서 고칠 부분

| 상태 | 변수 (`col_name`) | 문제 | 예시 `요인` | 수정 방향 | 남은 작업 |
|---|---|---|---|---|---|
| ◐ | 중국 산업생산 yoy `Com_Econ_CN_industrial_prod_yoy` | 소비, 소매판매, 투자 뉴스가 섞여 있음 | 중국 소비지출 증가(3), 산업생산·소매판매·고정자산투자 묶음(7) | 산업생산 단독 뉴스만 남김 | ☐ "중국 제조업 활동 위축" 1행은 PMI로 다시 매핑. ☐ 산업생산·소매·투자 묶음 발표 뉴스는 남길지 결정 |
| ⏸ | 기준금리 상단 `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | 92주 중 대부분이 금리 기대나 연준 발언인데 실제 금리 수준 변수에 붙어 있음 | 인상 기대 강화(28), 인하 기대(27), 긴축 선호 발언(15), 결정 대기(13) | 실제 금리 결정 뉴스와 기대 뉴스를 구분하는 태그 추가. 기대 뉴스는 기대 변수로 옮김(2절 참고) | 보류(2026-11-27). 기대 변수를 db에 추가해야 함 |

## 2. db(`db/copper.parquet`)에서 고칠 부분

| 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|
| 발표 시점 | 날짜가 실제 발표일이 아니라 파일 값이 바뀐 시점으로 잡혀 있음. 그래서 간선 주에 몇 주 전 발표값이 쓰임(기준금리 66%, 중국 산업생산 62%가 3주 넘게 지난 값) | 월별·분기별 변수 전부 | 실제 발표일(release calendar) 열 추가. 주 t에 실제로 발표가 있었는지 표시 |
| 컨센서스 없음 | 뉴스는 "예상 상회/하회"를 말하는데 실제 값만 있음 | NFP, CPI, ISM, 중국 PMI, 중국 산업생산 | 컨센서스 값을 추가하고 서프라이즈(실제 − 예상) 열 생성 |
| 기대를 나타내는 변수 없음 | 기준금리 뉴스 대부분이 기대인데 실제 금리 수준만 있음 | 기준금리 | 연준 금리 기대를 반영하는 변수 추가(FedWatch 확률, 금리 선물 내재금리, 미국 2년물 금리 등) |
| 단위 불일치 | 생산량이 수준값이라 전월 대비 변화가 계절성 때문에 부호가 뒤집힘. 뉴스는 보통 전년 대비 증감을 말함 | 페루, INE 칠레, Escondida, El Teniente, Kamoa-Kakula | 전년 대비(yoy) 또는 계절조정 계열 추가 |
| 누적값 | 연초부터의 누적치(YTD)라 분기마다 리셋됨. E01은 코드에서 분기값으로 변환하고 있음 | Codelco YTD | db에 분기값을 따로 저장 |
| 값 유형 메타데이터 | 변수 값이 수준인지, 이미 변화량인지, 증가율인지 표시가 없음. 그래서 분석 코드가 변화량을 한 번 더 차분할 수 있음 | NFP 변화, ICSG balance·stock change, CPI mom, yoy 계열 | 변수마다 수준 / 변화 / 율 메타데이터 추가 |
| 빠진 변수 | 답지에 매핑했는데 `db/copper.parquet`에 열이 없음 | 차이신 PMI `Com_PMI_Manufacturing_HSBC_China`(commodity DB에는 2005-09부터 있음) | parquet를 만들 때 이 열을 포함 |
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

### 2026-11-27 (2차): 매핑 정리 212행
- **방법·검증**: 1차와 같다. 두 번에 나눠 반영했다(186셀, 26셀). 수정 전후 비교에서 바뀐 셀은 모두 D열이었고, 계획과 정확히 일치했다.
- **기사 확인**: 시트의 `grain_id`로 `raw.news` 본문을 찾아 대조했다.

| col_name | 처리 | 행 |
|---|---|---|
| `Com_ICSG_Cu_refined_balance` | ICSG의 월간 실적 수급을 인용한 9행만 남김. ICSG 연간 전망(11행)과 ICSG를 인용하지 않은 일반 서술은 비움(133). "COMEX 재고 급증·LME 재고 감소" 1행은 `Com_CME_Cu_inv`로 옮김 | 134 |
| `Com_PMI_Manufacturing_HSBC_China` ← `Com_Econ_CN_pmi_mfg` | 차이신 제조업 PMI 25행을 기존 aastocks 시리즈로 옮김(값이 S&P Global 발표와 일치, 2026-10 52.0). "차이신 서비스업 PMI 호조" 1행은 비움 | 26 |
| `Com_ICSG_Cu_stock_change` | ICSG를 인용한 기사는 없었음. SHFE 주간 재고 1행은 `Com_SHFE_Cu_Inv`로, COMEX 재고 1행은 `Com_CME_Cu_inv`로 옮김. 중국 사회재고·보세재고, 다중 거래소, 일반 서술 16행은 비움 | 18 |
| `Com_Econ_US_ism_manufacturing_pmi_official` | ISM을 명시하지 않은 "제조업 활동 지표 부진", "제조업 경기 반등", "미국·중국 제조업 활동 개선 조짐" 비움 | 12 |
| `Com_Econ_US_cpi_mom__release_actual` | CPI를 명시하지 않은 "물가 상승세 둔화", "물가지표 발표 대기", "인플레이션 고착·압력", 연준 기대 2행 비움. 기준금리가 보류라서 연준 기대 2행은 옮기지 않음 | 9 |
| `Com_CME_Cu_inv` | "미국 외 지역 구리 재고 부족" 비움 | 7 |
| `Com_Cochilco_Escondida_Copper_Production` | 에스콘디다를 명시하지 않은 "칠레 구리 광산 파업", "공급 차질 우려", "생산 감소" 비움 | 4 |
| `Com_Codelco_Own_Copper_Production_YTD_KTMF` ← `Com_INE_Chile_Copper_Mine_Production_TMF` | "칠레 코델코 구리 생산 감소" 1행 옮김 | 1 |
| `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | NFP를 명시하지 않은 "고용시장 둔화" 비움 | 1 |
| **합계** | | **212** |

- **이슈 아님으로 정리**: LME live warrants 매핑.

**아직 반영하지 않은 곳**: 로컬 `db/answer.xlsx`와 이 파일을 읽는 노트북(`docs/is_feature_causal/copper.ipynb`, `experiment/E0*.ipynb`)은 1·2차 수정 전 답지 기준이다. 시트를 다시 내려받아야 반영된다.

## 우선순위 (남은 작업)
1. **답지**: 중국 산업생산의 "중국 제조업 활동 위축" 1행을 PMI로 옮기고, 산업생산·소매·투자 묶음 뉴스를 남길지 정한다. 기준금리는 보류. 답지에 열은 추가하지 않는다(2026-11-27 결정).
2. **db**: 실제 발표일과 컨센서스를 추가한다. 이 둘이 없으면 서프라이즈를 말하는 뉴스는 검증할 수 없다. `db/copper.parquet`에 차이신 PMI 열을 넣는다.
3. **로컬 갱신**: `db/answer.xlsx`를 시트에서 다시 내려받는다.

## 참고: 노트북 쪽 이슈
`copper.ipynb` scatter의 x는 0 이하 값이 있는 계열을 차분한다. 그래서 이미 변화량인 변수(NFP 변화, ICSG stock change, CPI mom 등)가 한 번 더 차분된다. 답지나 db가 아니라 노트북 쪽에서 고칠 문제다.
