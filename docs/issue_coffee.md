# 커피: 답지·db 수정 필요 사항

`docs/issue_copper.md`에서 나온 구리 이슈가 커피 탭에도 있는지 확인했다(2026-11-28).
- **대상**: 구글 시트 [`commodity_weekly_drivers` › `커피`](https://docs.google.com/spreadsheets/d/1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc/edit?gid=16456143#gid=16456143)
- **범위**: 9,938행(2020-01-05~2026-11-22), 매핑 3,223행.

상태 표시는 다음과 같다.
- ✔ 반영됨
- ◐ 일부 반영됨
- ☐ 남음
- – 해당 없음

## 구리 이슈 대조

| 구리 이슈 | 커피 | 내용 |
|---|---|---|
| 비슷한 다른 지표에 붙은 오매핑 | ✔ 있었음, 고침 | 달러지수 ← 헤알화 10행, 실업률 ← 실업수당·NFP 5행, 미시간대 ← 컨퍼런스보드 2행 |
| 금리 기대 뉴스가 기준금리에 붙음 | ✔ 있었음, 고침 | "고금리 기조 유지" 4행 → 2년물 |
| 출처를 명시하지 않은 서술이 출처 특정 변수에 붙음 | ✔ 있었음, 고침 | IBGE 연간 실적 ← "브라질 커피 생산 증가 전망" 42행, FAO FBS 연간 ← "공급 과잉 전망" 9행 |
| 주 키 | – | 모두 주 안 |
| 발표 주가 아닌 주에 붙은 행 | – | 발표일 계열이 있는 변수의 행이 모두 발표 주에 있음 |
| 답지 변수가 db에 없음 | – | 없음 |
| 발표 시점 | ◐ | Conab 2개(642행)는 이미 발표일 기준(`dt_basis=publication`). 나머지 월·분기·연 변수 23개(690행)는 발표일 계열 없음 |
| 컨센서스 없음 | – | "예상 상회/하회" 요인 2행뿐 |
| 단위·값 유형 | ☐ | 2절 |
| 노트북 수익률 | – | 커피 노트북 없음. 시트 등락률은 front pct와 345주 모두 같음 |

## 1. 답지(구글 시트 `커피`)에서 고칠 부분

| 상태 | 항목 | 문제 | 수정 방향 |
|---|---|---|---|
| ◐ | Conab 총생산의 발표 주가 아닌 행 | Conab을 인용한 419행 가운데 364행이 발표 주가 아니다. 직전 발표 후 경과일 중간값은 40일이고, 21일 안은 100행뿐이다. 구리 7차 기준("지난 발표 인용"은 유지)에 따라 남겼다. 간선 주가 실제 발표 주보다 많아진다 | 필요하면 발표 후 3주 안의 행만 남김(264행 추가로 비움) |

ICE 인증재고와 ECF 유럽 항만재고는 섞인 곳이 없었다.

## 2. db에서 고칠 부분 (커피 parquet는 아직 없음)

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|---|
| ☐ | 발표 시점 | 월·분기 변수 23개(690행)에 발표일 계열 없음 | ICO 수출(273행), Cecafe 수출(238), 베트남 수출(47) | `__release_actual`·`__is_release` 추가 |
| ☐ | 연간 계열 | 연간(A) 3개(63행) | IBGE PAM, FAS PSD 세계 생산, FAO FBS | 발표 차수별 값 |
| ☐ | 발표 차수 없음 | USDA 브라질 커피 생산이 연간 값 하나로만 있음(최신 2025) | `Com_USDA_FAS_Production_Supply_And_Distribution_PSD_Online_Brazil_Coffee_Green_Production` | 발표 차수별 값 저장 |
| ☐ | 단위 | 수준값 수출 6개(563행). 브라질·베트남 수출은 계절성이 큼 | ICO, Cecafe, 베트남 NSO | 전년 대비 계열 |

## 3. 처리 내역

### 2026-11-28 (1차): 구리 기준 감사, 시트 81행 수정
- **자동 점검**: A4 0행, A5 0행, A6 0행.
- **판정**: 쌍 81개를 요인 문구로 분류하고, 애매한 쌍은 본문으로 판정했다(본문 판정 후 유지 13행, 본문 부족 0행).
- **검수**: IBGE → Conab 이동 42행 가운데 본문이 Conab을 인용하지 않은 27행을 비움으로 바꿨다. 30행이 USDA를 인용했다.
- **시트 수정**: 수정 전후 비교에서 바뀐 셀은 81개였고, 모두 D열이었으며 계획과 정확히 일치했다.

| col_name | 처리 | 예시 `요인` | 행 |
|---|---|---|---|
| `Com_IBGE_PAM_Brazil_Total_Coffee_Beans_Production_Annual_Tonnes` | 비움 27 / → `Com_Conab_Brazil_Coffee_Total_Production_Estimate_Million_60kg_Bags` 15 | 브라질 커피 생산 증가 전망 (본문에 IBGE 언급 0건) | 42 |
| `fed_h10_nominal_broad_dollar_index_daily` | → `Com_Fed_H10_EX_BRL_USD` | 브라질 헤알화 강세·약세 | 10 |
| `Com_FAO_FBS_World_Coffee_Products_Domestic_Supply_Quantity_Annual_1000_T` | 비움 | 세계 커피 공급 과잉 전망 | 9 |
| `Com_EPU_Gpr_Daily_Gprd` | 비움 | 컨테이너 운임, 선적 지연, 중동 수요 둔화 | 7 |
| `Com_BLS_CPS_Unemployment_Rate_Pct` | 비움 | 실업수당 청구, NFP | 5 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | → 2년물 | 미 연준 고금리 기조 유지 | 4 |
| `Com_Econ_US_michigan_sentiment` | → `Com_Econ_US_cb_consumer` 2 / 비움 1 | 소비자신뢰지수 하락 / 커피 수요 증가 | 3 |
| `Com_Fed_H10_EX_BRL_USD` | 비움 | 브라질 커피 농가 판매 보류 | 1 |
| **합계** | 이동 31, 비움 50 | | **81** |

- 판정표는 scratchpad `audit/final_커피.csv`에 있다.

### 2026-11-28 (2차): Conab 총생산 214행 비움
- **문제**: `Com_Conab_Brazil_Coffee_Total_Production_Estimate_Million_60kg_Bags` 639행 중 상당수가 Conab이 아니라 USDA나 민간 추정을 인용했다. 요인이 "코나브 브라질 커피 생산 전망 하향"인데 본문은 USDA를 인용한 행도 있었다.
- **판정**: 기사 제목·본문에서 인용 출처를 찾았다. 구리 2차(ICSG·Escondida)와 같은 기준으로, Conab을 인용한 행만 남겼다.

| 본문 인용 출처 | 발표 주 | 발표 주 아님 | 합계 | 처리 |
|---|---|---|---|---|
| Conab | 55 | 364 | 419 | 유지 |
| USDA | 2 | 107 | 109 | 비움 |
| 민간 (StoneX, Rabobank, Cooxupé 등) | 0 | 34 | 34 | 비움 |
| 출처 없음 | 3 | 74 | 77 | 비움 71, 본문 300자 미만 6행은 본문 부족으로 유지 |

- **USDA로 옮기지 않은 이유**: db의 `Com_USDA_FAS_Production_Supply_And_Distribution_PSD_Online_Brazil_Coffee_Green_Production`은 연간(A) 계열이다. 판매연도마다 값이 하나뿐이고 최신값이 2025년이다. 여기로 옮기면 1차에서 고친 IBGE 연간 계열 문제가 다시 생긴다.
- **시트 수정**: 1차와 같은 방식으로 했다. 쓰기 직전 라이브 시트를 다시 받아 대조했다(scratchpad `audit2/`). 수정 전후 비교에서 바뀐 셀은 214개였고, 모두 D열이었으며 계획과 정확히 일치했다. 그다음 `db/answer.xlsx`를 다시 받았다.
- **결과**: Conab 총생산 425행(Conab 인용 419 + 본문 부족 6)이 남았다.

## 우선순위 (남은 작업)
1. **db**: USDA 브라질 커피 생산을 발표 차수별(6·12월 PSD, 5·11월 attaché)로 저장한다. 그러면 2차에서 비운 USDA 109행을 그쪽으로 옮길 수 있다.
2. **db**: ICO·Cecafe 발표일 계열, 수출 yoy, 커피 parquet를 만든다.
3. **노트북**: 커피 노트북이 없다.


## 최종 검토 (2026-11-30): 답지 ↔ DB 100% 대조
기준은 Postgres `value`·`value_manifest`다(parquet는 기준이 아니다). 합격 기준은 `docs/is_feature_causal/final_audit/audit.py`이고, 6탭 모두 위반 0으로 exit 0이다.
- 검사: F1 manifest 없음, F2 값 없음, F3 계열 시작 전, F4 빈도 창보다 오래된 값, F5 발표일 계열인데 그 주 발표 없음, F6 등락률 ≠ `raw.futures_front_weekly`, F7 중복·작용 값, F8/F9 월·분기·연 원 계열(발표일 쌍둥이로 바꿔야 함).
- 커피 탭: 9,938행 → **9,152행**. 쌍둥이·동일 계열 전환 623행, 행 삭제 786행(발표 주 아님·중복), D열 비움 23행(그 주 DB 값·발표일 공식 출처 없음), 더 맞는 변수로 이동 41행, 예외 유지 2행(`final_audit/accepted.csv`).
- DB(6탭 공통): codex 백필 493값·42열(`docs/backfill_values.csv`, 열마다 DB와 겹치는 값 2개 이상 일치할 때만 넣음), 새 발표일 쌍둥이 `__release_actual` 153열 2,948행(근거 `docs/release_dates_monthly.csv`), riotinto handler 백필(petronet·worldbank·api·esmis·comtrade·ECB), 발표일 계열 20열에 `dt_basis='publication'` 표시.
- 행별 판정: codex 3차례(3,464·503·48행). 기록은 `docs/issue_final_review.csv`(round = judge_r2~r4). 규칙은 18차와 같다(시점불일치 → 삭제, 오매핑 → 이동 또는 비움, 발표일을 공식 출처로 확인하지 못한 기준기간에 걸린 행은 삭제하지 않고 D열만 비움).
- Conab 생산 전망 행(7차에 '지난 발표 인용'으로 남겨 둔 369행)을 18차 기준으로 다시 판정했고, 발표 주가 아닌 행은 지웠다.
- 답지 `db/answer.xlsx`를 시트에서 다시 내려받았다(감사 스냅샷과 col_name·grain_id 일치 확인).
