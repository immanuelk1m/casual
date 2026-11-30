"""codex 백필 결과 out/*.json → value (기존 행은 덮어쓰지 않음) + docs/backfill_values.csv 근거.
열마다 check 행(DB에 이미 있는 dt)을 DB 값과 대조해, 2개 이상이고 모두 맞을 때만 넣는다(상대오차 0.5% 또는 0.0011).
usage: uv run --with pandas --with 'psycopg[binary]' python load.py [--load]"""
import json, sys, warnings
from pathlib import Path
import pandas as pd, psycopg

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent; ROOT = Path("/Users/sonet/Desktop/casual")
rows = []
for f in sorted((HERE / "out").glob("*.json")):
    for r in json.load(open(f))["rows"]: rows.append({**r, "job": f.stem})
df = pd.DataFrame(rows)
pubc = set(df[df.job.str.endswith("_pub")].col_name)  # _pub reruns supersede the first run for their cols
df = df[~df.col_name.isin(pubc) | df.job.str.endswith("_pub")]
df = df[df.dt.str.match(r"^\d{4}-\d{2}-\d{2}$")]
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    db = pd.read_sql("select col_name, dt::text dt, value db from value where col_name = any(%s)", con, params=(list(df.col_name.unique()),))
    known = set(pd.read_sql("select col_name from value_manifest where col_name = any(%s)", con, params=(list(df.col_name.unique()),)).col_name)
    # DB stores period-end dates (month/quarter end) but the job asked for period starts: move new rows to period end
    for c, g in db.groupby("col_name"):
        e = pd.to_datetime(g.dt)
        if len(e) > 3 and e.dt.is_month_end.mean() > 0.9:
            i = df.col_name == c
            d = pd.to_datetime(df.loc[i, "dt"])
            off = pd.offsets.QuarterEnd(0) if e.dt.is_quarter_end.mean() > 0.9 else pd.offsets.MonthEnd(0)
            df.loc[i, "dt"] = (d + off).dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(["col_name", "dt"], keep="first")
    m = df.merge(db, on=["col_name", "dt"], how="left")
    m["ok"] = (m.value - m.db).abs() <= (0.005 * m.db.abs()).clip(lower=0.0011)
    chk = m[m.db.notna()].groupby("col_name").agg(n=("ok", "size"), ok=("ok", "sum"))
    good = chk[(chk.n >= 2) & (chk.ok == chk.n)].index
    # dt convention must match the DB series: share of day-1 dates, and weekday for weekly series
    d1 = lambda s: (pd.to_datetime(s).dt.day == 1).mean()
    wd = lambda s: pd.to_datetime(s).dt.dayofweek.mode().iloc[0]
    cand = m[m.db.isna()]
    conv_bad = {c for c, g in cand.groupby("col_name")
                if abs(d1(g.dt) - d1(db[db.col_name == c].dt)) > 0.5
                or (len(db[db.col_name == c]) > 3 and pd.to_datetime(db[db.col_name == c].dt).diff().dt.days.median() == 7 and wd(g.dt) != wd(db[db.col_name == c].dt))}
    if conv_bad: print("dt convention mismatch (skipped):", sorted(conv_bad))
    good = good.difference(conv_bad)
    new = m[m.db.isna() & m.col_name.isin(good) & m.col_name.isin(known)].drop_duplicates(["col_name", "dt"])
    rep = chk.assign(new=new.groupby("col_name").size()).fillna(0).astype(int)
    rep["pass"] = rep.index.isin(good)
    print(rep.to_string())
    nochk = sorted(set(df.col_name) - set(chk.index))
    if nochk: print("no check rows (skipped):", nochk)
    if "--load" in sys.argv:
        with con.transaction(), con.cursor() as cur:
            cur.executemany("insert into value (col_name, dt, value) values (%s,%s,%s) on conflict (col_name, dt) do nothing",
                            [(r.col_name, r.dt, float(r.value)) for r in new.itertuples()])
        ev = new[["col_name", "dt", "value", "evidence_url", "tier", "note"]].assign(researched="2026-11-30", method="codex exec + web search")
        out = ROOT / "docs/backfill_values.csv"
        if out.exists(): ev = pd.concat([pd.read_csv(out, keep_default_na=False), ev]).drop_duplicates(["col_name", "dt"], keep="last")
        ev.sort_values(["col_name", "dt"]).to_csv(out, index=False)
        print(f"inserted {len(new)} rows into {new.col_name.nunique()} cols; evidence {out}")
