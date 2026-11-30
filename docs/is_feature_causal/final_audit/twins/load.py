"""codex 발표일 조사 out/*.json → <col>__release_actual 쌍둥이(value_manifest + value) + docs/release_dates_monthly.csv 근거.
release_dates/research_followup/load.py의 TWIN_SQL·twin_rows와 같은 규칙(같은 날 두 기간이면 최신 기간만).
usage: uv run --with pandas --with 'psycopg[binary]' python load.py [--load]"""
import json, sys, warnings
from pathlib import Path
import pandas as pd, psycopg

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent; ROOT = Path("/Users/sonet/Desktop/casual")
OK = lambda s: s.str.match(r"^\d{4}-\d{2}-\d{2}$")
TWIN_SQL = """insert into value_manifest (col_name, name, source, unit, currency, data_start, update_freq, source_name_ko, name_en, frequency_detail, metadata_json, target, code, importance)
  select col_name||'__release_actual', name||' (발표일 기준 실제치)', source, unit, currency, data_start, 'EVENT', source_name_ko, coalesce(name_en,name)||' (release-dated actual)',
  jsonb_build_object('note', %s::text, 'field','actual','dt_basis','publication','date_anchor','publication_date','base_col_name',col_name,
    'release_evidence', jsonb_build_object('file','docs/release_dates_monthly.csv (casual repo)','researched','2026-11-30','method','codex exec + web search')),
  '{"storage_family": "non_derivative"}'::jsonb, target, code, importance from value_manifest where col_name=%s
  on conflict (col_name) do nothing"""
NOTE = "One row per first publication of a reference period; dt = official first release date. value = currently stored base value (may be revised, not first print)."

rel = pd.DataFrame([r for f in sorted((HERE / "out").glob("*.json")) for r in json.load(open(f))["releases"]])
rel = rel.assign(_d=OK(rel.release_dt)).sort_values("_d", kind="stable").drop_duplicates(["col_name", "ref_dt"], keep="last")  # a dated answer beats an undated one
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    base = pd.read_sql("select col_name, dt::text ref_dt, value from value where col_name = any(%s)", con, params=(list(rel.col_name.unique()),))
    m = rel[OK(rel.release_dt)].merge(base, on=["col_name", "ref_dt"], how="inner")
    fwd = m.col_name.str.startswith("argaam_")  # OSP is announced ~1 month before its delivery month
    m = m[(m.release_dt >= m.ref_dt) | (fwd & (pd.to_datetime(m.release_dt) >= pd.to_datetime(m.ref_dt) - pd.Timedelta(days=45)))]  # else a release cannot precede its reference period
    m = m.sort_values(["col_name", "release_dt", "ref_dt"]).drop_duplicates(["col_name", "release_dt"], keep="last")
    rep = rel.groupby("col_name").agg(refs=("ref_dt", "size"), dated=("release_dt", lambda s: int(OK(s).sum())))
    rep["twin_rows"] = m.groupby("col_name").size().reindex(rep.index).fillna(0).astype(int)
    print(rep.to_string()); print("total twin rows", int(rep.twin_rows.sum()), "cols with rows", int((rep.twin_rows > 0).sum()))
    if "--load" in sys.argv:
        with con.transaction():
            for c, g in m.groupby("col_name"):
                con.execute(TWIN_SQL, (NOTE, c))
                with con.cursor() as cur:
                    cur.executemany("insert into value (col_name, dt, value) values (%s,%s,%s) on conflict (col_name, dt) do nothing",
                                    [(c + "__release_actual", r.release_dt, float(r.value)) for r in g.itertuples()])
        ev = rel.assign(flag="")[["col_name", "ref_dt", "release_dt", "evidence_url", "tier", "note", "flag"]]
        old = pd.read_csv(ROOT / "docs/release_dates_monthly.csv", keep_default_na=False)
        key = lambda d: d.col_name + "|" + d.ref_dt
        out = pd.concat([old[~key(old).isin(set(key(ev)))], ev]).sort_values(["col_name", "ref_dt"])
        out.to_csv(ROOT / "docs/release_dates_monthly.csv", index=False)
        print("evidence rows", len(old), "->", len(out))
