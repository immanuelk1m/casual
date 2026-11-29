"""db/answer.xlsx 옥수수 탭의 간선 행(parquet 열에 있는 col_name) → codex 판정용 배치(batches/b###.txt). row = 시트 행 번호.
usage: python build.py <repo root> <override.csv: row,col>  (round 5: only override rows, judged on their new col)"""
import json, sys, warnings
from pathlib import Path
import pandas as pd, psycopg
warnings.filterwarnings('ignore')

HERE = Path(__file__).parent
ROOT = Path(sys.argv[1])
CHUNK = 30
raw = pd.read_parquet(ROOT / 'db/corn.parquet').set_index('dt')
raw.index = pd.to_datetime(raw.index)
exog = [c for c in raw.columns if c not in ('corn_front', 'corn_front_pct')]
a = pd.read_excel(ROOT / 'db/answer.xlsx', sheet_name='옥수수')
a['row'] = a.index + 2
a['var'] = a.col_name.str.strip()
ov = pd.read_csv(sys.argv[2]).set_index('row').col
a = a[a.row.isin(ov.index)].copy(); a['var'] = a.row.map(ov)
a['date'] = pd.to_datetime(a['주'])
e = a[a['var'].isin(exog)].copy()
e['ret'] = raw.corn_front_pct.reindex(e.date).to_numpy()

# notebook x (same as corn.ipynb release_change)
NB = {}
for v in exog:
    s = raw[v].dropna(); rel = s[s.ne(s.shift())]
    x, unit = ((100 * rel.pct_change(fill_method=None), '%') if (s > 0).all() else (rel.diff(), 'Δ'))
    NB[v] = (x.reindex(x.index.union(raw.index)).ffill().reindex(raw.index), unit, raw[v], set(rel.index))

with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    news = pd.read_sql("select grain_id, date_publish, title, content from raw.news where grain_id = any(%s)",
                       con, params=(list(e.grain_id.unique()),)).set_index('grain_id')
    man = pd.read_sql("select col_name, update_freq f, coalesce(name_en, name) d, frequency_detail->>'dt_basis' basis, "
                      "coalesce(weekly_lag_nominal,0) lag from value_manifest where col_name = any(%s)",
                      con, params=(exog,)).set_index('col_name')
    vals = pd.read_sql("select col_name, dt, value from value where col_name = any(%s) and dt >= '2018-06-01' order by dt",
                       con, params=(exog,), parse_dates=['dt'])
    wf = pd.read_sql("select dt, close as value from raw.futures_front_daily where commodity='wheat' and dt >= '2018-06-01'", con, parse_dates=['dt'])
V = {c: g.set_index('dt').value for c, g in vals.groupby('col_name')}
V['wheat_front'] = wf.set_index('dt').value
man.loc['wheat_front'] = ['D', 'CBOT SRW wheat front-month futures close (US cents/bu); notebook uses the weekly (Friday) close', None, 0]
short = e.grain_id.map(news.content.fillna('').str.len()).le(300)
e[short][['row', 'var', 'grain_id']].to_csv(HERE / 'short_rows.csv', index=False)
e = e[~short]


def meaning(c):
    m = man.loc[c]
    if m.basis == 'publication': return '날짜 = 실제 발표일'
    if m.f == 'D': return '날짜 = 거래일(관측일)'
    if m.f == 'W': return f'날짜 = 집계 기준 주의 마지막 날. 발표는 그 {int(m.lag)}주 뒤(notebook은 발표 주에 반영)'
    return f'날짜 = 기준기간({m.f}) 시작일 또는 연도. 실제 발표일 아님(notebook은 기준기간 말에 반영)'


def window(c, t):
    s, f = V.get(c), man.f.get(c)
    if s is None: return []
    if c.endswith('__release_actual'): w = s[(s.index > t - pd.Timedelta(days=35)) & (s.index <= t + pd.Timedelta(days=14))]
    elif f == 'D': w = s[(s.index > t - pd.Timedelta(days=14)) & (s.index <= t)]
    elif f == 'W': w = s[(s.index > t - pd.Timedelta(days=29)) & (s.index <= t)]
    else: w = s[(s.index > t - pd.DateOffset(months=16)) & (s.index <= t + pd.DateOffset(months=2))]
    return [[d.strftime('%Y-%m-%d'), round(float(x), 4)] for d, x in w.items()]


def r4(x): return None if pd.isna(x) else round(float(x), 4)


PROMPT = (HERE / 'prompt.md').read_text()
cands = {c: man.d.get(c, '') for c in exog}
e = e.sort_values(['var', 'date', 'row'])
k = 0
for var, g in e.groupby('var'):
    x, unit, lvl, rel = NB[var]
    rows = list(g.itertuples())
    for i in range(0, len(rows), CHUNK):
        items, arts = [], {}
        for r in rows[i:i + CHUNK]:
            t = r.date; j = raw.index.get_loc(t)
            items.append({'row': int(r.row), '주_t(일요일)': t.strftime('%Y-%m-%d'), '주 구간': f'{(t - pd.Timedelta(days=6)).date()} ~ {t.date()}',
                          '옥수수_주간등락률(%)': r4(r.ret), '요인': r.요인, 'col_name': var, '작용': r.작용, 'grain_id': r.grain_id,
                          'notebook': {'value_t': r4(lvl.iloc[j]), 'value_prev_week': r4(lvl.iloc[j - 1]),
                                       'released_this_week': t in rel,
                                       'x': r4(x.iloc[j]), 'x_unit': unit},
                          'data': {var: window(var, t)}})
            n = news.loc[r.grain_id]
            arts[r.grain_id] = {'date_publish': str(n.date_publish), 'title': n.title, 'content': (n.content or '')[:8000]}
        body = {'variable': var, 'variable_desc': man.d.get(var, ''), 'dt_meaning': meaning(var), 'candidates': cands,
                'rows': items, 'articles': arts}
        (HERE / 'batches' / f'b{k:03d}.txt').write_text(PROMPT + '\n\n```json\n' + json.dumps(body, ensure_ascii=False, indent=1) + '\n```\n')
        k += 1
print(f'{len(e)} rows, {k} batches, short {int(short.sum())}')
