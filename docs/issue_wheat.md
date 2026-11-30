# 밀: 답지·db 수정 필요 사항

`docs/issue_copper.md`에서 나온 구리 이슈가 밀 탭에도 있는지 확인했다(2026-11-28).
- **대상**: 구글 시트 [`commodity_weekly_drivers` › `밀`](https://docs.google.com/spreadsheets/d/1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc/edit?gid=391199576#gid=391199576)
- **범위**: 9,485행(2020-01-12~2026-11-22), 매핑 4,575행.

상태 표시는 다음과 같다.
- ✔ 반영됨
- ◐ 일부 반영됨
- ☐ 남음
- – 해당 없음

## 구리 이슈 대조

| 구리 이슈 | 밀 | 내용 |
|---|---|---|
| 비슷한 다른 지표에 붙은 오매핑 | ✔ 있었음, 고침 | USDM 일반 가뭄 → 겨울밀 가뭄 49행, 중국 GDP ← 경기 서술 3행, GPR ← 비지정학 요인 16행 |
| 금리 기대 뉴스가 기준금리에 붙음 | ✔ 있었음, 고침 | 2행(이동 1, 비움 1) |
| 출처를 명시하지 않은 서술이 출처 특정 변수에 붙음 | ✔ 있었음, 고침 | IGC 생산 ← USDA 인용 기사 73행, FAO FBS 연간 ← "세계 밀 공급 풍부" 77행, NASS 분기재고 ← WASDE 기사 15행 |
| 주 키 | – | 모두 주 안 |
| 발표 주가 아닌 주에 붙은 행 | ✔ 확인함 | 5행: 비움 4, 이동 1 |
| 답지 변수가 db에 없음 | ✔ 있었음, 고침 | `Com_BLS_CPI_All_Items_US_NSA_YoY_Pct` 1행 비움 |
| 발표 시점 | ☐ | 월·분기·연 변수 62개 중 61개(1,599행)에 발표일 계열 없음 |
| 컨센서스 없음 | ◐ | "예상 상회/하회" 요인 2행뿐 |
| 단위·값 유형 | ☐ | 2절 |
| 노트북 수익률 | – | 밀 노트북 없음. 시트 등락률은 front pct와 288주 모두 같음 |

## 1. 답지(구글 시트 `밀`)에서 고칠 부분

| 상태 | 항목 | 문제 | 수정 방향 |
|---|---|---|---|
| ☐ | 연간 PSD가 월간 WASDE 수정에 쓰임 | 미국 밀 생산(191행), 미국 기말재고(121), 러시아 수출·생산(약 290)에 매월 WASDE 수정 뉴스가 연간(A) PSD 계열로 붙어 있음. 탭에 WASDE 미국 밀 기말재고·러시아 월간 계열이 없어 유지함 | db에 계열이 생기면 옮김 |
| ☐ | 세계은행 월간 가격 | 일간 가격 뉴스가 세계은행 CMO 대두 월간 가격(121행)에 붙어 있음 | 일간 선물 계열이 생기면 옮김 |
| ☐ | 본문 부족 6행 | 유지함 | |

## 2. db에서 고칠 부분 (밀 parquet는 아직 없음)

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|---|
| ☐ | 발표 시점 | 월·분기·연 변수 61개(1,599행)에 발표일 계열 없음 | PSD 미국·러시아, WASDE, IGC(109행), Conab | `__release_actual`·`__is_release` 추가 |
| ☐ | 연간 계열 | 연간(A) 변수 26개(1,024행). 월간 수정이 연간 값 하나로 저장됨 | PSD 미국 밀 생산·기말재고, 러시아 수출·생산, FAO FBS | 발표 차수(vintage)별 값 저장 |
| ☐ | 빠진 변수 | WASDE 미국 밀 기말재고, 러시아 월간 계열, 미국 CPI | | 추가 |
| ☐ | 단위 | 수준값 생산·수출 12개(170행) | IGC 생산, 우크라이나 수출(Comtrade), Conab | 전월 대비 수정폭 계열 |

## 3. 처리 내역

### 2026-11-28 (1차): 구리 기준 감사, 시트 244행 수정
- **자동 점검**: A4 0행, A5 5행, A6 1행.
- **판정**: 쌍 300개를 요인 문구로 분류하고, 애매한 쌍은 본문으로 판정했다(본문 판정 후 유지 17행, 본문 부족 6행). 큰 쌍 일부(IGC 생산 등)는 본문 키워드로 걸러낸 행만 읽었다.
- **검수**: IGC → WASDE 세계 생산 이동 73행은 모두 본문이 USDA나 WASDE를 인용함을 확인했다.
- **시트 수정**: 수정 전후 비교에서 바뀐 셀은 244개였고, 모두 D열이었으며 계획과 정확히 일치했다.

| col_name | 처리 | 예시 `요인` | 행 |
|---|---|---|---|
| `Com_FAO_FBS_World_WheatProducts_DomesticSupplyQuantity_Annual_1000_T` | 비움 (연간·후행 통계) | 세계 밀 공급 풍부 | 77 |
| `Food_IGC_GMR_World_Wheat_Production_Current_Forecast_MMT` | → `Com_USDA_WASDE_World_Wheat_Production_Latest_Projected_Level` | 세계 밀 생산 증가·감소 (본문은 USDA 인용) | 73 |
| `Climate_USDM_CONUS_D1_D4_Area_Percent` | → `Com_USDM_AgInDrought_Winter_Wheat_Production_D1_D4_Pct` | 미국 겨울밀 재배지 가뭄 | 49 |
| `Com_EPU_Gpr_Daily_Gprd` | 비움 16 / 비료가격·WTI로 이동 2 | 비료 공급, 운임, 수입 수요, 구매자 관망 | 18 |
| `Com_USDA_NASS_Quickstats_WHEAT_STOCKS_Measured_IN_BU` | → `Com_USDA_FAS_Production_Supply_And_Distribution_PSD_Online_United_States_Wheat_Ending_Stocks` 14 / WASDE 세계 기말재고 1 | 밀 기말재고 증가·감소 | 15 |
| `Com_Econ_CN_gdp_yoy` | 비움 (발표 주 아님, GDP 인용 없음) | 중국 경기 둔화 | 3 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | → 2년물 1 / 비움 1(신용등급 강등 기사) | 인상 전망, 인하 기대 | 2 |
| 기타 | FAO QCL 옥수수 2, SovEcon 1, 캔자스 밀 투어 2, CPI(manifest 없음) 1 등 | | 7 |
| **합계** | 이동 141, 비움 103 | | **244** |

- 판정표는 scratchpad `audit/final_밀.csv`에 있다.

## 우선순위 (남은 작업)
1. **db**: WASDE 미국 밀 기말재고와 러시아 월간 계열을 추가하고, 연간 PSD를 발표 차수별로 저장한다. 그다음 답지의 연간 PSD 행을 옮긴다.
2. **db**: 발표일 계열과 밀 parquet를 만든다.
3. **노트북**: 밀 노트북이 없다.


## 최종 검토 (2026-11-30): 답지 ↔ DB 100% 대조
기준은 Postgres `value`·`value_manifest`다(parquet는 기준이 아니다). 합격 기준은 `docs/is_feature_causal/final_audit/audit.py`이고, 6탭 모두 위반 0으로 exit 0이다.
- 검사: F1 manifest 없음, F2 값 없음, F3 계열 시작 전, F4 빈도 창보다 오래된 값, F5 발표일 계열인데 그 주 발표 없음, F6 등락률 ≠ `raw.futures_front_weekly`, F7 중복·작용 값, F8/F9 월·분기·연 원 계열(발표일 쌍둥이로 바꿔야 함).
- 밀 탭: 9,485행 → **8,601행**. 쌍둥이·동일 계열 전환 1,323행, 행 삭제 884행(발표 주 아님·중복), D열 비움 92행(그 주 DB 값·발표일 공식 출처 없음), 더 맞는 변수로 이동 57행, 예외 유지 5행(`final_audit/accepted.csv`).
- DB(6탭 공통): codex 백필 493값·42열(`docs/backfill_values.csv`, 열마다 DB와 겹치는 값 2개 이상 일치할 때만 넣음), 새 발표일 쌍둥이 `__release_actual` 153열 2,948행(근거 `docs/release_dates_monthly.csv`), riotinto handler 백필(petronet·worldbank·api·esmis·comtrade·ECB), 발표일 계열 20열에 `dt_basis='publication'` 표시.
- 행별 판정: codex 3차례(3,464·503·48행). 기록은 `docs/issue_final_review.csv`(round = judge_r2~r4). 규칙은 18차와 같다(시점불일치 → 삭제, 오매핑 → 이동 또는 비움, 발표일을 공식 출처로 확인하지 못한 기준기간에 걸린 행은 삭제하지 않고 D열만 비움).
- WASDE 국가별 계열 16개(1,484행)를 riotinto `usda_gov__wasde`로 새로 넣고, FAS PSD 행 899개를 발표일 기준 WASDE 열로 옮겼다.
- 남은 사항: Comtrade 우크라이나는 2025-09 이후 보고가 없다. 겨울밀 작황(12~3월)은 USDA 주간 전국치가 없다.
- 답지 `db/answer.xlsx`를 시트에서 다시 내려받았다(감사 스냅샷과 col_name·grain_id 일치 확인).
