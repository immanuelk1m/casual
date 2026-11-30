"""codex 판정 out/*.json + 대상 CSV → 처리표 ../plans/<name>.csv, 예외 ../accepted.csv 추가, 판정 기록 docs/issue_final_review.csv.
규칙 (18차 + 2026-11-30 사용자 결정):
  F3/F4(그 주 DB 값 없음): better_col(값 있는 DB 변수)이면 이동, 아니면 D열 비움
  F5(발표 주 아님): 시점불일치 → 행 삭제 / 오매핑+better_col → 이동 / 오매핑 → D열 비움 / OK·데이터불일치·요인문구오류·판단불가 → 유지(accepted)
usage: uv run --with pandas --with pyarrow --with 'psycopg[binary]' python merge.py <targets.csv> <snapshot dir> <plan name>"""
import json, sys
from pathlib import Path
import pandas as pd, psycopg

HERE = Path(__file__).parent; ROOT = Path("/Users/sonet/Desktop/casual")
TABS = {"WTI": "oil", "구리": "copper", "금": "gold", "옥수수": "corn", "밀": "wheat", "커피": "coffee"}
tg = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False).drop_duplicates(["tab", "row"])
snap, name = Path(sys.argv[2]), sys.argv[3]
res = []
for f in sorted((HERE / "out").glob("*.json")):
    com = f.stem.split("_b")[0]
    tab = {v: k for k, v in TABS.items()}[com]
    for r in json.load(open(f))["results"]: res.append({**r, "tab": tab, "row": str(r["row"])})
res = pd.DataFrame(res).drop_duplicates(["tab", "row"], keep="last")
m = tg.merge(res, on=["tab", "row"], how="left")
miss = m[m.verdict.isna()]
assert miss.empty, f"{len(miss)} target rows have no verdict: {miss[['tab', 'row']].head().values.tolist()}"
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    have = set(pd.read_sql("select distinct col_name from value", con).col_name)
for t, c in TABS.items():  # rows must still be identical in the snapshot
    d = pd.read_pickle(snap / f"{c}.pkl"); d.index = (d.index + 2).astype(str)
    x = m[m.tab == t]
    assert (d.loc[x.row, ["주", "요인", "grain_id", "col_name"]].values == x[["주", "요인", "grain_id", "col_name"]].values).all(), f"{t}: snapshot drift"


def act(r):
    bc = r.better_col if r.better_col in have and r.better_col != r.col_name else ""
    if r.code in ("F3", "F4"):
        return ("set", bc, "값 없음 → 더 맞는 변수") if bc else ("set", "", "그 주 DB 값 없음(공식 출처 없음) → 비움")
    if r.verdict == "시점불일치": return ("delete", "", "시점불일치(발표 주 아님)")
    if r.verdict == "오매핑": return ("set", bc, "오매핑 → 이동") if bc else ("set", "", "오매핑 → 비움")
    return ("keep", "", f"유지({r.verdict})")


m[["action", "new_col", "why"]] = m.apply(lambda r: pd.Series(act(r)), axis=1)
plan = m[m.action != "keep"][["tab", "row", "주", "요인", "grain_id", "col_name", "action", "new_col", "why"]]
plan.to_csv(HERE.parent / "plans" / f"{name}.csv", index=False)
acc = m[m.action == "keep"].assign(reason=lambda d: d.verdict + ": " + d.note)[["tab", "주", "요인", "col_name", "grain_id", "code", "reason"]]
ap = HERE.parent / "accepted.csv"
if ap.exists(): acc = pd.concat([pd.read_csv(ap, dtype=str, keep_default_na=False), acc]).drop_duplicates(["tab", "주", "요인", "col_name", "grain_id", "code"])
acc.to_csv(ap, index=False)
log = m[["tab", "row", "주", "요인", "col_name", "grain_id", "code", "verdict", "timing", "mapping", "better_col", "news_claim", "note", "action", "new_col", "why"]].assign(round=name)
lp = ROOT / "docs/issue_final_review.csv"
if lp.exists(): log = pd.concat([pd.read_csv(lp, dtype=str, keep_default_na=False), log])
log.to_csv(lp, index=False)
print(m.groupby(["tab", "code", "verdict"]).size().to_string())
print(m.groupby(["tab", "action"]).size().to_string())
