"""답지 간선 행 → codex 판정 배치 (구리·옥수수·금 공용).
usage: python build.py <repo root> <commodity> <targets.csv: row,col[,ctx]>  → batches/<commodity>_b###.txt
  col = 판정 기준 열(parquet 열), ctx = ';'로 구분한 참고 계열(DB col_name)"""
import json, sys, warnings
from pathlib import Path
import pandas as pd, psycopg
warnings.filterwarnings('ignore')

HERE = Path(__file__).parent
ROOT, COM, TGT = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
SHEET = {'copper': '구리', 'corn': '옥수수', 'gold': '금'}[COM]
LOGIC = {'copper': '중국 수요·제조업 개선 → 상승, 달러 강세 → 하락, 공급 차질·재고 감소 → 상승, 금리 인상 기대 → 하락',
         'corn': '수출 판매 증가 → 상승, 기말재고 증가 → 하락, 달러 강세 → 하락, 유가 상승 → 상승, 작황 양호 → 하락',
         'gold': '미국 지표 호조(고용·물가·경기 서프라이즈 상회) → 금리 인상 기대 → 하락, 지표 부진 → 상승, 달러 강세 → 하락, 지정학·정책 불확실성 확대 → 상승, 중앙은행 매입 → 상승'}[COM]
CHUNK = 30
raw = pd.read_parquet(ROOT / f'db/{COM}.parquet').set_index('dt'); raw.index = pd.to_datetime(raw.index)
PRICE, RET = f'{COM}_front', f'{COM}_front_pct'
exog = [c for c in raw.columns if c not in (PRICE, RET) and not c.endswith('__is_release')]
a = pd.read_excel(ROOT / 'db/answer.xlsx', sheet_name=SHEET); a['row'] = a.index + 2
tg = pd.read_csv(TGT, keep_default_na=False).set_index('row')
a = a[a.row.isin(tg.index)].copy(); a['var'] = a.row.map(tg.col); a['ctx'] = a.row.map(tg.get('ctx', pd.Series(dtype=str))).fillna('')
a['date'] = pd.to_datetime(a['주'])
missing = a[~a['var'].isin(exog)]
assert missing.empty, f'not in parquet: {missing["var"].unique()}'
a['ret'] = raw[RET].reindex(a.date).to_numpy()

NB = {}
for v in set(a['var']):
    s = raw[v].dropna(); rel = s[s.ne(s.shift())]
    x, unit = ((100 * rel.pct_change(fill_method=None), '%') if (s > 0).all() else (rel.diff(), 'Δ'))
    isrel = raw[v + '__is_release'].astype(bool) if v + '__is_release' in raw else raw.index.isin(rel.index)
    NB[v] = (x.reindex(x.index.union(raw.index)).ffill().reindex(raw.index), unit, raw[v], pd.Series(isrel, index=raw.index))

cols = sorted(set(a['var']) | {c for s in a.ctx for c in s.split(';') if c})
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    news = pd.read_sql("select grain_id, date_publish, title, content from raw.news where grain_id = any(%s)",
                       con, params=(list(a.grain_id.unique()),)).set_index('grain_id')
    man = pd.read_sql("select col_name, update_freq f, coalesce(name_en, name) d, frequency_detail->>'dt_basis' basis, "
                      "coalesce(weekly_lag_nominal,0) lag from value_manifest where col_name = any(%s)", con, params=(cols,)).set_index('col_name')
    vals = pd.read_sql("select col_name, dt, value from value where col_name = any(%s) and dt >= '2018-06-01' order by dt",
                       con, params=(cols,), parse_dates=['dt'])
V = {c: g.set_index('dt').value for c, g in vals.groupby('col_name')}


def meaning(c):
    m = man.loc[c]
    if m.basis == 'publication': return '날짜 = 실제 (최초) 공개일'
    if m.f == 'D': return '날짜 = 거래일(관측일)'
    if m.f == 'W': return f'날짜 = 집계 기준 주의 마지막 날. 발표는 {int(m.lag)}주 뒤'
    return f'날짜 = 기준기간({m.f}) 시작일 또는 연도. 실제 발표일 아님'


def window(c, t):
    s, f = V.get(c), man.f.get(c)
    if s is None: return []
    if man.basis.get(c) == 'publication': w = s[(s.index > t - pd.Timedelta(days=100)) & (s.index <= t + pd.Timedelta(days=35))]
    elif f == 'D': w = s[(s.index > t - pd.Timedelta(days=14)) & (s.index <= t)]
    elif f == 'W': w = s[(s.index > t - pd.Timedelta(days=29)) & (s.index <= t)]
    else: w = s[(s.index > t - pd.DateOffset(months=16)) & (s.index <= t + pd.DateOffset(months=2))]
    return [[d.strftime('%Y-%m-%d'), round(float(x), 4)] for d, x in w.items()]


r4 = lambda x: None if pd.isna(x) else round(float(x), 4)
PROMPT = (HERE / 'prompt.md').read_text().replace('{item}', SHEET).replace('{logic}', LOGIC)
cands = {c: man.d.get(c, '') for c in exog if c in man.index}
(HERE / 'batches').mkdir(exist_ok=True)
k = 0
for var, g in a.sort_values(['var', 'date', 'row']).groupby('var'):
    x, unit, lvl, isrel = NB[var]; rows = list(g.itertuples())
    for i in range(0, len(rows), CHUNK):
        items, arts = [], {}
        for r in rows[i:i + CHUNK]:
            t = r.date; j = raw.index.get_loc(t)
            ctx = [c for c in r.ctx.split(';') if c]
            items.append({'row': int(r.row), '주_t(일요일)': t.strftime('%Y-%m-%d'), '주 구간': f'{(t - pd.Timedelta(days=6)).date()} ~ {t.date()}',
                          f'{SHEET}_주간등락률(%)': r4(r.ret), '요인': r.요인, 'col_name': var, '작용': r.작용, 'grain_id': r.grain_id,
                          'notebook': {'value_t': r4(lvl.iloc[j]), 'value_prev_week': r4(lvl.iloc[j - 1]),
                                       'released_this_week': bool(isrel.iloc[j]), 'x': r4(x.iloc[j]), 'x_unit': unit},
                          'data': {c: window(c, t) for c in dict.fromkeys([var, *ctx]) if c in man.index},
                          'data_meaning': {c: meaning(c) for c in dict.fromkeys([var, *ctx]) if c in man.index}})
            n = news.loc[r.grain_id] if r.grain_id in news.index else None
            arts[r.grain_id] = {'date_publish': str(n.date_publish), 'title': n.title, 'content': (n.content or '')[:8000]} if n is not None else {'content': ''}
        body = {'variable': var, 'variable_desc': man.d.get(var, ''), 'candidates': cands, 'rows': items, 'articles': arts}
        (HERE / 'batches' / f'{COM}_b{k:03d}.txt').write_text(PROMPT + '\n\n```json\n' + json.dumps(body, ensure_ascii=False, indent=1) + '\n```\n')
        k += 1
print(f'{COM}: {len(a)} rows, {k} batches')
