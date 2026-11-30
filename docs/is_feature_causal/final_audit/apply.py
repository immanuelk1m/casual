"""처리표(plan CSV) → 구글 시트 반영. 쓰기 전 라이브 행이 처리표와 같은지 확인하고, 쓴 뒤 셀 단위로 검증한다.

usage: uv run --with pandas python apply.py plan.csv [--dry]
plan.csv 열: tab,row,주,요인,grain_id,col_name,action,new_col
  action = set (D열 ← new_col, 빈칸이면 비움) | delete (행 삭제)
"""
import json, subprocess, sys
import pandas as pd

SID = "1_aHbz7RJuVJhSseZK2vmCsPm4FI6wnjQO3kH-RraZSc"
ID = ["주", "요인", "grain_id", "col_name"]


def gws(*args, body=None):
    cmd = ["gws", "sheets", "spreadsheets", *args]
    if body is not None: cmd += ["--json", json.dumps(body, ensure_ascii=False)]
    r = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(r.stdout[r.stdout.index("{"):])


def read(tab):
    v = gws("values", "get", "--params", json.dumps({"spreadsheetId": SID, "range": f"{tab}!A1:I"}))["values"]
    d = pd.DataFrame([x + [""] * (len(v[0]) - len(x)) for x in v[1:]], columns=v[0])
    d.index = d.index + 2  # sheet row number
    return d


def main(path, dry):
    plan = pd.read_csv(path, dtype=str, keep_default_na=False)
    plan["row"] = plan.row.astype(int)
    assert not plan.duplicated(["tab", "row"]).any(), "duplicate (tab,row) in plan"
    sids = {s["properties"]["title"]: s["properties"]["sheetId"] for s in
            gws("get", "--params", json.dumps({"spreadsheetId": SID, "fields": "sheets.properties(title,sheetId)"}))["sheets"]}
    for tab, p in plan.groupby("tab"):
        before = read(tab)
        live = before.loc[p.row, ID].reset_index(drop=True)
        bad = (live != p[ID].reset_index(drop=True)).any(axis=1)
        assert not bad.any(), f"{tab}: live rows differ from plan:\n{p[bad.values].head()}"
        sets, dels = p[p.action == "set"], p[p.action == "delete"].row.sort_values(ascending=False)
        print(f"{tab}: set {len(sets)}, delete {len(dels)}" + (" (dry)" if dry else ""))
        if dry: continue
        if len(sets):
            gws("values", "batchUpdate", "--params", json.dumps({"spreadsheetId": SID}),
                body={"valueInputOption": "RAW", "data": [{"range": f"{tab}!D{r.row}", "values": [[r.new_col]]} for r in sets.itertuples()]})
        if len(dels):  # contiguous runs, bottom-up
            runs, rows = [], list(dels)
            for r in rows:
                if runs and runs[-1][0] == r + 1: runs[-1][0] = r
                else: runs.append([r, r])
            gws("batchUpdate", "--params", json.dumps({"spreadsheetId": SID}), body={"requests": [
                {"deleteDimension": {"range": {"sheetId": sids[tab], "dimension": "ROWS", "startIndex": a - 1, "endIndex": b}}} for a, b in runs]})
        exp = before.copy()
        for r in sets.itertuples(): exp.at[r.row, "col_name"] = r.new_col
        exp = exp.drop(index=dels).reset_index(drop=True)
        after = read(tab).reset_index(drop=True)
        assert after.shape == exp.shape, f"{tab}: shape {after.shape} != expected {exp.shape}"
        diff = (after.fillna("") != exp.fillna("")).sum().sum()
        assert diff == 0, f"{tab}: {diff} cells differ from expected"
        print(f"{tab}: verified, {len(before)} -> {len(after)} rows")


if __name__ == "__main__":
    main(sys.argv[1], "--dry" in sys.argv)
