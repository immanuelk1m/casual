"""답지(구글 시트 6탭) ↔ commodity DB(value, value_manifest) 기계 대조. 위반이 있으면 exit 1.

usage: uv run --with pandas --with pyarrow --with 'psycopg[binary]' python audit.py [--snapshot DIR] [--save DIR]
  --snapshot DIR : 라이브 시트 대신 DIR/<c>.pkl을 읽음.   --save DIR : 라이브 시트를 DIR/<c>.pkl로 저장
출력: violations.csv (tab,row,주,요인,col_name,grain_id,code,detail). accepted.csv의 (tab,주,요인,col_name,grain_id,code)는 예외.

F1 manifest 없음 | F2 value 없음 | F3 주 < 계열 첫 dt | F4 직전 값이 빈도 창보다 오래됨
F5 발표일 계열인데 (t-7, t]에 발표 없음 | F6 등락률 ≠ raw.futures_front_weekly | F7 중복·작용 값 이상
F8 쌍둥이(__release_actual)가 있는데 원 계열을 씀 | F9 M/Q/A/SA 원 계열인데 발표일 쌍둥이 없음
"""
import json, subprocess, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd, psycopg

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
SID = "1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc"
TABS = {"WTI": "oil", "구리": "copper", "금": "gold", "옥수수": "corn", "밀": "wheat", "커피": "coffee"}
WIN = {"D": 10, "W": 21, "10D": 21, "4W": 35, "M": 75, "Q": 200, "SA": 300, "A": 550}  # days since last obs
KEY = ["tab", "주", "요인", "col_name", "grain_id", "code"]


def sheet(tab: str) -> pd.DataFrame:
    r = subprocess.run(["gws", "sheets", "spreadsheets", "values", "get", "--params",
                        json.dumps({"spreadsheetId": SID, "range": f"{tab}!A1:I"})], capture_output=True, text=True, check=True)
    v = json.loads(r.stdout)["values"]
    return pd.DataFrame([x + [""] * (len(v[0]) - len(x)) for x in v[1:]], columns=v[0])


def main(argv: list[str]) -> int:
    snap = Path(argv[argv.index("--snapshot") + 1]) if "--snapshot" in argv else None
    save = Path(argv[argv.index("--save") + 1]) if "--save" in argv else None
    sh = {}
    for t, c in TABS.items():
        sh[t] = pd.read_pickle(snap / f"{c}.pkl") if snap else sheet(t)
        sh[t]["row"] = sh[t].index + 2
        if save: save.mkdir(parents=True, exist_ok=True); sh[t].drop(columns="row").to_pickle(save / f"{c}.pkl")
    cols = sorted({x for d in sh.values() for x in d.col_name if x})
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        man = pd.read_sql("select col_name, update_freq f, frequency_detail->>'dt_basis' = 'publication' pub from value_manifest "
                          "where col_name = any(%s) or col_name = any(%s)", con,
                          params=(cols, [c + "__release_actual" for c in cols])).set_index("col_name")
        vals = pd.read_sql("select col_name, dt from value where col_name = any(%s)", con, params=(cols,), parse_dates=["dt"])
        fr = pd.read_sql("select commodity, week_end w, round((100*pct)::numeric, 2)::float p from raw.futures_front_weekly",
                         con, parse_dates=["w"]).set_index(["commodity", "w"]).p
    V = {k: np.sort(g.dt.values) for k, g in vals.groupby("col_name")}
    out = []
    for t, d in sh.items():
        add = lambda r, code, detail="": out.append({"tab": t, "row": r.row, "주": r.주, "요인": r.요인, "col_name": r.col_name,
                                                     "grain_id": r.grain_id, "code": code, "detail": detail})
        d = d.assign(w=pd.to_datetime(d["주"]))
        f = d.w.map(lambda w: fr.get((TABS[t], w), np.nan))
        s = pd.to_numeric(d["등락률(%)"].str.rstrip("%"), errors="coerce")
        for r in d[f.isna() | ((s - f).abs() > 0.006)].itertuples(): add(r, "F6", f"sheet={r._2} front={fr.get((TABS[t], r.w))}")
        for r in d[d.duplicated(["주", "요인", "col_name", "grain_id"], keep="first") | ~d["작용"].isin(["상승", "하락", ""])].itertuples():
            add(r, "F7", f"작용={r.작용}")
        for r in d[d.col_name != ""].itertuples():
            c = r.col_name
            if c not in man.index: add(r, "F1"); continue
            a = V.get(c)
            if a is None: add(r, "F2"); continue
            w = np.datetime64(r.w)
            freq, pub = man.at[c, "f"], bool(man.at[c, "pub"]) or c.endswith("__release_actual")
            twin = c + "__release_actual"
            if not pub and freq in ("M", "Q", "A", "SA"):
                add(r, "F8" if twin in man.index else "F9", freq)
            prior = a[a <= w]
            if len(prior) == 0: add(r, "F3", f"first={str(a[0])[:10]}"); continue
            age = int((w - prior[-1]) / np.timedelta64(1, "D"))
            if pub and age > 6: add(r, "F5", f"last_release={str(prior[-1])[:10]}")
            elif not pub and age > WIN.get(freq, 10**6): add(r, "F4", f"{freq} last={str(prior[-1])[:10]} age={age}d")
    v = pd.DataFrame(out, columns=["tab", "row", "주", "요인", "col_name", "grain_id", "code", "detail"])
    acc = HERE / "accepted.csv"
    if acc.exists():
        ok = pd.read_csv(acc, dtype=str, keep_default_na=False)
        v = v.merge(ok[KEY].drop_duplicates(), on=KEY, how="left", indicator=True)
        v = v[v._merge == "left_only"].drop(columns="_merge")
    v.to_csv(HERE / "violations.csv", index=False)
    summary = v.pivot_table(index="tab", columns="code", values="row", aggfunc="count", fill_value=0).reindex(TABS, fill_value=0)
    print({t: (len(d), int((d.col_name != "").sum())) for t, d in sh.items()})
    print(summary.to_string() if len(v) else "violations: 0")
    return 1 if len(v) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
