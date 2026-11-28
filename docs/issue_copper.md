# 구리: 답지·db 수정 필요 사항

`docs/is_feature_causal/copper.ipynb`의 간선 주 scatter에서 외생변수 변화와 구리 수익률의 상관이 이상하게 나오는 변수가 있다. 원인을 답지의 `요인` 문구와 대조해 확인했다.

- **답지**: 뉴스 요인을 엉뚱한 변수에 붙인 매핑 문제가 있다.
- **db**: 뉴스가 말하는 양(기대치, 서프라이즈, 전년 대비)이 데이터에 없거나, 발표 시점·단위가 맞지 않는다.

괄호 안 숫자는 그 요인 문구가 나온 주 수다. 상태 표시는 다음과 같다.
- ✔ 반영됨
- ◐ 일부 반영됨
- ☐ 남음

## 1. 답지(구글 시트 `commodity_weekly_drivers` › `구리`)에서 고칠 부분

남은 항목 없음. 처리한 항목은 3절 "완료 항목"에 있다.

## 2. db(`db/copper.parquet`)에서 고칠 부분

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 | 처리 |
|---|---|---|---|---|---|
| ☐ | 단위 불일치 | 생산량이 수준값이라 전월 대비 변화가 계절성 때문에 부호가 뒤집힘. 뉴스는 보통 전년 대비 증감을 말함 | 페루, INE 칠레, Escondida, El Teniente, Kamoa-Kakula | 전년 대비(yoy) 또는 계절조정 계열 추가 | |
| ☐ | 누적값 | 연초부터의 누적치(YTD)라 분기마다 리셋됨. E01은 코드에서 분기값으로 변환하고 있음 | Codelco YTD | db에 분기값을 따로 저장 | |
| ☐ | 값 유형 메타데이터 | 변수 값이 수준인지, 이미 변화량인지, 증가율인지 표시가 없음. 그래서 분석 코드가 변화량을 한 번 더 차분할 수 있음 | NFP 변화, ICSG balance·stock change, CPI mom, yoy 계열 | 변수마다 수준 / 변화 / 율 메타데이터 추가 | |

## 3. 처리 내역

### 완료 항목
이 문서 1·2절에서 다 처리한 항목을 원래 문제 정의와 함께 옮겨 두었다. 처리 방법은 아래 차수별 내역에 있다.

**답지**

| 상태 | 변수 (`col_name`) | 문제 | 예시 `요인` | 수정 방향 | 처리 |
|---|---|---|---|---|---|
| ✔ | 중국 산업생산 yoy `Com_Econ_CN_industrial_prod_yoy` | 소비, 소매판매, 투자 뉴스가 섞여 있음 | 중국 소비지출 증가(3), 산업생산·소매판매·고정자산투자 묶음(7) | 산업생산 단독 뉴스만 남김 | 5차에서 처리. "중국 제조업 활동 위축" 1행은 기사가 1~2월 산업생산 발표라서 그대로 둠(PMI 아님). 묶음 뉴스는 산업생산을 인용한 것만 남김 |
| ✔ | 기준금리 상단 `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | 92주 중 대부분이 금리 기대나 연준 발언인데 실제 금리 수준 변수에 붙어 있음 | 인상 기대 강화(28), 인하 기대(27), 긴축 선호 발언(15), 결정 대기(13) | 실제 금리 결정 뉴스와 기대 뉴스를 구분하는 태그 추가. 기대 뉴스는 기대 변수로 옮김(2절 참고) | 5차에서 처리. 태그 열은 추가하지 않고, 기대 뉴스는 미국 2년물 `Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury`로 옮김. 실제 결정 뉴스 18행만 기준금리에 남김 |

**db**

| 상태 | 항목 | 문제 | 해당 변수 | 수정 방향 | 처리 |
|---|---|---|---|---|---|
| ✔ | 발표 시점 | 날짜가 실제 발표일이 아니라 파일 값이 바뀐 시점으로 잡혀 있음. 그래서 간선 주에 몇 주 전 발표값이 쓰임(기준금리 66%, 중국 산업생산 62%가 3주 넘게 지난 값) | 월별·분기별 변수 전부 | 실제 발표일(release calendar) 열 추가. 주 t에 실제로 발표가 있었는지 표시 | 3차: 월·분기 12개에 `<col>__release_actual` 추가. 6차: FOMC 발표일 계열 추가, parquet에 발표 주 표시 `__is_release` 추가, 노트북이 발표일 기준으로 계산. 간선 주에 3주 넘게 지난 값을 쓰는 비율이 기준금리 62%→0%, 중국 산업생산 29%→4%로 줄었다(5차 답지 기준). ☐ Cochilco 2개월(2024-06, 2026-04) 발표일은 여전히 미확인. 값은 1차 발표치가 아니라 현재 저장값 |
| ✔ | 컨센서스 없음 | 뉴스는 "예상 상회/하회"를 말하는데 실제 값만 있음 | NFP, CPI, ISM, 중국 PMI, 중국 산업생산 | 컨센서스 값을 추가하고 서프라이즈(실제 − 예상) 열 생성 | 3차: 기존 `__release_forecast` 5개를 parquet에 넣음. 서프라이즈 = `__release_actual − __release_forecast`. ☐ CPI 2025-11분(셧다운으로 전월비 없음)을 비워 둘지 결정 |
| ✔ | 기대를 나타내는 변수 없음 | 기준금리 뉴스 대부분이 기대인데 실제 금리 수준만 있음 | 기준금리 | 연준 금리 기대를 반영하는 변수 추가(FedWatch 확률, 금리 선물 내재금리, 미국 2년물 금리 등) | 3차: 연방기금 선물은 무료 과거 이력이 없어 HOLD. 미국 2년물을 parquet에 넣음 |
| ✔ | 빠진 변수 | 답지에 매핑했는데 `db/copper.parquet`에 열이 없음 | 차이신 PMI `Com_PMI_Manufacturing_HSBC_China`(commodity DB에는 2005-09부터 있음) | parquet를 만들 때 이 열을 포함 | 3차: 차이신 PMI와 LME live warrants(`lme_daily_copper_live_warrants_tonnes`) 열을 넣음 |
| ✔ | 구리 수익률 | 답지 등락률과 `copper_front` 수익률이 203주 중 2주는 부호가 다르고, 14주는 0.5%p 넘게 차이 남 | `copper_front` | 계약월, 거래소, 주간 집계 기준 확인 | db 문제 아님(2026-11-27 확인). 답지 등락률은 `copper_front_pct`(같은 계약의 전주 종가 대비)와 203주 모두 같다. 차이는 `copper.ipynb`가 `copper_front.pct_change()`로 다시 계산해서 생긴다. 16주 모두 월물 교체 주이고, 새 계약 종가를 옛 계약 종가로 나누면서 월물 간 가격차(콘탱고)가 끼어 0.6~1.7%p 높게 나온다(예: 2026-08-30 HGU26→HGZ26, 답지 −0.43% vs 노트북 +1.09%). 노트북 쪽 이슈로 옮김 |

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

### 2026-11-27 (3차): db 발표 시점·컨센서스·금리 기대·빠진 변수
- **발표 시점**: 월·분기 변수 12개에 발표일 기준 계열 `<col>__release_actual`을 등록했다(value_manifest EVENT, `dt_basis=publication`, value 456행). 발표일은 기준월 2022-12 이후 기간을 ICSG·NBS·해관총서·INE·Cochilco·MINEM·Codelco·Ivanhoe 발표 자료에서 웹으로 확인했다. 근거는 riotinto `reports/copper-db-fix-2026-11-27/release_dates.csv`에 있다. Cochilco 2개 계열(Escondida, El Teniente)의 2023-10, 2024-06, 2026-04는 근거가 없어 넣지 않았다. NFP, ISM, 중국 PMI, 중국 산업생산, CPI는 기존 investing.com 계열을 쓴다.
- **컨센서스**: 새로 만들지 않고 기존 `Com_Econ_*__release_forecast` 5개를 쓴다. 2022-12 이후 공식 발표 일정과 대조했더니 빠진 발표는 CPI 2025-11분(2025-12-18 발표) 1건뿐이었다. 셧다운으로 BLS가 전월비를 내지 않아 비워 두었다.
- **금리 기대**: CME 연방기금 선물의 과거 정산가는 무료로 받을 수 없다(최근 5거래일만 제공, 나머지는 유료 DataMine). 그래서 기존 `Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury`를 기대 변수로 쓴다.
- **빠진 변수**: 차이신 PMI(`Com_PMI_Manufacturing_HSBC_China`)와 LME live warrants(`lme_daily_copper_live_warrants_tonnes`)는 이미 db에 있어 parquet에 열만 넣었다.
- **parquet**: `db/build_copper_parquet.py`로 다시 만들었다. 기존 30열은 수정 전 파일과 값이 같고, 위 계열을 넣어 53열이 되었다. 서프라이즈는 `__release_actual − __release_forecast`로 계산한다.
- **확인된 값 문제(손대지 않음)**: ICSG 2026-01~03·05와 INE 2022~23년은 저장값이 1차 발표치가 아니라 수정치다. 중국 구리 수입 2025년분은 반올림되어 있고 1~2월은 합계를 반씩 나눈 값이다. 중국 부동산 투자는 2026-02 이후 수집이 멈췄다. Codelco 2025년 연간 생산은 2026-05-20에 1,307.6kt로 정정되었다.

### 2026-11-27 (4차): 로컬 답지 갱신
- 시트를 `db/answer.xlsx`로 다시 내려받았다(gws `drive files export`). `구리` 시트는 `col_name` 293셀(1차 81 + 2차 212)만 바뀌었고, 다른 시트는 같다. 빈 `paper` 시트가 새로 생겼다. 노트북 결과는 다시 실행해야 바뀐다.

### 2026-11-27 (5차): 산업생산·기준금리 매핑 321행
- **방법·검증**: 1·2차와 같다. 쓰기 전에 대상 339행의 행 번호, `grain_id`, `요인`, `col_name`이 라이브 시트와 모두 일치하는지 확인했다. `values batchUpdate`로 D열 321셀을 바꿨다. 수정 전후 비교에서 바뀐 셀은 321개였고 모두 D열이었으며 계획과 정확히 일치했다. 그다음 `db/answer.xlsx`를 다시 내려받았다.
- **판정**: 요인 문구로 1차 분류했다. 실제 금리가 바뀐 주 12개의 48행과 애매한 행은 `raw.news` 본문으로 판정했다. 판정표는 scratchpad의 `sheet/plan.csv`에 있다.

| col_name | 처리 | 행 |
|---|---|---|
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` → 2년물 | 기대·발언·결정 대기 뉴스(인하/인상 기대, 결정 대기, 고금리 기조 전망, 인상 종료 기대, 신중론, 긴축 선호 발언, 연설 대기, "미국 국채 수익률 상승" 등)를 `Com_Home_Treasury_Gov_Daily_Treasury_Par_Yield_Curve_Rates_2_Year_Treasury`로 옮김 | 312 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` | 금리와 직접 관계없는 뉴스(연준 독립성 훼손 우려, 트럼프 이사 해임 방침, 채권 매입 재개 가능성, 자금조달 비용 상승 우려 2행)는 비움 | 5 |
| `Com_FRED_Federal_Funds_Target_Range_Upper_Limit` (유지) | "기준금리 동결" 등 결정 문구 6행과, 기사가 그 주의 인상·인하 단행을 보도한 12행(2023-03, 2024-09, 2026-09)을 남김. "신용 여건 완화" 1행은 기사가 2024-09 50bp 인하를 보도하므로 비우지 않고 남김 | (18) |
| `Com_Econ_CN_industrial_prod_yoy` | 소매판매·고정자산투자만 다룬 묶음 뉴스 3행, 근거가 "anemic industrial activity"뿐인 "중국 구리 수요 부진 우려" 1행 비움. 산업생산 수치를 인용한 묶음 7행과 "중국 제조업 활동 위축" 1행(1~2월 산업생산 발표 기사)은 남김 | 4 |
| **합계** | | **321** |

- **결과**: `구리` 시트에서 기준금리 18행(8주), 2년물 312행(89주), 중국 산업생산 30행이다. 2년물은 `db/copper.parquet`에 열이 있으므로 노트북에서 간선으로 인정된다.

### 2026-11-27 (6차): 발표 시점(기준금리·중국 산업생산) 처리
- **원인**: `copper.ipynb`가 parquet 값이 바뀐 주를 발표로 봤다. 그래서 동결된 FOMC나 직전과 같은 값이 나온 달을 발표로 세지 못했다. 또 월별 base 열은 기준월 말에 놓여 실제 발표일과 어긋났다.
- **FOMC 발표일**: `Com_FRED_Federal_Funds_Target_Range_Upper_Limit__release_actual`을 새로 등록했다(EVENT, `dt_basis=publication`, value 96행, 2015-01-28~2026-10-28).
  - 정례·비정례 회의를 모두 넣고 동결도 포함했다. 값은 발표된 목표 범위 상단이다.
  - 출처는 federalreserve.gov 회의 일정과 성명이다. 근거는 riotinto `reports/copper-db-fix-2026-11-27/fomc_release.csv`에 있다.
  - 넣기 전에 base 일간 계열과 대조했다. 96건 모두 발효일 값이 같았고, base 값이 바뀐 32번은 모두 어떤 발표 당일~2일 뒤였다.
  - 2020-03-23 자산매입 성명(서면 의결, 금리 결정 없음)은 뺐다. 2026-09-16은 인상(상단 4.00)이다.
- **중국 산업생산**: NBS 발표 일정표와 보도자료로 기준월 2022-12~2026-10의 발표일 43건을 확인했다. 기존 `Com_Econ_CN_industrial_prod_yoy__release_actual`(investing.com)의 날짜와 모두 같아 고치지 않았다.
- **Cochilco**: 2023-10분 발표일 2023-12-04를 찾아 Escondida, El Teniente 계열에 1행씩 넣었다. 2024-06분과 2026-04분은 발표일을 특정하지 못했다. 각각 2024-08-12, 2026-06-10까지는 발표되었다.
- **parquet**: `__release_actual` 열마다 그 주에 발표가 있었으면 1인 `<col>__is_release` 열을 추가했다. FOMC 계열을 포함해 72열이다. 기존 53열은 Cochilco 2023-10분이 들어간 4주를 빼고 값이 같다.
- **노트북**: `copper.ipynb` scatter의 x와 발표값 나이를 발표일 계열로 계산하게 고쳤다.
  - 발표일 계열이 있으면 `__is_release==1`인 주를 발표로 본다. 동결이나 같은 값도 발표로 센다. 이름이 다른 것은 `RELEASE_TWIN`에 적었다(BLS 고용 → NFP, ISM official → ISM).
  - 맥 폰트(AppleGothic)를 추가하고 전체를 다시 실행했다. 오류는 0이다.
  - 간선 863쌍 중 scatter 점은 859개다. 나머지 4개는 페루 생산의 2023-01~03 간선 주로, 발표일 계열(기준월 2022-12부터)에 직전 발표가 없다.
  - 변수별로 간선 주에 쓰인 값이 발표 주의 값인지와 3주 넘게 지난 값인지를 표로 출력한다.
  - 분기 변수(Ivanhoe 73%, Codelco 47%)는 발표 주가 아닌 주의 뉴스가 많아서 3주 초과 비율이 높게 남는다.

### 2026-11-28 (7차): 간선 주 대조와 답지 38행 수정
- **방법**: 모든 답지 행에서 기사 게재일이 그 행의 주 `(t−7일, t]` 안에 있는지 확인했다. 이어서 발표일 계열이 있는 변수의 행 가운데 발표 주가 아닌 행은 `raw.news` 본문을 읽고 판정했다.
- **기사 게재일**: 6,358행 모두 그 행의 주 안에 있다. 주 키에는 문제가 없다.
- **판정**
  - 기준금리 18행: 16행이 FOMC 발표 주에 있다. 나머지 2행은 다음 주 기사로, 직전 회의의 결정을 보도한다. 모두 맞다.
  - 중국 산업생산 30행: 18행이 발표 주에 있다. 나머지 12행 가운데 9행은 지난 발표를 뒤늦게 인용하거나 다음 발표를 기다리는 기사다. 3행은 오매핑이었다.
  - 다른 24개 변수의 239행: 일간 변수인 달러지수 13행과 CME 재고 6행은 따로 확인했다. 데이터가 비어 있는 주라서(H.10은 2026-11-13까지, CME는 2026-03·08에 빈 주) 매핑 문제가 아니다.
  - 나머지 239행은 서브에이전트 3개가 본문을 읽고 판정했다. 지난 발표 인용 108, 광산 운영 이벤트 65, 발표 대기 9, 본문 부족 17, 발표일 충돌 5, 오매핑 35였다. 판정표는 scratchpad `audit/verdict_{A,B,C}.csv`에 있다.
- **시트 수정**: 1·2차와 같은 방식으로 했다. D열만 바꿨고, 수정 전후 비교에서 바뀐 셀이 계획 수와 같고 모두 D열임을 확인했다. 그다음 `db/answer.xlsx`를 다시 내려받았다.

| col_name | 처리 | 행 |
|---|---|---|
| `Com_Econ_CN_industrial_prod_yoy` | 597행(2023-04-03 기사, 차이신 PMI 발표일)은 차이신 PMI로 옮김. 4012행(8월 공식 PMI)은 중국 공식 PMI로 옮김. 1221행(산업활동 확대 전망뿐)은 비움 | 3 |
| `Com_ICSG_Cu_refined_usage` | 일반 수요 논평, SMM 시황, 가격 전망 12행 비움. 3110행(11월 공식 PMI 기사)은 중국 공식 PMI로, 4449행(Mercuria의 LME 워런트 취소)은 LME cancelled warrants로 옮김 | 14 |
| `Com_Copper_Import_China` | 해관 수입량이 아니라 양산 프리미엄, 현물 입항, 일화를 다룬 9행 비움 | 9 |
| `Com_RealEstateDev_Investment_YoY_China` | 부동산 판매, 에버그란데 청산, 수치 없는 부동산 부진 언급 등 9행 비움. 1844행(기사가 인용한 지표는 PMI)도 요인이 부동산이라 옮기지 않고 비움 | 10 |
| `Com_Econ_CN_pmi_mfg` | PMI를 인용하지 않은 2행(무역 통계, 부양책 기대) 비움 | 2 |
| **합계** | | **38** |

- **고치지 않은 것**
  - 중국 구리 수입의 발표일 충돌 2건(1573, 4307행): 20일 전후에 나오는 해관 세부 품목(전기동) 통계를 인용한다. 발표일 계열은 7~10일의 속보치 기준이다.
  - 페루 2025-06분: 정부 페이지 게시일은 2025-08-15, 언론 보도는 08-18(월)이다. 공식 게시일을 유지했다.
  - Codelco 2023년분: 3월 초의 잠정 보도가 아니라 공식 실적 발표일(2024-03-28)을 유지했다.
  - NFP 연간 벤치마크 수정 3행(2661, 4097, 4098): 같은 BLS 고용 계열의 수정이라 그대로 두었다.
  - 본문이 잘려 판정할 수 없는 17행.
  - 발표 주에 있는 행은 본문을 대조하지 않았다.
- **결과**: 노트북을 다시 실행했다. 오류는 0이다. 간선은 840쌍, scatter 점은 836개다. 간선 주 수는 다음과 같이 바뀌었다.
  - ICSG usage 21 → 9
  - 중국 구리 수입 36 → 28
  - 중국 산업생산 24 → 21
  - 부동산 9 → 8
  - LME cancelled warrants 3 → 4
- **3주 넘게 지난 값을 쓰는 비율**: 기준금리 0%, 중국 산업생산 5%(1주), 중국 구리 수입 7%, 부동산 25%다. 분기 변수는 Ivanhoe 73%, Codelco 47%다.

## 우선순위 (남은 작업)
1. **답지**: §1은 모두 처리했다. 7차에서 발표 주가 아닌 행을 본문과 대조해 38행을 고쳤다. 발표 주에 있는 행과 본문이 잘린 17행은 대조하지 않았다. 답지에 열은 추가하지 않는다(2026-11-27 결정).
2. **db**: 3차에서 발표일·컨센서스·금리 기대·빠진 변수를 반영했다. 6차에서 발표 시점을 마무리했다. 남은 것은 단위(yoy), Codelco 분기값, 값 유형 메타데이터, Cochilco 발표일 2개월(2024-06, 2026-04), CPI 2025-11 처리다.
3. **노트북**: `copper.ipynb`는 6차에서 발표일 기준으로 고치고 다시 실행했다. `experiment/E0*.ipynb`는 아직 값이 바뀐 시점을 발표로 보며(`release_timing='file changes only'`), 5차 답지와 72열 parquet로 다시 실행하지 않았다.

## 참고: 노트북 쪽 이슈
`copper.ipynb` scatter의 x는 0 이하 값이 있는 계열을 차분한다. 그래서 이미 변화량인 변수(NFP 변화, ICSG stock change, CPI mom 등)가 한 번 더 차분된다. 답지나 db가 아니라 노트북 쪽에서 고칠 문제다.

`copper.ipynb` 13번 셀의 구리 수익률은 `100 * raw[PRICE_COL].pct_change()`로 계산한다. 그래서 월물 교체 주에는 월물 간 가격차가 수익률에 들어가 답지 등락률과 어긋난다(2주 부호 반대, 14주 0.5%p 초과). 2026-11-27에 `raw[RETURN_COL]`(`copper_front_pct`)을 쓰도록 고쳤고, 6차에서 다시 실행해 결과에 반영했다. `corn.ipynb`, `gold.ipynb`도 같은 식(`raw[PRICE_COL].pct_change()`)으로 계산하므로 같은 문제가 있을 수 있다.
