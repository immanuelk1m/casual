# 금: 답지·db 수정 필요 사항

`docs/issue_copper.md`에서 나온 구리 이슈가 금 탭에도 있는지 확인했다(2026-11-28).
- **대상**: 구글 시트 [`commodity_weekly_drivers` › `금`](https://docs.google.com/spreadsheets/d/1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc/edit?gid=1141191973#gid=1141191973)
- **범위**: 25,286행(2020-01-05~2026-11-22), 매핑 12,130행. 구리 8차와 마찬가지로 2020~2022 행이 붙어 있어 시트 전체를 대상으로 했다.

상태 표시는 다음과 같다.
- ✔ 반영됨
- ◐ 일부 반영됨
- ☐ 남음
- – 해당 없음

## 구리 이슈 대조

| 구리 이슈 | 금 | 내용 |
|---|---|---|
| 비슷한 다른 지표에 붙은 오매핑 (ADP·실업수당 → NFP, PCE → CPI 등) | ✔ 있었음, 고침 | NFP 252행, CPI 계열 33행, 달러지수 502행 |
| 금리 기대 뉴스가 기준금리 수준에 붙음 | ✔ 있었음, 고침 | 기준금리 98행 → 2년물. 달러지수의 기대 뉴스 273행 → 2년물 |
| 출처를 명시하지 않은 서술이 출처 특정 변수에 붙음 (ICSG 사례) | ✔ | 1차 24행. 2차에서 WGC 분기 수요 2계열에 ICSG 기준 적용(3절 2차) |
| 주 키 (기사 게재일이 주 밖) | – | 25,286행 모두 주 `(t−7, t]` 안 |
| 발표 주가 아닌 주에 붙은 행 | ✔ 확인함 | 476행 본문 대조: 유지 266, 이동 167, 비움 43 |
| 답지 변수가 db에 없음 | ✔ 있었음, 고침 | `Com_BLS_CPI_All_Items_US_NSA_YoY_Pct` 47행 |
| 발표 시점 (발표일 계열 없음) | ☐ | 월·분기·연 변수 65개(2,717행)에 발표일 기준 계열이 없음 |
| 컨센서스 없음 | ☐ | "예상 상회/하회" 요인인데 `__release_forecast`가 없는 행이 많음 |
| 단위·YTD·값 유형 | ☐ | 2절 |
| 노트북 수익률 (월물 교체) | ☐ | `gold.ipynb`가 `pct_change`로 계산함 |

## 1. 답지(구글 시트 `금`)에서 고칠 부분

| 상태 | 항목 | 문제 | 수정 방향 |
|---|---|---|---|
| ✔ | WGC 중앙은행 순매입 `Com_WGC_Gold_Demand_Trends_Central_Bank_Net_Purchases_Tonnes` (2차: 1,071행 → 유지 28, 인민은행 60, 비움 983) | "중앙은행 금 매입" 등 1,069행을 모두 유지했다. 요인이 이 변수가 재는 양을 직접 말하기 때문이다. 다만 구리의 ICSG 기준(출처를 인용한 행만 남김)을 똑같이 적용하면 WGC를 인용하지 않은 행은 비워야 한다 | 기준을 정한 뒤 다시 판정. 인민은행 단독 매입 뉴스는 `Macro_PBOC_China_Gold_Reserves_Million_Troy_Ounces`로 옮길지도 함께 정함 |
| ✔ | WGC 투자수요·총수요 (2차: 투자수요 90행 → 유지 1, 비움 89) | "안전자산 금 수요 증가" 같은 일반 서술이 분기 WGC 수요에 붙어 있음(투자수요 88행). 위 항목과 같은 기준 문제 | 위와 함께 정함 |
| ◐ | 본문 부족 14행 (2차에서 방향 불일치·적합성 대상인 행은 본문 대조) | 본문이 300자 미만이라 판정하지 못하고 유지함 | 필요하면 원문 링크로 확인 |

## 2. db(`db/gold.parquet`)에서 고칠 부분
시트로는 고칠 수 없어 기록만 했다.

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|---|
| ☐ | 발표 시점 | 월·분기·연 변수 65개(2,717행) 모두 발표일 기준 계열이 없음. NFP는 `Com_Econ_US_nonfarm_payrolls__release_actual`이 있으나 gold.parquet에는 없음 | WGC 분기 계열(중앙은행 112주, 투자수요 46주), 인민은행 보유량(44주), PCE, PPI, CPI yoy, ISM | 구리 3·6차처럼 `__release_actual`과 `__is_release` 추가 |
| ☐ | 컨센서스 없음 | "예상 상회/하회" 요인인데 컨센서스가 없음 | BLS 고용(381행), PCE(56), ISM(27), 실업수당(26), 내구재(17), 컨퍼런스보드(12) | `__release_forecast` 추가, 서프라이즈 열 생성 |
| ☐ | CPI 2025-11분 발표일 | CPI 발표일 계열에 2025-11분(2025-12-18 발표)이 없어 그 주의 CPI 12행이 A5로 잡힘 | `Com_Econ_US_cpi_mom__release_actual` | 구리 문서에 남은 CPI 2025-11 결정과 같이 처리 |
| ☐ | 빠진 변수 | 답지 변수 79개(464행)가 gold.parquet에 없음. 이번 이동으로 2년물, 실질금리(TIPS), PPI, 실업수당 행이 늘었으므로 다시 셀 것 | 내구재, CPI mom, 은 가격, ECB 예금금리, 영국 기준금리 등 | parquet 생성 시 포함 |
| ☐ | 값 유형·부호 | WGC 주간 ETF: "유입"은 Inflows 계열, "유출"은 Net Flows 계열에 붙음 | `Com_WGC_Weekly_Gold_ETF_Global_Inflows_Net_Flows_USD`, `Com_WGC_Weekly_Gold_ETF_Net_Flows_USD` | 수준 / 변화 / 율 메타데이터, 두 계열 정의 확인 |
| ◐ | 단위 | 월간 수준값 무역 계열 | 인도 금 수입(9행), 스위스 금 수출(4행) | 전년 대비 계열 추가. 2026-11-30: 노트북 scatter x는 52주 전 대비로 근사했다(`X_KIND`, `issue_copper.md` "참고: 노트북 쪽 이슈"). db 계열 추가는 남음 |

## 3. 처리 내역

### 2026-11-28 (1차): 구리 기준 감사, 시트 1,113행 수정
- **자동 점검** (scratchpad `scripts/check.py`)
  - A4(기사 게재일이 주 밖): 0행
  - A5(발표일 계열이 있는 변수인데 발표 주가 아님): 476행
  - A6(manifest에 없는 변수): 47행
- **판정**: 쌍 591개를 요인 문구로 1차 분류했다(유지 389, 이동 86, 비움 64, 행별 52). 행별 쌍, A5 행, 달러지수 "동결" 행 888행은 `raw.news` 본문으로 판정했다.
  - 이동은 탭에 이미 있는 변수로만 했다. 예외는 2년물(금리 기대)뿐이다.
  - 검수에서 GPR → WGC 투자수요 이동 13행은 본문이 WGC를 인용하지 않아 비움으로 바꿨다.
- **시트 수정**: 쓰기 직전 대상 1,113행의 행 번호, grain_id, 요인, col_name이 라이브 시트와 같은지 확인했다. 그다음 `values batchUpdate`로 D열만 바꿨다. 수정 전후 비교에서 바뀐 셀은 1,113개였고, 모두 D열이었으며 계획과 정확히 일치했다.

| col_name | 처리 | 예시 `요인` | 행 |
|---|---|---|---|
| `fed_h10_nominal_broad_dollar_index_daily` | → 2년물 `Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury` | 기준금리 인하 기대, 인상 전망, 결정 앞둔 관망 | 273 |
| `fed_h10_nominal_broad_dollar_index_daily` | → `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | 기준금리 동결 (FOMC 주 103행, 직전 결정 보도 16행) | 119 |
| `fed_h10_nominal_broad_dollar_index_daily` | → `Com_BLS_PPI_Final_Demand_MoM_Pct` | 생산자물가 예상 상회·하회·발표 대기 | 96 |
| `fed_h10_nominal_broad_dollar_index_daily` | 비움 | 금 선물 매도세, 경기 둔화 우려 등 | 10 |
| `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | 비움 (탭에 ADP·JOLTS 변수 없음) | ADP 민간고용, JOLTS, 감원, 보고서를 인용하지 않은 노동시장 서술 | 155 |
| `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | → `Macro_DOL_US_Initial_Claims_SA_Persons` | 신규 실업수당 청구 증가·감소 | 81 |
| `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | → `Com_BLS_CPS_Unemployment_Rate_Pct` | 실업률 상승·하락 | 16 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | → 2년물 | 인상 전망 59, 인하 기대 14, FOMC가 없는 주의 동결 기대 25 | 98 |
| `Com_EPU_Gpr_Daily_Gprd` | 비움 | 미·중 무역갈등, 관세 위협, 안전자산 금 수요 | 59 |
| `Com_BLS_CPI_All_Items_US_NSA_YoY_Pct` (manifest에 없음) | → `Com_Econ_US_cpi_yoy` | 소비자물가 상승률 둔화 | 43 |
| `Macro_FRED_US_10Y_Treasury_Yield` | → `Com_Home_Treasury_Gov_Daily_Treasury_Real_Yield_Curve_Rates_10_Year_TIPS` | 실질금리 상승 | 26 |
| `Com_Econ_US_cpi_yoy` | → `Macro_BEA_PCE_Price_Index_MoM_Pct` 19 / 비움 14 | 인플레이션 둔화 (본문이 PCE이면 이동, 일반 서술이면 비움) | 33 |
| `Com_Econ_US_cb_consumer` | → `Com_Econ_US_michigan_sentiment` | 미시간대 소비심리 | 9 |
| 기타 41쌍 | ISM ← 지역 연은 지수·S&P PMI, ECB·BOJ 금리 전망, WGC 총수요 ← 투자수요 등 | | 95 |
| **합계** | 이동 835, 비움 278 | | **1,113** |

- **발표 주가 아닌 476행**: 유지 266(지난 발표 인용, 발표 대기, 직전 결정 보도), 이동 167, 비움 43.
- **고치지 않은 것**: WGC 중앙은행·투자수요 기준(1절), 본문 부족 14행, 2020~2022년 행 중 판정 대상이 아닌 행(이번에 바뀐 2020~2022년 행은 15행).
- **노트북**: `gold.ipynb`를 새 답지(2020-01~, 360주)로 다시 실행했다. 오류는 0이다. 간선 1,441쌍(2023~ 답지)이 1,732쌍이 되었고 scatter 점도 1,732개다. "parquet에 없는 변수" 행은 435에서 794로 늘었다. 2년물, PPI, 실업수당, TIPS로 옮긴 행이 gold.parquet에 없기 때문이다. 노트북 코드는 고치지 않았다.
- 판정표는 scratchpad `audit/final_금.csv`, 수정 전 시트는 `audit/before_금.json`에 있다.

### 2026-11-28 (2차): 실제 데이터·본문 대조 (codex 병렬 판정), 시트 2,647행 수정
- **목적**: `gold.ipynb` 간선 행(현재 gold.parquet 59열 기준 11,699행)에서 요인이 말하는 변수 움직임이 그 주 실제 데이터와 맞는지, 본문이 그 변수를 가리키는지 확인했다. 키워드 룰은 쓰지 않았고, codex CLI(`codex exec`, reasoning medium)를 6개씩 병렬로 돌려 판정했다.
- **1단계 (쌍 판정)**: (요인, col_name) 421쌍마다 기대 방향(up/down/none/unclear), 기대·전망 여부, 적합성(ok/move/blank/needs_body)을 판정했다. 일반 "미 국채 수익률 상승·하락" → 10년물 3쌍(1,230행)은 needs_body로 나왔다. 대표 계열 원칙에 따라 ok로 바꿨다.
- **불일치 추출**: 다음 4,703행을 2단계로 보냈다.
  - 기대 방향과 실제 변화 부호가 반대이거나 0인 행: 3,326. 일간·주간 계열은 주간 변화, 월·분기 계열은 최근 발표값 변화로 비교했다.
  - 발표일 계열인데 그 주에 발표가 없고 기대 서술도 아닌 행: 49
  - 적합성이 ok가 아닌 행(WGC 두 계열 포함): 1,737
- **2단계 (행 판정)**: codex에 기사 본문(`raw.news`), 그 주 데이터(주간 변화, 최근 발표 변화, `__is_release`, FOMC 주, 금 수익률), 1차 기준을 주고 keep/move/blank로 판정하게 했다. 사용자가 정한 기준은 두 가지다.
  - 방향 불일치는 본문으로 판정한다. 그 주 안의 실제 움직임(장중, 특정일)이면 유지하고, 다른 주 회고·일반 서술이면 비운다.
  - WGC 분기 수요에는 ICSG 기준을 적용한다. WGC를 인용한 행만 유지하고, 인민은행 단독 뉴스는 인민은행 보유량으로 옮긴다.
  - 본문을 3,000자에서 자른 1차 판정 가운데 non-keep 1,868행은 전문(최대 20,000자)으로 다시 판정했다. 239행이 바뀌었다(blank → keep 202, blank → move 22 등).
- **검수**: 출력 264묶음 모두 스키마 통과, 행 누락·중복 0, 탭 밖 변수 0. 표본 8행을 본문과 직접 대조했고 모두 맞았다.
- **시트 수정**: 쓰기 직전 대상 2,647행의 주, 요인, col_name, grain_id가 스냅샷과 같은지 확인했다. 그다음 `values batchUpdate`(RAW)로 D열만 바꿨다. 수정 전후 비교에서 바뀐 셀은 2,647개였고, 모두 D열이었으며 계획과 정확히 일치했다.

| col_name | 판정 행 | 유지 | 이동 | 비움 | 주된 사유 |
|---|---|---|---|---|---|
| `fed_h10_nominal_broad_dollar_index_daily` | 1,091 | 802 | 0 | 289 | 비움: 지난 주·수개월 배경으로 회고한 달러 움직임 |
| `Com_WGC_Gold_Demand_Trends_Central_Bank_Net_Purchases_Tonnes` | 1,071 | 28 | 60 (→ 인민은행 보유량) | 983 | WGC 인용 없는 "중앙은행 금 매입" 서술 |
| `Com_EPU_Gpr_Daily_Gprd` | 609 | 299 | 2 (→ EPU) | 308 | 전주 사건 회고, 관세·외교 조치 |
| `Macro_FRED_US_10Y_Treasury_Yield` | 287 | 218 | 4 | 65 | |
| `Macro_PBOC_China_Gold_Reserves_Million_Troy_Ounces` | 244 | 65 | 1 | 178 | 인민은행 언급 없는 일반 서술 |
| `Com_EIA_Daily_Europe_Brent_Spot_Price_FOB_USD_Per_Barrel` | 173 | 115 | 0 | 58 | |
| 2년물 | 170 | 89 | 0 | 81 | 그 주 기대 변화가 없는 매파·비둘기 일반론 |
| `Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons` | 142 | 38 | 0 | 104 | 지난 발표 회고, ADP 등 |
| `Com_Econ_US_cpi_mom__release_actual` | 107 | 31 | 37 (→ `cpi_yoy`) | 39 | 전년비 둔화와 전월비 상승이 엇갈린 주 |
| `Com_WGC_Gold_Demand_Trends_Investment_Demand_Tonnes` | 90 | 1 | 0 | 89 | WGC 인용 없음 |
| WGC 주간 ETF 2계열 | 156 | 51 | 0 | 105 | 그 주 유입·유출 근거 없음(전주·월간 집계 인용) |
| PCE mom | 79 | 35 | 13 (→ `pce_price_index_yoy`) | 31 | |
| TIPS / 5Y5Y 기대인플레 | 78 | 0 | 0 | 78 | 그 주 실질금리·기대인플레 움직임 근거 없음, 주간 반대 방향 |
| 기타 | 406 | 284 | 20 | 102 | |
| **합계** | **4,703** | **2,056** | **137** | **2,510** | 변경 2,647 |

- **남은 불일치**: 방향 불일치 3,326행 중 1,840행은 유지했다. 본문이 그 주 안의 실제 움직임(장중, 특정일 발표)을 말하기 때문이다. 달러 791, GPR 277, 10년물 216, 브렌트 115, 실업수당 105행이다. 발표 주 불일치는 49행에서 0행이 됐다.
- **결과**: `db/answer.xlsx`를 다시 내려받았다(`금` col_name이 계획과 일치). `gold.ipynb`를 다시 실행했다(현재 59열 parquet).
  - 오류 0, 간선 1,637쌍(수정 전 1,979), scatter 점 1,619개.
  - x/y 계산 불가 18개: CME 미결제약정 9, CME 거래량 5, UNCTAD 4. 계열이 짧아(25~34주) 그 주 이전 값이 없다. db 문제다.
  - "parquet에 없는 변수" 행은 166이다(`Com_Econ_US_pce_price_index_yoy` 등).
- **다른 탭 관련 기록**: 다시 내려받은 시트에서 `구리` 탭이 7,599행에서 6,608행이 돼 있었다(HEAD 대비 1,062행 삭제, 71행 추가). 이번 작업은 `금!D`만 썼으므로 다른 작업에서 바뀐 것이다. 확인이 필요하다.
- 판정 근거는 scratchpad `audit2/judged_all.csv`(행별 verdict·reason), 변경분은 `audit2/final_금.csv`, 수정 전 시트는 `audit2/before_금.json`에 있다.

### 2026-11-29 (3차): 주간 계열 발표 주 반영
- 공용 빌더가 W 변수를 `weekly_lag_nominal` 주만큼 뒤로 민다(`docs/issue_corn.md` 3절 3차). 금에서는 WGC 주간 ETF 2개와 `Macro_DOL_US_Initial_Claims_SA_Persons`가 1주 늦게, 즉 발표 주에 들어간다.
- 저장소의 gold.parquet가 일별 계열을 주말 마지막 값으로 쓰는 빌더 변경 이전 버전이었다. 이번에 다시 만들면서 그 변경도 함께 반영됐다.
- `gold.ipynb`를 다시 실행했다. 오류 0이다. 간선 1,637쌍, scatter 1,619점이다. 2차의 WGC ETF 비움 105행(전주 집계 인용)은 이 기준으로 다시 볼 여지가 있다.

### 2026-11-29: 공용 빌더 변경 (옥수수 5차)
- `build()`에 `fronts` 인자를 넣었고, `__release_actual`은 주의 마지막 공개값을 쓴다. gold.parquet은 다시 만들어도 이전과 같다.

### 2026-11-29 (4차): 월·분기 변수 실제 발표 주 반영 (구리·옥수수와 공통)
- **문제**: 빌더가 `dt_basis`가 없는 월·분기·연 변수를 기준기간 말로 옮겨 주에 넣었다. 실제 발표일과 두 방향으로 어긋났다.
  - 늦게 들어감: 월 중 발표 서베이(Philly Fed, Empire, 미시간, CB), 연간 NASS(6월 Acreage, 파종의향)
  - 일찍 들어감(발표 전 값이 보임): CPI·PPI·NFP·PCE·PBOC·내구재·주택착공·WGC 분기·세계은행 CMO 등 다음 달 발표 변수
- **방식(사용자 결정)**: 변수마다 `__release_actual` 쌍둥이 계열(`dt` = 최초 공개일, 값 = 현재 저장값)을 DB에 넣고, 답지 D열을 쌍둥이로 바꿨다. 구리·옥수수·금 공통이다.
  - 발표일은 일정 27개를 codex(exa 웹검색)로 기준기간마다 확인했다. 공식 일정표·보도자료를 우선했다. 근거는 `docs/release_dates_monthly.csv`(col_name, ref_dt, release_dt, evidence_url, tier, note)에 있다.
  - 이미 있던 investing.com 발표일 계열과 일치율: NFP·PPI·ISM·GDP 100%, CPI 99%, CB 89%, NBS 주택 89%, NAR 88%, 미시간 86%, BoE 84%.
  - 쌍둥이 31개, 2,017행을 넣었다. 같은 날 두 기간이 함께 공개된 경우(2025 셧다운 합본, GACC 1·2월 합산)는 최신 기간만 남겼다. 2025-10 실업률은 조사가 없어 빠졌다.
  - EPU 글로벌은 82개월 중 74개월의 공개일을 찾지 못해 제외했다(원 계열 유지, 금 11행).
- **답지**: D열 구리 152, 옥수수 104, 금 1,052셀을 바꿨다. 행 삭제는 없다. 쓰기 직전 라이브 탭이 백업과 같은지 확인했고, 쓴 뒤 예상과 셀 단위로 일치했다. `db/answer.xlsx`를 다시 내려받았다(세 탭의 col_name만 바뀜).
- **효과**: 바뀐 간선 1,260행(이미 고친 FAS 제외)에서 그 주에 실제 발표가 있던 행이 280(22%) → 963(76%)으로 늘었다. 나머지는 기사가 발표 주가 아닌 때 지표를 언급한 행이다.
- **금**: 쌍둥이 21개를 `EXTRA`에 넣었고, D열 1,052셀을 바꿨다.
  - 발표 주 일치: NFP 84 → 189/305, PPI 3 → 115/132, PBOC 1 → 95/125, CPI 전년비 0 → 73/83, PCE 30 → 75/80.
  - 노트북: 오류 0, 간선 1,637쌍, scatter 1,618, 계산 불가 19.
- **남은 점**
  - 미시간은 DB 값이 확정치라 확정치 공개일을 썼다. 기사가 예비치를 인용하면 주가 다르다(발표 주 14/41행).
  - 러시아 보유량 14행은 답지 주(2026-10~11)보다 확인된 마지막 공개(2026-07)가 이르다.
  - EPU 글로벌 11행은 공개일이 없어 원 계열로 남겼다.

### 2026-11-29 (5차): 발표일 정렬 후속 (구리·옥수수와 공통)
- **조사(codex, 9개 작업)**: 미시간 예비치 값·공개일 86/86개월. DB에 있던 예비치 8건과 날짜·값이 모두 같고, 예비치 − 확정치는 평균 −0.09다. 러시아 2026년 3분기는 2,264.32톤으로 2026-10-20에 공개됐고, 2022년 4개 분기는 2023-03-22 소급 공개였다. CBR 월간 실물량(백만 온스)은 85개월이고 공개일은 75개월분을 확인했다. EPU는 ALFRED 최초 수록일 82개월(공개일 상한, 기준월 뒤 중앙값 67일)이다. MDIC 빈칸 33개월, NASS 에탄올용·판매율 공개일, UNCTAD 3개월(게시 확인일, 상한)도 확인했다. 조사 중 exa 크레딧 한도에 걸려 일부는 일반 웹 검색으로 대체했다. 근거는 `docs/release_dates_monthly.csv`에 추가했다(2,070 → 2,568행).
- **DB**
  - `Econ_UMich_Consumer_Sentiment_Index_Preliminary_Release`에 예비치 78행을 넣고 `dt_basis='publication'`을 설정했다.
  - 러시아 WGC 계열에 2026Q3 값과 쌍둥이 행을 넣었다.
  - 새 열 `Com_CBR_Monthly_Gold_Reserves_Volume_Mn_Troy_Oz`를 만들고, 그 쌍둥이와 CBR USD 쌍둥이, EPU 쌍둥이를 넣었다.
  - MDIC·UNCTAD 빈칸을 채웠고, NASS 쌍둥이 2개를 만들었다. NASS 판매율은 판매연도 12개월치를 9월에 한꺼번에 공개해, 쌍둥이가 연 1행이다.
- **행별 판정**(codex, 338행, 공용 judge `docs/is_feature_causal/release_dates/judge/`): 발표 주가 아닌 쌍둥이 간선(구리 14, 옥수수 34, 금 224), 미시간 41, 러시아 14, EPU 11.
  - 발표 주가 아닌 간선은 거의 모두 시점불일치였다(예상·대기·지난 발표 인용). 구리 규칙대로 삭제했다.
  - 처리표는 `docs/issue_release_followup.csv`다.
- **시트**: 쓰기 직전 라이브 탭이 백업과 같은지 확인했고, 쓴 뒤 예상과 셀 단위로 일치했다. 구리 6,386 → 6,372, 옥수수 8,461 → 8,429, 금 25,286 → 25,052행이다. `db/answer.xlsx`를 다시 내려받았다.
- **결과**: 발표일 기준 간선 가운데 그 주에 발표가 있는 행이 구리 134/134, 옥수수 244/246, 금 1,153/1,163이다.
- **금**
  - 미시간 41행: 예비치를 인용한 25행은 예비치 계열로 옮겼다. 확정치 OK 12행은 유지했다. 2행은 문구를 고쳤고("미시간대 4월 소비심리지수 확정치 예상 상회"), 2행은 삭제했다.
  - 러시아 14행: 기사가 인용한 7,280만 온스가 CBR 월간 실물량(10/20 공개)과 맞아, 모두 CBR 쌍둥이로 옮겼다.
  - EPU 11행: ALFRED 상한 날짜로는 기사 시점(관세·선거 등 사건 당일)과 맞지 않아 시점불일치로 삭제했다.
  - 발표 주가 아닌 224행: 221행 삭제, 2행 이동(CPI 쌍둥이), 1행 유지.
  - 노트북: 오류 0, 간선 1,546쌍, scatter 1,532, 계산 불가 14.

## 우선순위 (남은 작업)
1. **답지**
   - 일간 5변수(달러, GPR, 10년물, 브렌트, 실업수당) 간선의 전수 판정. 6차 표본 180행에서 66행(37%)이 삭제 판정이었다. 특히 브렌트 25/36, GPR 18/36이다. 표본 밖 행은 손대지 않았다.
   - 본문 부족 행.
2. **db**: 컨센서스, 2025-11 CPI, CME 금 거래량·미결제약정 과거치, BLS 노동생산성 2026Q2 값(원 계열 공백)을 처리한다.
3. **노트북**: 6차에 `gold_front_pct`와 `__is_release` 기준으로 고쳤다(구리와 같은 코드).

## 최종 검토 (2026-11-30): 답지 ↔ DB 100% 대조
기준은 Postgres `value`·`value_manifest`다(parquet는 기준이 아니다). 합격 기준은 `docs/is_feature_causal/final_audit/audit.py`이고, 6탭 모두 위반 0으로 exit 0이다.
- 검사: F1 manifest 없음, F2 값 없음, F3 계열 시작 전, F4 빈도 창보다 오래된 값, F5 발표일 계열인데 그 주 발표 없음, F6 등락률 ≠ `raw.futures_front_weekly`, F7 중복·작용 값, F8/F9 월·분기·연 원 계열(발표일 쌍둥이로 바꿔야 함).
- 금 탭: 25,052행 → **24,985행**. 쌍둥이·동일 계열 전환 105행, 행 삭제 67행(발표 주 아님·중복), D열 비움 12행(그 주 DB 값·발표일 공식 출처 없음), 더 맞는 변수로 이동 3행, 예외 유지 1행(`final_audit/accepted.csv`).
- DB(6탭 공통): codex 백필 493값·42열(`docs/backfill_values.csv`, 열마다 DB와 겹치는 값 2개 이상 일치할 때만 넣음), 새 발표일 쌍둥이 `__release_actual` 153열 2,948행(근거 `docs/release_dates_monthly.csv`), riotinto handler 백필(petronet·worldbank·api·esmis·comtrade·ECB), 발표일 계열 20열에 `dt_basis='publication'` 표시.
- 행별 판정: codex 3차례(3,464·503·48행). 기록은 `docs/issue_final_review.csv`(round = judge_r2~r4). 규칙은 18차와 같다(시점불일치 → 삭제, 오매핑 → 이동 또는 비움, 발표일을 공식 출처로 확인하지 못한 기준기간에 걸린 행은 삭제하지 않고 D열만 비움).
- 남은 사항: CME COMEX 금 미결제약정 과거치는 공식 출처로 확인하지 못했다.
- 답지 `db/answer.xlsx`를 시트에서 다시 내려받았다(감사 스냅샷과 col_name·grain_id 일치 확인).

## 2026-11-30 (6차): 남은 처리건 (옥수수 8차와 공통)
최종 검토(위) 뒤의 라이브 탭(24,985행)을 기준으로 했다. 처리표는 `docs/issue_remaining_20261130.csv`, 스크립트는 `docs/is_feature_causal/remaining_20261130/`에 있다.
- **노트북**: `gold.ipynb`를 구리 노트북 코드로 맞췄다.
  - y는 `gold_front_pct`다. 시트 등락률과 360주 모두 같다. 이전 `pct_change`에서는 5주가 부호가 반대였다.
  - x는 `__is_release` 기준이다. `exog`에서 `__is_release` 열을 뺐다.
- **parquet**: 답지 col_name 가운데 parquet에 없던 43열을 `EXTRA`에 넣었다. 그래서 "parquet에 없는 변수"는 106행에서 0이 됐다. 기존 열 값은 그대로다.
- **codex 판정**(구리 10~12차 규칙)
  - 새로 parquet에 들어간 열의 106행: 유지 45, 삭제 49, 비움 11(더 맞는 열이 parquet 밖)이다.
  - 2차 "방향 불일치 유지 1,840행"은 원 목록이 남아 있지 않았다. 그래서 현재 간선에서 일간 5변수마다 36행씩 무작위 표본 180행을 뽑았다(seed 20261130).
    - 결과는 유지 110, 문구 수정 4, 삭제 66(37%)이다. 삭제 사유는 데이터불일치 39, 시점불일치 12, act_logic=no 10, 기타 5다.
    - 변수별 삭제는 브렌트 25/36, GPR 18/36, 실업수당 9/36, 10년물 7/36, 달러 7/36이다.
    - 계획한 기준(20%)을 넘었지만 표본 밖 행은 손대지 않았다. 전수 판정은 따로 결정한다.
- **계산 불가 쌍** 14 → 0
  - CME 금 거래량 1행(3864, 계열이 2023-03-10 시작)과 BLS 노동생산성 1행(24820, DB에 2026Q2 값 없음)은 삭제했다.
  - Eurostat GDP는 2024Q3 공개일(2024-10-30) 행을 쌍둥이에 넣었다.
  - 나머지는 parquet 변수 추가와 판정 삭제로 없어졌다.
- **시트**: 24,985 → **24,868행**, C열 4셀, D열 11셀이다. 쓴 뒤 셀 단위로 일치했고, `audit.py`는 6탭 위반 0이다.
- **노트북 결과**: 오류 0, 간선 1,562쌍, scatter 1,562, 계산 불가 0.
