"""violations.csv의 F3/F4(값 공백) → 출처별 codex 백필 조사 작업 jobs/<source>.txt.
usage: uv run --with pandas --with 'psycopg[binary]' python build_jobs.py [col ...]   (인자 없으면 F3/F4 전체)"""
import json, sys, warnings
from pathlib import Path
import pandas as pd, psycopg

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
SKIP = set()  # cols handled elsewhere

PROMPT = """너는 commodity DB의 빈 구간을 채우기 위해 공식 과거 값을 찾는다. 셸 명령은 쓰지 않는다. exa 웹 검색·크롤 도구(없으면 웹 검색)로 직접 찾는다.

## 규칙
- 대상 열마다 `need`에 적힌 날짜(dt)의 값을 찾는다. dt 규칙은 `dt_convention`과 `db_sample`(DB에 이미 있는 행)을 그대로 따른다. 단위·스케일·부호도 db_sample과 같게 맞춘다.
- 출처 우선순위: 1) 발표 기관의 공식 아카이브·보고서·데이터 파일(`source_hint`) 2) 공식 수치를 그대로 옮긴 통신 기사(Reuters, Bloomberg, S&P Global, Argus, 해당국 통신사) 3) 데이터 벤더 캘린더(investing.com 등).
- 같은 기간 값이 여러 판(예비치·수정치)으로 있으면, db_sample과 겹치는 기간에서 DB가 어느 판을 저장했는지 먼저 확인하고 같은 판을 쓴다. 판단 근거를 note에 쓴다.
- db_sample의 dt 가운데 최소 2개를 `check` 행으로 다시 찾아 넣는다(값이 DB와 같은지 대조용). check 행은 is_check=true.
- 찾지 못한 dt는 행을 만들지 않는다. 추측·보간·계산으로 만들지 않는다. 다만 공식 표가 수준값만 주고 대상이 그 차분(주간 변화 등)이면, 공식 수준값 두 개의 차로 계산해도 되고 note에 "차분 계산"이라고 쓴다.
- 대상 열이 공식적으로 존재하지 않던 기간(예: 그룹 결성 전, 통계 개시 전)은 notes에 적는다.
- tier: official_page | official_file | news_secondary | data_vendor.

```json
{body}
```
"""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["rows", "notes"], "properties": {
    "rows": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "required": ["col_name", "dt", "value", "is_check", "evidence_url", "tier", "note"], "properties": {
            "col_name": {"type": "string"}, "dt": {"type": "string"}, "value": {"type": "number"}, "is_check": {"type": "boolean"},
            "evidence_url": {"type": "string"}, "tier": {"type": "string", "enum": ["official_page", "official_file", "news_secondary", "data_vendor"]},
            "note": {"type": "string"}}}},
    "notes": {"type": "string"}}}


def need_dates(f, weeks, have, lag):
    """dt values a row at week t needs (missing from DB). W: on the series' usual weekday."""
    out = set()
    wd = pd.Series(pd.to_datetime(sorted(have))).dt.dayofweek.mode()
    wd = int(wd.iloc[0]) if len(wd) else 4
    for t in weeks:
        if f == "D":
            r = pd.bdate_range(t - pd.Timedelta(days=13), t)
        elif f == "W":
            e = t - pd.Timedelta(weeks=lag)
            r = [d for d in pd.date_range(e - pd.Timedelta(days=20), e) if d.dayofweek == wd]
        elif f in ("M", "4W", "10D"):
            r = pd.date_range((t - pd.DateOffset(months=4)).replace(day=1), t, freq="MS")
        elif f in ("Q", "SA"):
            r = pd.date_range((t - pd.DateOffset(months=12)).replace(day=1), t, freq="QS")
        else:
            r = pd.date_range((t - pd.DateOffset(years=2)).replace(month=1, day=1), t, freq="YS")
        out |= {d.strftime("%Y-%m-%d") for d in r}
    return sorted(out - have)


def main():
    v = pd.read_csv(HERE.parent / "violations.csv", dtype=str, keep_default_na=False)
    v = v[v.code.isin(["F3", "F4"]) & ~v.col_name.isin(SKIP)]
    if len(sys.argv) > 1: v = v[v.col_name.isin(sys.argv[1:])]
    cols = sorted(v.col_name.unique())
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        man = pd.read_sql("select col_name, name, name_en, source, unit, update_freq f, coalesce(weekly_lag_nominal,0) lag, "
                          "frequency_detail->>'source_url' url, frequency_detail->'semantic_gate'->>'date_convention' dc, "
                          "frequency_detail->'semantic_gate'->>'measure_basis' mb, frequency_detail->>'dt_basis' = 'publication' pub from value_manifest where col_name=any(%s)",
                          con, params=(cols,)).set_index("col_name")
        vals = pd.read_sql("select col_name, dt::text dt, value from value where col_name=any(%s) order by dt", con, params=(cols,))
    (HERE / "jobs").mkdir(exist_ok=True); (HERE / "out").mkdir(exist_ok=True); (HERE / "logs").mkdir(exist_ok=True)
    (HERE / "schema.json").write_text(json.dumps(SCHEMA, ensure_ascii=False))
    for src, g in v.groupby(v.col_name.map(man.source)):
        targets = []
        for c, gc in g.groupby("col_name"):
            m, s = man.loc[c], vals[vals.col_name == c]
            weeks = sorted(pd.to_datetime(gc["주"].unique()))
            need = need_dates(m.f, weeks, set(s.dt), int(m.lag))
            if m.pub or c.endswith("__release_actual"):  # dt = publication date: ask for every release in the span
                need = [f"{(weeks[0] - pd.DateOffset(months=3 if m.f in ('M', 'EVENT') else 13)).date()} ~ {weeks[-1].date()} 사이의 모든 발표 (dt = 발표일)"]
            targets.append({"col_name": c, "name": m.name_en or m.name, "unit": m.unit, "freq": m.f, "weekly_lag": int(m.lag),
                            "dt_convention": "발표일(공개일)" if (m.pub or c.endswith("__release_actual")) else m.dc or ("거래일" if m.f == "D" else "기준기간 시작일(월=1일)" if m.f in ("M", "Q", "A") else "집계 주의 마지막 날"),
                            "measure_basis": m.mb, "source_hint": m.url, "db_sample": s.head(3).values[:, 1:].tolist() + s.tail(3).values[:, 1:].tolist(),
                            "need": need})
        body = {"source": src, "targets": targets}
        (HERE / "jobs" / f"{src}.txt").write_text(PROMPT.replace("{body}", json.dumps(body, ensure_ascii=False, indent=1)))
        print(f"{src}: {len(targets)} cols, {sum(len(t['need']) for t in targets)} dates")


if __name__ == "__main__":
    main()
