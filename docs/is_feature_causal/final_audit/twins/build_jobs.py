"""violations.csv의 F9(발표일 쌍둥이 없는 M/Q/A/SA 원 계열) → 출처·빈도별 codex 발표일 조사 작업 jobs/<id>.txt.
release_dates/research/build_jobs.py와 같은 프롬프트 규칙. 결과 행마다 col_name을 둔다.
usage: uv run --with pandas --with 'psycopg[binary]' python build_jobs.py"""
import json, warnings
from pathlib import Path
import pandas as pd, psycopg

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
MAX_COLS, MAX_REFS = 4, 160
PROMPT = """아래 대상 열마다, 기준기간(ref_dt)별 실제 **최초 공개일**을 찾는다. exa 웹 검색 도구로 공식 출처(발표 기관의 release schedule 아카이브, 보도자료, 보고서 PDF의 발행일)를 우선 확인하고, 없으면 당시 기사(Reuters, Bloomberg, 해당국 통신사, 업계지)로 확인한다. 셸 명령은 쓰지 않는다.

- 출처: {source}. 열마다 `name`, `measure_basis`, `source_hint`(공식 URL), `schedule_hint`(DB에 등록된 명목 일정, 검증 전)가 있다.
- `refs`의 기준기간마다 결과를 하나씩 낸다. 기준기간 정의는 `dt_convention`을 따른다(M = 그 달, Q = 그 분기, A = 그 해/시장연도).
- 같은 보고서에서 함께 발표되는 열은 날짜가 같다. 공식 연간 일정표 한 장으로 여러 기준기간을 확인할 수 있으면 그 URL을 반복해 써도 된다.
- 셧다운 등으로 늦어지거나 두 기간을 한 번에 공개했으면 실제 공개일을 그대로 쓰고 note에 적는다.
- 확인하지 못한 기준기간은 release_dt를 빈 문자열로 두고 note에 이유를 쓴다. 명목 일정(`schedule_hint`)이나 규칙으로 추측하지 않는다. 다만 기관이 공식 사전 일정표(advance release calendar)를 게시했고 그 날짜에 발표됐다는 근거가 있으면 official_calendar로 쓴다.
- tier: official_page(발표 기관), official_calendar(기관 일정표), news_secondary(기사), data_vendor(investing.com 등 캘린더), none.
- 날짜는 발표 기관 현지 날짜(YYYY-MM-DD)다.

```json
{body}
```
"""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["releases", "notes"], "properties": {
    "releases": {"type": "array", "items": {"type": "object", "additionalProperties": False,
        "required": ["col_name", "ref_dt", "release_dt", "evidence_url", "tier", "note"], "properties": {
            "col_name": {"type": "string"}, "ref_dt": {"type": "string"}, "release_dt": {"type": "string"}, "evidence_url": {"type": "string"},
            "tier": {"type": "string", "enum": ["official_page", "official_calendar", "news_secondary", "data_vendor", "none"]},
            "note": {"type": "string"}}}},
    "notes": {"type": "string"}}}


def main():
    v = pd.read_csv(HERE.parent / "violations.csv", dtype=str, keep_default_na=False)
    v = v[v.code == "F9"]
    cols = sorted(v.col_name.unique())
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        man = pd.read_sql("select col_name, coalesce(name_en, name) name, source, update_freq f, frequency_detail->>'source_url' url, "
                          "frequency_detail->'semantic_gate'->>'date_convention' dc, frequency_detail->'semantic_gate'->>'measure_basis' mb, "
                          "frequency_detail->'weekly_lag_policy'->'release' rel, frequency_detail->'weekly_lag_policy'->>'note' reln "
                          "from value_manifest where col_name=any(%s)", con, params=(cols,)).set_index("col_name")
        vals = pd.read_sql("select col_name, dt from value where col_name=any(%s) order by dt", con, params=(cols,), parse_dates=["dt"])
    for d in ("jobs", "out", "logs"): (HERE / d).mkdir(exist_ok=True)
    (HERE / "schema.json").write_text(json.dumps(SCHEMA, ensure_ascii=False))
    jobs = {}
    for (src, f), g in man.loc[cols].groupby(["source", "f"]):
        chunk, n, k = [], 0, 0
        for c in g.index:
            w = pd.to_datetime(v[v.col_name == c]["주"])
            lo = w.min() - pd.DateOffset(months=18 if f in ("A", "SA") else 7)
            refs = [d.strftime("%Y-%m-%d") for d in vals[(vals.col_name == c) & (vals.dt >= lo) & (vals.dt <= w.max())].dt]
            m = man.loc[c]
            t = {"col_name": c, "name": m["name"], "freq": f, "dt_convention": m.dc or "기준기간 시작일", "measure_basis": m.mb,
                 "source_hint": m.url, "schedule_hint": (json.dumps(m.rel, ensure_ascii=False) if m.rel else "") + (f" {m.reln}" if m.reln else ""),
                 "refs": refs}
            if chunk and (len(chunk) >= MAX_COLS or n + len(refs) > MAX_REFS):
                jobs[f"{src}__{f}_{k}"] = (src, chunk); chunk, n, k = [], 0, k + 1
            chunk.append(t); n += len(refs)
        jobs[f"{src}__{f}_{k}"] = (src, chunk)
    for jid, (src, chunk) in jobs.items():
        (HERE / "jobs" / f"{jid}.txt").write_text(PROMPT.replace("{source}", src).replace("{body}", json.dumps({"targets": chunk}, ensure_ascii=False, indent=1)))
    print(f"{len(cols)} cols, {len(jobs)} jobs, {sum(len(t['refs']) for _, c in jobs.values() for t in c)} refs")


if __name__ == "__main__":
    main()
