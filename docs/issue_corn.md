# 옥수수: 답지·db 수정 필요 사항

`docs/issue_copper.md`에서 나온 구리 이슈가 옥수수 탭에도 있는지 확인했다(2026-11-28).
- **대상**: 구글 시트 [`commodity_weekly_drivers` › `옥수수`](https://docs.google.com/spreadsheets/d/1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc/edit?gid=1052749325#gid=1052749325)
- **범위**: 9,876행(2020-01-05~2026-11-22), 매핑 4,260행.

상태 표시는 다음과 같다.
- ✔ 반영됨
- ◐ 일부 반영됨
- ☐ 남음
- – 해당 없음

## 구리 이슈 대조

| 구리 이슈 | 옥수수 | 내용 |
|---|---|---|
| 비슷한 다른 지표에 붙은 오매핑 | ✔ 있었음, 고침 | WASDE 생산 ← 단수 71행, 달러지수 ← ECB·CPI·관세 20행, GPR ← 유가 28행 |
| 금리 기대 뉴스가 기준금리에 붙음 | ✔ 있었음, 고침 | 11행 → 2년물 |
| 출처를 명시하지 않은 서술이 출처 특정 변수에 붙음 | ✔ 있었음, 고침 | 6월 Acreage ↔ Prospective Plantings, WASDE ↔ NASS 분기재고, FAS PSD 연간 ↔ WASDE, IMF WEO, 민간 추정치 → Conab·WASDE |
| 주 키 | – | 모두 주 안 |
| 발표 주가 아닌 주에 붙은 행 | ✔ 확인함 | 4행: 이동 3, 비움 1 |
| 답지 변수가 db에 없음 | – | 없음 |
| 발표 시점 | ◐ | WASDE 7개·Conab 1개는 발표일 기준으로 고침(3절 3차). NASS 분기재고·6월 Acreage·파종의향 등은 남음 |
| 컨센서스 없음 | ☐ | NASS 분기재고(45행), WASDE 기말재고(13), 파종의향·6월 면적(16)의 "예상 상회/하회" |
| 단위·값 유형 | ☐ | 2절 |
| 노트북 수익률 (월물 교체) | ☐ | `corn.ipynb`가 `pct_change`로 계산 |

## 1. 답지(구글 시트 `옥수수`)에서 고칠 부분

| 상태 | 항목 | 문제 | 수정 방향 |
|---|---|---|---|
| ✔ | 큰 쌍의 일부만 본문 확인 | 2차에서 간선 4,011행 전부를 본문과 대조했다 | 3절 2차 |
| ☐ | 세계은행 월간 가격 | CBOT 일간 선물 col이 없어, 일간 가격 변동 뉴스가 세계은행 CMO 월간 가격(SRW 밀 186행, 대두 178행)에 붙어 있음 | 일간 선물 계열이 db에 생기면 옮김 |
| ☐ | 중복 col | 작황 col 2개(QuickStats, Crop Progress 18주), 수확률 col 2개, WASDE 생산 수준·변화 col 2개로 매핑이 갈림 | 하나로 통일 |
| ☐ | 본문 부족 116행 | 2차 기준. 유지함 | |

## 2. db(`db/corn.parquet`)에서 고칠 부분

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|---|
| ◐ | 발표 시점 | 월·분기·연 변수 61개(1,977행)에 발표일 계열이 없음. WASDE 7개·Conab 1개는 3차에서 고침 | WASDE 기말재고(340행)·생산(135)·변화(169), Conab(147), 6월 Acreage, 파종의향, NASS 분기재고 | `__release_actual`·`__is_release` 추가 |
| ☐ | 연간 계열 | 연간(A) 변수 19개(286행). 월간 수정을 연간 값 하나로 저장해 주별 변화가 거의 없음 | FAS PSD 미국 생산·소비, 중국 수입, 6월 Acreage, 파종의향 | 발표 차수(vintage)별 값 저장 |
| ☐ | 컨센서스 없음 | 위 대조표 참고 | NASS 분기재고, WASDE, 면적 | 사전 예상치 추가 |
| ☐ | 단위 | 수준값 생산·수출 12개(426행) | Conab, WASDE 생산·수출, 브라질 수출 | 전월 대비 수정폭 계열 |
| ☐ | 빠진 변수 | 답지 변수 73개(382행)가 corn.parquet에 없음. 이번 이동으로 WASDE 단수, 2년물 등이 늘었으니 다시 셀 것 | WASDE 단수, EU 수입, 작황 등 | parquet 생성 시 포함 |
| ☐ | YTD | NBS 돼지고기 생산 YTD(1행) | | 월별 값 |
| ✔ | 주간 계열 시점 | 2차 대조에서 기사가 인용한 수치가 그 주 parquet 값이 아니라 직전 관측값인 경우가 많았다. 기준 주로 인덱싱돼 x가 한 주 어긋난다 | FAS 수출 판매(mismatch 124), EIA 에탄올 생산(92) | 3차: 빌더가 `weekly_lag_nominal`만큼 뒤로 민다 |
| ✔ | WASDE 값 반영 시점 | 2차 mismatch 행의 99%에서 `released_this_week=False`이고, 기사가 보도한 WASDE 값이 그 주에 없다 | WASDE 미국 기말재고(148), 세계 기말재고(80), 생산 변화(76) | 3차: manifest `dt_basis='publication'` |

## 3. 처리 내역

### 2026-11-28 (1차): 구리 기준 감사, 시트 312행 수정
- **자동 점검**: A4 0행, A5 4행, A6 0행.
- **판정**: 쌍 385개를 요인 문구로 분류하고, 애매한 쌍은 본문으로 판정했다(본문 판정 후 유지 58행, 본문 부족 8행).
- **검수**: 6월 Acreage → 파종의향(Prospective Plantings) 이동 39행 가운데 26행을 비움으로 바꿨다. 본문이 Prospective Plantings를 인용하지 않았거나, 발표 주(3/25~4/10) 밖의 2~3월 Outlook Forum·민간 추정 기사였기 때문이다.
- **시트 수정**: 수정 전후 비교에서 바뀐 셀은 312개였고, 모두 D열이었으며 계획과 정확히 일치했다.

| col_name | 처리 | 예시 `요인` | 행 |
|---|---|---|---|
| `Com_USDA_WASDE_U_S_Corn_Production_Latest_Projected_Level` | → `Com_USDA_WASDE_U_S_Corn_Yield_Latest_Projected_Level` | 단수 상승, 단수 하락 전망 | 71 |
| `Com_USDA_FAS_Production_Supply_And_Distribution_PSD_Online_United_States_Corn_Production` | → `Com_USDA_WASDE_U_S_Corn_Production_Latest_Projected_Change_From_Previous_Release` | 생산 전망 상향·하향 | 63 |
| `Com_EPU_Gpr_Daily_Gprd` | → `Oil_EIA_Cushing_WTI_Spot_Price_Daily_USD_Per_Barrel` 28 / 비움 5 | 국제 원유 가격 상승·하락 / 비료·물류 | 33 |
| `Com_USDA_NASS_QuickStats_Corn_June_Acreage_Acres` | 비움 27 / → `Com_USDA_NASS_Prospective_Plantings_CORN_ACRES_Planted` 13 | 2~4월 재배면적 기사 | 40 |
| `Com_USDA_NASS_Prospective_Plantings_CORN_ACRES_Planted` | → `Com_USDA_NASS_QuickStats_Corn_June_Acreage_Acres` | 6월 말 Acreage 보고서, 8월 면적 수정 | 15 |
| `fed_h10_nominal_broad_dollar_index_daily` | 비움 | ECB 금리 인상, CPI, 관세 | 20 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | → 2년물 | 결정 대기, 인상 전망 | 11 |
| `Com_IMF_WEO_Gross_Domestic_Product_GDP_Constant_Prices_Percent_Change_World` | 비움 (본문에 IMF 없음) | 세계 경기 둔화 | 7 |
| `Com_WorldBank_CMO_Monthly_Price_WheatUsSrw` | 비움 | KC·봄밀·러시아산 밀 가격 | 5 |
| WASDE 기말재고 ↔ NASS 분기재고 | 서로 이동 | 분기재고 예상 상회 / 기말재고 증가 | 7 |
| 기타 | 수확 진척, 민간 추정치(StoneX·Agroconsult 등) 비움 등 | | 40 |
| **합계** | 이동 234, 비움 78 | | **312** |

- **노트북**: `corn.ipynb`를 새 답지(2020-01~, 311주)로 다시 실행했다. 오류는 0이다. 간선 1,287쌍(2023~ 답지)이 1,307쌍이 되었고, scatter 점은 1,306개다. 노트북 코드는 고치지 않았다.
- 판정표는 scratchpad `audit/final_옥수수.csv`에 있다.

### 2026-11-28 (2차): 간선 전 행을 codex 병렬로 대조, 시트 924행(996셀) 수정
- **대상**: `corn.ipynb`의 간선 행 전부다. col_name이 parquet의 37개 외생변수에 있는 4,011행이다.
- **입력**: 행마다 다음을 붙였다.
  - 변수 변화 x(노트북 `release_change`와 같다)
  - 그 주 옥수수 수익률(`corn_front_pct`)
  - 그 주 발표 여부(`released_this_week`)
  - `raw.news` 본문 앞 4,000자
- **1차 판정**
  - codex CLI(`codex exec`, reasoning medium) 6개를 병렬로 띄웠다. 60행 청크 72개를 처리했다.
  - 키워드 규칙은 쓰지 않았다. 모든 행을 본문으로 판정했다.
  - 규칙은 구리 RULES에 데이터 정합(B)과 작용 판정(C)을 더한 것이다.
- **2차 재판정**: 1차 결과가 너무 엄격해서 clear·flip 1,529행을 보완 규칙으로 다시 판정했다(codex 6개).
  - 세계은행 밀·대두 가격은 대리 변수로 유지한다. 1절 결정과 같다.
  - WTI는 근월물 선물, 브렌트 기사도 유지한다.
  - USDA 일일 수출 판매 속보는 같은 FAS 프로그램이라 유지한다.
  - 공식 발표 전 시장 예상과 지난 발표 인용은 유지한다. 독자 민간 추정만 비운다.
  - 요인 문구 자체가 본문과 모순되는 행은 flip하지 않는다.
- **검수**: 비움·이동·flip에서 각 8~12행을 골라 본문을 직접 읽었다. 모두 타당했다.
- **시트 수정**: D열 753셀(비움 579, 이동 174), E열 243셀(작용 flip)이다.
  - 쓰기 전에 924행의 row, grain_id, 요인, col_name, 작용이 라이브 시트와 모두 일치하는지 확인했다.
  - 수정 전후를 비교했다. 바뀐 셀은 996개로 계획과 정확히 같고, 모두 D·E열이다.
  - `db/answer.xlsx`를 다시 받아 924행이 계획과 모두 같은지 확인했다.

| col_name | 처리 | 예시 `요인` | 행 |
|---|---|---|---|
| `…FAS_Export_Sales…Weekly_Net_Sales` | → AMS 수출 검사 66 / → WASDE 수출 전망 32 / 비움 10 | 미국 옥수수 수출 호조(본문이 선적 실적이나 WASDE 수출 상향을 다룸) | 108 |
| `Com_Conab_Brazil_Corn_Production_Estimate_Million_Tonnes` | 비움 | 브라질 생산 증가. 본문은 StoneX·AgRural·Safras 등 민간 추정이거나 일반 풍작 서술이다 | 107 |
| `…WASDE_U_S_Corn_Production…Change_From_Previous_Release` | → 생산 수준 22 / → 단수 17 / 비움 48 | 생산 전망 상향·하향(발표 전 민간 추정, FAO 등) | 89 |
| `…WASDE_U_S_Corn_Ending_Stocks…` | 비움 56 / → NASS 분기재고 7 / → 세계 재고 1 | 기말재고 증가·과다(민간 추정, 분기재고 수치) | 64 |
| `…NASS…Grain_Sales_Pct_Of_Marketing_Year` | 비움 | 미국 농가 판매(일간 현물 매도 시황, 월간 판매 비중 미인용) | 46 |
| `…NASS…CORN_FOR_FUEL_ALCOHOL_USAGE…` | 비움 30 / → EIA 에탄올 3 | 에탄올용 수요 증가·부진 | 33 |
| `…WASDE_U_S_Corn_Yield…` | 비움 27 / → 생산 변화 3·수준 2 | 단수 상승(Pro Farmer 투어 등) | 32 |
| `…NASS_QuickStats_Corn_June_Acreage_Acres` | 비움 | 재배면적 증가(1월 수확면적 수정, 발표 전 일반론) | 29 |
| `conab_weekly_brazil_safrinha…planting_progress_pct` | 비움 27 / 이동 1 | 브라질 2기작 파종 지연(민간·지역 관측) | 28 |
| 기타 21개 변수 | 비움 199 / 이동 18 | | 217 |
| **D열 합계** | 비움 579, 이동 174 | | **753** |

- **작용 flip 243행**: 요인 문구와 작용의 경제적 방향이 반대였던 행이다. 주로 다음 유형이다.
  - "수출 호조"→하락(37행)
  - "농가 판매"→상승(19)
  - "파종 진전"→상승(11)
  - "기말재고 과다"→상승(10)
  - "브라질 생산 증가"→상승(8)
- **고치지 않은 것**: data_check mismatch이면서 col을 유지한 1,316행이다. 대부분 시점 차이다.
  - 달러지수 210행: 장중 움직임과 주간 변화가 다르다.
  - WASDE 계열: 발표값이 그 주 parquet에 없다(2절).
  - 주간 계열: 기사 수치가 직전 관측값이다(2절).
- **노트북**: `corn.ipynb`를 다시 실행했다(외생변수 37개). 오류는 0이다. 간선은 1,235쌍, scatter 점은 1,228개, x/y 계산 불가는 7개다.
- 판정표는 scratchpad `corn2/verdict_all.csv`(전 행)와 `corn2/final_옥수수.csv`(수정 행)에 있다.

### 2026-11-29 (3차): WASDE·Conab·주간 계열 발표 시점 수정
- **원인**: 시트가 아니라 parquet 쪽 문제였다. 기사 게재일은 모두 그 행의 주 안에 있다.
  - WASDE·Conab(M): DB `dt`가 실제 발표일인데 manifest `dt_basis`가 비어 있어, 값이 그 달 말로 밀려 3~4주 늦게 들어갔다.
  - 주간(W): DB `dt`가 집계 기준 주의 끝인데 그 주에 배치돼, 발표 전에 1주 먼저 들어갔다. 미래 정보가 섞인 셈이다.
- **db**: `value_manifest`의 WASDE 옥수수 7개와 `Com_Conab_Brazil_Corn_Production_Estimate_Million_Tonnes`에 `frequency_detail.dt_basis='publication'`을 넣었다. 다른 월간 변수(세계은행 CMO, MDIC, NASS)는 `dt`가 기준월 1일이라 넣지 않았다.
- **빌더**: `db/build_copper_parquet.py`가 `dt_basis`가 publication이 아닌 W 변수를 `weekly_lag_nominal` 주만큼 뒤로 민다. 구리 W 변수(CFTC, SHFE, SMM)는 모두 0이라 copper.parquet은 수정 전과 같다. 금은 WGC ETF 2개와 신규 실업수당 청구가 1주 밀린다.
- **확인**:
  - 11월 WASDE(2023-11-09 발표)는 2023-12-03 주가 아니라 2023-11-12 주에 들어간다.
  - FAS 수출 판매의 3-13 기준값은 2025-03-23 주에 들어가, 그 주 기사 수치와 맞는다.
  - WASDE·Conab 간선 813행 가운데 그 주에 새 값이 들어온 행이 21행(3%)에서 559행(69%)으로 늘었다. 나머지는 지난 발표를 인용한 행이다.
- **노트북**: `corn.ipynb`, `gold.ipynb`를 다시 실행했다. 오류 0이다. 간선 쌍(1,235 / 1,637)은 그대로다.
- **남은 점**: Conab 2023-01~10 `dt`가 매달 10일(9월은 1일)로 들어가 있어 실제 발표일이 아닐 수 있다. 실제 발표가 그보다 늦은 달(예: 6월)은 1주 먼저 들어갈 수 있다.

### 2026-11-29 (4차): 3차 반영 후 노트북 결과 검토 (codex 행별 판정, 시트 수정 없음)
- **방식**: 간선 3,427행 가운데 본문 300자 초과 3,330행을 codex가 30행씩 129배치로 판정했다. 기사 본문, DB 원계열, 노트북이 그 주에 쓰는 값(`value_t`, `x`, `released_this_week`)을 함께 넣었다. 판정표는 `docs/issue_corn_round4_verdict.csv`, 스크립트는 `docs/is_feature_causal/corn_codex/`에 있다.
- **전체**: OK 1,462, 시점불일치 967, 데이터불일치 432, 판단불가 220(본문 부족 97 포함), 오매핑 177, 요인문구오류 169. 방향을 판정할 수 있는 2,241행 가운데 77%에서 노트북 데이터 방향이 기사와 맞았다.

| 변수 묶음 | 행 | OK | 시점불일치 | 데이터불일치 | 데이터 방향 일치 | 주된 원인 |
|---|---|---|---|---|---|---|
| WASDE·Conab | 813 | 444 | 280 | 13 | 96% | 발표 주 행 542개 중 441개가 OK다. 시점불일치 228개는 발표 주가 아닌 행(지난 발표 인용, 발표 전 기대)이다 |
| 주간(FAS·AMS·EIA·NASS 작황) | 899 | 373 | 264 | 50 | 90% | FAS 시점불일치 208개 중 103개는 일일 판매 속보를 주간 순판매에 붙인 경우다. 34개는 2025-10~2026-01 셧다운으로 보고서 공개가 몇 주씩 밀린 기간이다 |
| 일간(달러·WTI·GPR·2년물) | 1,161 | 590 | 105 | 351 | 64% | 기사는 장중·당일 움직임을 말하는데, 노트북은 주 마지막 값으로 본다(달러 201, GPR 99) |
| 세계은행 월간 가격 | 368 | 2 | 223 | 6 | 35% | 일간 CBOT 가격 뉴스가 월평균 가격에 붙어 있다(1절) |
| 기타 월·분기·연 | 186 | 53 | 95 | 12 | 87% | NASS 분기재고, 에탄올용 사용량, 파종의향, MDIC는 발표일 계열이 없다 |

- **3차 효과**: WASDE·Conab의 발표 주 행은 방향이 96% 맞는다. 2차에서 WASDE mismatch의 99%가 `released_this_week=False`였던 문제는 해소됐다. 주간 계열에서 "x 1주 어긋남"은 FAS 18행뿐이고, 대부분 기사가 전주 발표를 재인용한 경우다.
- **새로 나온 것**:
  - FAS 일일 판매 속보(flash sale)를 담을 col이 없다. 지금은 주간 순판매에 붙어 있다.
  - 2025-10~2026-01에는 FAS 주간 보고서가 셧다운 뒤 몰아서 공개돼, 고정 1주 지연이 맞지 않는다. 실제 공개일 계열(`__release_actual`)이 필요하다.
  - 8~9월 판매연도 전환기에는 기사가 신곡 판매를 말하는데 col은 구곡 순판매다.
  - 작용과 경제 논리가 반대인 행이 126개다(`act_logic=no`).

## 우선순위 (남은 작업)
1. **답지**: CBOT 일간 가격 col과 중복 col을 정리한다.
2. **db**: WASDE·NASS·Conab 발표일 계열, 연간 PSD의 발표 차수별 값, 컨센서스를 추가한다.
3. **노트북**: `corn.ipynb`의 수익률을 `corn_front_pct`로 바꾼다. 현재 `pct_change`라서 620주 중 11주는 부호가 반대이고 44주는 0.5%p 넘게 차이 난다. 시트 등락률은 `corn_front_pct`와 311주 모두 같다. 발표일 기준 scatter도 구리처럼 고친다.
