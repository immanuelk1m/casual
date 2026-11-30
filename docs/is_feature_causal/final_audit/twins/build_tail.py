"""보류 행(../held_r2.csv) 주변의 발표일 미확인 기준기간(../undated_refs.csv) → codex 발표일 조사 jobs/tail__<src>_<k>.txt.
build_jobs.py와 같은 프롬프트·스키마. 기준일(오늘)을 명시해 '아직 미래'로 잘못 거르지 않게 한다.
usage: uv run --with pandas --with 'psycopg[binary]' python build_tail.py"""
import json, warnings
from pathlib import Path
import pandas as pd, psycopg
from build_jobs import PROMPT, HERE, MAX_COLS, MAX_REFS

warnings.filterwarnings("ignore")
W = {"M": 120, "Q": 200, "SA": 400, "A": 550}
h = pd.read_csv(HERE.parent / "held_r2.csv", dtype=str); h["base"] = h.col_name.str[:-16]
u = pd.read_csv(HERE.parent / "undated_refs.csv", dtype=str)
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    man = pd.read_sql("select col_name, coalesce(name_en, name) name, source, update_freq f, frequency_detail->>'source_url' url, "
                      "frequency_detail->'semantic_gate'->>'date_convention' dc, frequency_detail->'semantic_gate'->>'measure_basis' mb "
                      "from value_manifest where col_name=any(%s)", con, params=(list(h.base.unique()),)).set_index("col_name")
need = {}
for c, g in h.groupby("base"):
    r = pd.to_datetime(u[u.col_name == c].ref_dt); w = pd.Timedelta(days=W.get(man.f.get(c), 120))
    ts = pd.to_datetime(g.주)
    need[c] = sorted({d.strftime("%Y-%m-%d") for d in r if ((ts >= d) & (ts - w <= d)).any()})
jobs = {}
for (src, f), g in man.loc[[c for c in need if need[c]]].groupby(["source", "f"]):
    chunk, n, k = [], 0, 0
    for c in g.index:
        m = man.loc[c]
        t = {"col_name": c, "name": m["name"], "freq": f, "dt_convention": m.dc or "기준기간 시작일", "measure_basis": m.mb,
             "source_hint": m.url, "schedule_hint": "", "refs": need[c]}
        if chunk and (len(chunk) >= MAX_COLS or n + len(t["refs"]) > MAX_REFS):
            jobs[f"tail__{src}__{f}_{k}"] = (src, chunk); chunk, n, k = [], 0, k + 1
        chunk.append(t); n += len(t["refs"])
    jobs[f"tail__{src}__{f}_{k}"] = (src, chunk)
note = "\n- 오늘은 2026-11-30이다. 기준기간이 2026년이어도 이미 발표됐을 수 있으니 반드시 확인한다.\n"
for jid, (src, chunk) in jobs.items():
    (HERE / "jobs" / f"{jid}.txt").write_text(PROMPT.replace("{source}", src).replace("- 날짜는", note.strip() + "\n- 날짜는", 1)
                                              .replace("{body}", json.dumps({"targets": chunk}, ensure_ascii=False, indent=1)))
print(f"{sum(map(bool, need.values()))} cols, {len(jobs)} jobs, {sum(len(v) for v in need.values())} refs")
