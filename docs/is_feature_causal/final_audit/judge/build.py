"""violations.csv의 남은 행(F3/F4/F5) → codex 행별 판정 배치 batches/<c>_b###.txt (DB 기준, parquet 안 씀).
release_dates/judge/build.py와 같은 입력 구조(notebook → db_week).
usage: uv run --with pandas --with pyarrow --with 'psycopg[binary]' python build.py <snapshot dir> [codes=F3,F4,F5] [targets.csv]"""
import json, sys, warnings
from pathlib import Path
import numpy as np, pandas as pd, psycopg

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
SNAP = Path(sys.argv[1]); CODES = (sys.argv[2] if len(sys.argv) > 2 else "F3,F4,F5").split(",")
TABS = {"WTI": "oil", "구리": "copper", "금": "gold", "옥수수": "corn", "밀": "wheat", "커피": "coffee"}
LOGIC = {"copper": "중국 수요·제조업 개선 → 상승, 달러 강세 → 하락, 공급 차질·재고 감소 → 상승, 금리 인상 기대 → 하락",
         "corn": "수출 판매 증가 → 상승, 기말재고 증가 → 하락, 달러 강세 → 하락, 유가 상승 → 상승, 작황 양호 → 하락",
         "gold": "미국 지표 호조(고용·물가·경기 서프라이즈 상회) → 금리 인상 기대 → 하락, 지표 부진 → 상승, 달러 강세 → 하락, 지정학·정책 불확실성 확대 → 상승, 중앙은행 매입 → 상승",
         "oil": "재고 감소·공급 차질·감산 → 상승, 재고 증가·증산 → 하락, 수요 개선(경기 호조) → 상승, 달러 강세 → 하락, 지정학 위험 확대 → 상승",
         "wheat": "생산 전망 하향·작황 악화·가뭄 → 상승, 생산 증가·재고 증가 → 하락, 수출 수요 증가 → 상승, 러시아 수출 제한 → 상승, 달러 강세 → 하락",
         "coffee": "브라질·베트남 생산 감소·가뭄·서리 → 상승, 생산 증가·수출 증가 → 하락, 인증재고 감소 → 상승, 헤알화 강세 → 상승"}
NAME = {"oil": "WTI 원유", "copper": "구리", "gold": "금", "corn": "옥수수", "wheat": "밀", "coffee": "커피"}
CHUNK = 30

v = pd.read_csv(sys.argv[3] if len(sys.argv) > 3 else HERE.parent / "violations.csv", dtype=str, keep_default_na=False)
v = v[v.code.isin(CODES)].drop_duplicates(["tab", "row"])
v["row"] = v.row.astype(int)
sheets = {t: pd.read_pickle(SNAP / f"{c}.pkl") for t, c in TABS.items()}
cols = sorted({c for d in sheets.values() for c in d.col_name if c})
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    man = pd.read_sql("select col_name, update_freq f, coalesce(name_en, name) d, frequency_detail->>'dt_basis' basis, "
                      "coalesce(weekly_lag_nominal,0) lag from value_manifest where col_name = any(%s)", con, params=(cols,)).set_index("col_name")
    vals = pd.read_sql("select col_name, dt, value from value where col_name = any(%s) and dt >= '2018-06-01' order by dt",
                       con, params=(list(v.col_name.unique()),), parse_dates=["dt"])
    news = pd.read_sql("select grain_id, date_publish, title, content from raw.news where grain_id = any(%s)",
                       con, params=(list(v.grain_id.unique()),)).set_index("grain_id")
    fr = pd.read_sql("select commodity, week_end w, 100*pct p from raw.futures_front_weekly", con, parse_dates=["w"]).set_index(["commodity", "w"]).p
V = {c: g.set_index("dt").value for c, g in vals.groupby("col_name")}
pub = lambda c: man.basis.get(c) == "publication" or c.endswith("__release_actual")


def meaning(c):
    m = man.loc[c]
    if pub(c): return "날짜 = 실제 (최초) 공개일"
    if m.f == "D": return "날짜 = 거래일(관측일)"
    if m.f == "W": return f"날짜 = 집계 기준 주의 마지막 날. 발표는 {int(m.lag)}주 뒤"
    return f"날짜 = 기준기간({m.f}) 시작일 또는 연도. 실제 발표일 아님"


def window(c, t):
    s, f = V.get(c), man.f.get(c)
    if s is None: return []
    if pub(c): w = s[(s.index > t - pd.Timedelta(days=100)) & (s.index <= t + pd.Timedelta(days=35))]
    elif f == "D": w = s[(s.index > t - pd.Timedelta(days=14)) & (s.index <= t)]
    elif f == "W": w = s[(s.index > t - pd.Timedelta(days=29)) & (s.index <= t + pd.Timedelta(days=14))]
    else: w = s[(s.index > t - pd.DateOffset(months=16)) & (s.index <= t + pd.DateOffset(months=2))]
    return [[d.strftime("%Y-%m-%d"), round(float(x), 4)] for d, x in w.items()]


def db_week(c, t):
    s = V.get(c)
    if s is None: return {}
    a, b = s[s.index <= t], s[s.index <= t - pd.Timedelta(days=7)]
    x = None
    if len(a) >= 2:
        p, q = a.iloc[-2], a.iloc[-1]
        x, unit = ((100 * (q / p - 1), "%") if (s > 0).all() and p else (q - p, "Δ"))
    return {"value_t": None if a.empty else round(float(a.iloc[-1]), 4), "value_t_dt": None if a.empty else a.index[-1].strftime("%Y-%m-%d"),
            "value_prev_week": None if b.empty else round(float(b.iloc[-1]), 4),
            "released_this_week": bool(((s.index > t - pd.Timedelta(days=7)) & (s.index <= t)).any()),
            "x": None if x is None else round(float(x), 4), "x_unit": None if x is None else unit}


(HERE / "batches").mkdir(exist_ok=True); (HERE / "out").mkdir(exist_ok=True); (HERE / "logs").mkdir(exist_ok=True)
k_all = 0
for t, com in TABS.items():
    g0 = v[v.tab == t]
    if g0.empty: continue
    sh = sheets[t]; vc = sh.col_name[sh.col_name != ""].value_counts()
    sh_cols = sorted(c for c in vc[vc >= 5].index if c in man.index)  # ponytail: candidates = vars with >=5 rows in the tab, widen if better_col misses
    cands = {c: man.d.get(c, "") for c in sh_cols}
    prompt = (HERE / "prompt.md").read_text().replace("{item}", NAME[com]).replace("{logic}", LOGIC[com])
    k = 0
    for var, g in g0.sort_values(["col_name", "주", "row"]).groupby("col_name"):
        rows = list(g.itertuples())
        for i in range(0, len(rows), CHUNK):
            items, arts = [], {}
            for r in rows[i:i + CHUNK]:
                d = pd.Timestamp(r.주)
                items.append({"row": int(r.row), "audit": f"{r.code} {r.detail}", "주_t(일요일)": r.주, "주 구간": f"{(d - pd.Timedelta(days=6)).date()} ~ {d.date()}",
                              f"{NAME[com]}_주간등락률(%)": round(float(fr.get((com, d), np.nan)), 4), "요인": r.요인, "col_name": var,
                              "작용": sh.loc[r.row - 2, "작용"], "grain_id": r.grain_id,
                              "db_week": db_week(var, d), "data": {var: window(var, d)}, "data_meaning": {var: meaning(var)}})
                n = news.loc[r.grain_id] if r.grain_id in news.index else None
                if isinstance(n, pd.DataFrame): n = n.iloc[0]
                arts[r.grain_id] = {"date_publish": str(n.date_publish), "title": n.title, "content": (n.content or "")[:8000]} if n is not None else {"content": ""}
            body = {"variable": var, "variable_desc": man.d.get(var, ""), "candidates": cands, "rows": items, "articles": arts}
            (HERE / "batches" / f"{com}_b{k:03d}.txt").write_text(prompt + "\n\n```json\n" + json.dumps(body, ensure_ascii=False, indent=1) + "\n```\n")
            k += 1
    print(f"{t}: {len(g0)} rows, {k} batches"); k_all += k
print("total batches", k_all)
