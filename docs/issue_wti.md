# WTI: 답지·db 수정 필요 사항

`docs/issue_copper.md`에서 나온 구리 이슈가 WTI 탭에도 있는지 확인했다(2026-11-28).
- **대상**: 구글 시트 [`commodity_weekly_drivers` › `WTI`](https://docs.google.com/spreadsheets/d/1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc/edit?gid=2114409170#gid=2114409170)
- **범위**: 28,664행(2020-01-05~2026-11-22), 매핑 13,232행. 구리 8차와 마찬가지로 2020~2022 행이 붙어 있다.

상태 표시는 다음과 같다.
- ✔ 반영됨
- ◐ 일부 반영됨
- ☐ 남음
- – 해당 없음

## 구리 이슈 대조

| 구리 이슈 | WTI | 내용 |
|---|---|---|
| 비슷한 다른 지표에 붙은 오매핑 | ✔ 있었음, 고침 | NFP ← 실업수당·ADP·JOLTS 81행, 중국 GDP ← 일반 경기 서술 62행, ISM ← 지역 연은·S&P PMI 7행, CPI ← PCE 8행, 차이신 5행 |
| 금리 기대 뉴스가 기준금리에 붙음 | ✔ 있었음, 고침 | 11행 → 2년물. 실제 인상·인하 보도 26행은 유지 |
| 출처를 명시하지 않은 서술이 출처 특정 변수에 붙음 | ✔ 있었음, 고침 | EIA ↔ API 재고 26행, OPEC 2차 출처 ↔ DoC 39행, EIA 주간 ↔ 월간 생산 36행, EIA OPEC 여유능력 9행 |
| 주 키 | – | 모두 주 안 |
| 발표 주가 아닌 주에 붙은 행 | ✔ 확인함 | 200행 본문 대조: 유지 80, 이동 13, 비움 107 |
| 답지 변수가 db에 없음 | – | 없음 |
| 발표 시점 | ☐ | 월·분기 변수 83개 중 76개(1,704행)에 발표일 기준 계열이 없음 |
| 컨센서스 없음 | – | "예상 상회/하회" 요인은 모두 컨센서스가 있는 변수에 붙어 있음 |
| 단위(yoy)·값 유형 | ☐ | 2절 |
| 노트북 수익률 | – | WTI 노트북 없음. 시트 등락률은 `raw.futures_front_weekly`(oil)의 pct와 357주 모두 같음 |

## 1. 답지(구글 시트 `WTI`)에서 고칠 부분

| 상태 | 항목 | 문제 | 수정 방향 |
|---|---|---|---|
| ☐ | OPEC+ 정책 결정이 생산량 실적에 붙음 | DoC "감산" 287행, "증산 계획" 282행, 사우디 "감산 연장"이 JODI 62행·OPEC 2차 출처 15행에 붙어 있다. 대상(산유량)은 같아 유지했지만, 결정 뉴스이지 실적 발표가 아니다 | OPEC+ 쿼터·목표 생산량 계열이 db에 생기면 옮김 |
| ☐ | GPR 쏠림 | GPR이 8,482행으로 매핑의 64%다. 2026년 전쟁의 공급 결과(호르무즈 통과량, 걸프 수출)를 GPR에 남겨서다. 비지정학 요인 8행만 비웠다 | 공급 결과를 공급 변수로 옮길지 기준을 정함 |
| ☐ | API·EIA 같은 주 | 같은 주에 API와 EIA가 반대 방향이면 답지는 요인의 방향으로 출처를 고른 것으로 보인다 | 노트북 해석 시 주의 |

## 2. db에서 고칠 부분 (WTI parquet는 아직 없음)

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 |
|---|---|---|---|---|
| ☐ | 발표 시점 | 월·분기 변수 76개(1,704행)에 발표일 계열이 없음 | OPEC 2차 출처(DoC 569행, 합계 167, 러시아 125, 사우디 55), 해관 원유 수입(143), IEA OMR 수요 전망(132), JODI 사우디(62) | `__release_actual`·`__is_release` 추가 |
| ☐ | 빠진 변수 | 대상 변수가 없어 비운 행: 실업수당·ADP·JOLTS·미시간대 89행, EIA STEO 생산 전망 13행 | | 필요하면 추가 후 다시 이동 |
| ☐ | 단위 | 월간 산유량이 수준값 | OPEC·JODI 생산 25개(1,082행) | 전월·전년 대비 계열 |
| ☐ | YTD | 누적값 | NBS 공업이익 YTD(1행), 원탄 생산 YTD(1행) | 월별 값 따로 저장 |
| ☐ | 값 유형 | 주간 재고 "변화" 계열과 수준 계열이 섞여 있음 | EIA WPSR·API·Cushing weekly change | 수준 / 변화 / 율 메타데이터 |

## 3. 처리 내역

### 2026-11-28 (1차): 구리 기준 감사, 시트 362행 수정
- **자동 점검**: A4 0행, A5 200행, A6 0행.
- **판정**: 쌍 809개 중 705개는 요인 문구로 유지했다. 행별 판정 80쌍과 A5 행 등 737행은 본문으로 판정했다. 본문 부족은 0행이다.
  - 검수에서 GPR → JODI 사우디 수출 이동 20행 가운데 본문이 JODI를 인용하지 않은 18행을 비움으로 바꿨다.
  - GPR → 리비아 생산 23행은 생산 중단·재개 보도라 이동을 유지했다(구리 7차의 "광산 운영 이벤트"와 같은 기준).
- **시트 수정**: 금과 같은 방식이다. 수정 전후 비교에서 바뀐 셀은 362개였고, 모두 D열이었으며 계획과 정확히 일치했다.

| col_name | 처리 | 예시 `요인` | 행 |
|---|---|---|---|
| `Com_Econ_US_nonfarm_payrolls__release_actual` | 비움 (탭에 실업수당·ADP·JOLTS 없음) | 신규 실업수당 청구 증가·감소, ADP, JOLTS | 81 |
| `Com_Econ_CN_gdp_yoy` | 비움. GDP 발표를 인용한 14행만 유지 | 중국 경기 둔화 우려 | 62 |
| `Com_OPEC_Total_Crude_Production_Secondary_Sources_Mbd` | → `Com_OPEC_Total_DoC_Crude_Production_Secondary_Sources_Mbd` | OPEC+ 원유 감산, 생산 목표 유지 | 39 |
| `Com_EIA_WPSR_Commercial_Crude_Oil_Stocks_Excluding_SPR_Weekly_Change_MMbbl` | → `Com_API_WSB_US_Crude_Oil_Stocks_Weekly_Change_MMbbl` | 원유 재고 증가·감소 (화요일 API만 보도) | 26 |
| `Com_EPU_Gpr_Daily_Gprd` | 비움 | 전쟁 맥락 없는 사우디 수출 물량 18, 중간선거·일반 수급 8 | 26 |
| `Com_EPU_Gpr_Daily_Gprd` | → `Com_OPEC_Libya_Crude_Production_Secondary_Sources_Mbd` | 리비아 생산 중단·재개 | 23 |
| `Com_EIA_Oil_Weekly_U_S_Field_Production_Of_Crude_Oil_Thousand_Barrels_Per_Day` | 비움 23 / → `Oil_EIA_Monthly_US_Crude_Oil_Field_Production_Thousand_Barrels_Per_Day` 13 | STEO 전망·타국 생산은 비움, EIA 월간 실적 인용은 이동 | 36 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | → 2년물 | 인상 우려, 인하 기대 | 11 |
| `eia_monthly_opec_surplus_crude_oil_production_capacity_mbd` | 비움 | EIA를 인용하지 않은 여유능력 서술 | 9 |
| `Com_Econ_US_cb_consumer` | 비움 (실제는 미시간대, 탭에 없음) | 소비자신뢰지수 하락·상승 | 8 |
| `Com_Econ_US_ism_pmi` | 비움 | 제조업 활동 위축 (지역 연은·S&P PMI) | 7 |
| CPI 계열 | → `Macro_BEA_PCE_Price_Index_MoM_Pct` | PCE 물가 | 8 |
| `Com_Econ_CN_pmi_mfg`, `__release_actual` | → `Com_PMI_Manufacturing_HSBC_China` | 차이신 제조업 PMI | 5 |
| 기타 | JODI 미국 수요 ↔ EIA 제품 공급량 등 | | 21 |
| **합계** | 이동 134, 비움 228 | | **362** |

- 판정표는 scratchpad `audit/final_WTI.csv`에 있다.

## 우선순위 (남은 작업)
1. **답지**: OPEC+ 정책 결정 행과 GPR 공급 결과 행의 기준을 정한다.
2. **db**: OPEC·해관·IEA 발표일 계열과 WTI parquet를 만든다. 실업수당·ADP·JOLTS를 쓸지 정한다.
3. **노트북**: WTI용 `is_feature_causal` 노트북이 없다.


## 최종 검토 (2026-11-30): 답지 ↔ DB 100% 대조
기준은 Postgres `value`·`value_manifest`다(parquet는 기준이 아니다). 합격 기준은 `docs/is_feature_causal/final_audit/audit.py`이고, 6탭 모두 위반 0으로 exit 0이다.
- 검사: F1 manifest 없음, F2 값 없음, F3 계열 시작 전, F4 빈도 창보다 오래된 값, F5 발표일 계열인데 그 주 발표 없음, F6 등락률 ≠ `raw.futures_front_weekly`, F7 중복·작용 값, F8/F9 월·분기·연 원 계열(발표일 쌍둥이로 바꿔야 함).
- WTI 탭: 28,664행 → **27,719행**. 쌍둥이·동일 계열 전환 2,460행, 행 삭제 945행(발표 주 아님·중복), D열 비움 298행(그 주 DB 값·발표일 공식 출처 없음), 더 맞는 변수로 이동 119행, 예외 유지 7행(`final_audit/accepted.csv`).
- DB(6탭 공통): codex 백필 493값·42열(`docs/backfill_values.csv`, 열마다 DB와 겹치는 값 2개 이상 일치할 때만 넣음), 새 발표일 쌍둥이 `__release_actual` 153열 2,948행(근거 `docs/release_dates_monthly.csv`), riotinto handler 백필(petronet·worldbank·api·esmis·comtrade·ECB), 발표일 계열 20열에 `dt_basis='publication'` 표시.
- 행별 판정: codex 3차례(3,464·503·48행). 기록은 `docs/issue_final_review.csv`(round = judge_r2~r4). 규칙은 18차와 같다(시점불일치 → 삭제, 오매핑 → 이동 또는 비움, 발표일을 공식 출처로 확인하지 못한 기준기간에 걸린 행은 삭제하지 않고 D열만 비움).
- 남은 사항: OPEC 러시아·DoC 2차 출처 표는 2024-02부터만 있어 그 이전 행은 D열을 비웠다. CME 미결제약정 과거치는 무료 출처가 거의 없다(200일 중 8일).
- 답지 `db/answer.xlsx`를 시트에서 다시 내려받았다(감사 스냅샷과 col_name·grain_id 일치 확인).
