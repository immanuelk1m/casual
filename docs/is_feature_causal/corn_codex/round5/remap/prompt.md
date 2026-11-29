너는 옥수수 답지의 오매핑 행을 다시 매핑한다. 자료는 아래 JSON과 작업 폴더의 `pool.csv`에 있다.

- `rows`: 앞선 검수에서 "오매핑"(또는 세계은행 월간 가격에 잘못 붙은 행)으로 판정된 행이다. 현재 col_name, 요인, 작용, 기사 본문, 앞선 검수 메모(`prev_note`)가 있다.
- `pool.csv`: postgres `value_manifest`의 옥수수 관련 후보 열 3,246개다. 열은 col_name, name, name_en, update_freq, unit, mn, mx(데이터 기간)다. `rg -i '<키워드>' pool.csv`처럼 검색만 하고, 파일을 고치지 않는다.
- `priority_candidates`: 먼저 볼 후보다. 옥수수 parquet에 이미 있는 열과 이번에 추가한 열(CBOT 밀 근월물 `wheat_front`, 대두 현물 지수 등)이다.

행마다 `target_col`을 하나 고른다.
- 기사가 말하는 것과 **같은 지표**여야 한다. 대상(국가·거래소·범위), 개념(가격 / 재고 / 수출 판매 / 선적 / 생산 등), 빈도가 맞아야 한다. 비슷하기만 한 대리변수는 고르지 않는다.
  - CBOT 밀 선물(일간·주간 가격 변동) → `wheat_front`.
  - CBOT 대두 선물 가격 변동 → `Com_Barchart_Cash_National_Soybean_Index`(대두 전국 현물 지수, CBOT 근월물+베이시스로 일간 방향이 같다).
  - 원유 가격 변동 → `Oil_EIA_Cushing_WTI_Spot_Price_Daily_USD_Per_Barrel`(브렌트를 말하면 pool에서 브렌트 일간 열).
  - 세계은행 월간 가격 열은, 기사가 실제로 월간 평균 가격을 말할 때만 유지한다.
- 후보의 mn~mx가 그 행의 주(`주`)를 포함해야 한다.
- 현재 col_name이 사실 맞으면 현재 col_name을 그대로 쓴다.
- 맞는 열이 없으면 빈 문자열("")을 쓴다. 예: 일일 수출 판매 속보(flash sale), 민간 추정치, 일반적인 수요 서술.
- `reason`: 한국어 한 문장으로, 고른 열이 기사 내용과 어떻게 같은지, 또는 왜 맞는 열이 없는지 쓴다.

모든 입력 행에 대해 row 번호 그대로 정확히 한 개씩 결과를 낸다.
