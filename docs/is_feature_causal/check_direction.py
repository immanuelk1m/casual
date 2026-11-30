# /// script
# dependencies = ["pandas", "pyarrow", "openpyxl", "matplotlib", "scipy", "ipython", "psycopg[binary]"]
# ///
"""Answer sheet vs time series: price columns and 요인-wording direction for every notebook edge row.

Each (variable, 요인) pair gets a text-only expected direction from direction_semantics.csv
(expect = 1/-1/0 or empty, basis = x | surprise | prev | actual | yoy | level50). The observed value per basis:
  x        notebook scatter x of that edge (same week)
  surprise consensus surprise of the latest release (actual - forecast; SURPRISE_PAIR for substitutes)
  prev     latest release minus the release before it
  actual   latest released value
  yoy      value at week t minus 52 weeks earlier
  level50  latest released value minus 50 (PMI)
A row agrees when sign(observed) == expect (expect 0: observed == 0). 100% = every edge row agrees.
x for series without an `__is_release` flag uses the weeks with a DB observation as releases (an unchanged
release gives x = 0, not the previous change); a daily series with no observation in week t has no data.
Rows whose col_name is a parquet column outside the edge set (consensus, flag) fail as '간선 아닌 열'.

Run from the repo root: uv run docs/is_feature_causal/check_direction.py copper [--book X.xlsx] [--out rows.csv]
"""
import argparse, json, os, re, warnings
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psycopg

warnings.filterwarnings('ignore')
HERE = Path(__file__).parent
SEMANTICS = HERE / 'direction_semantics.csv'
# surprise comparators where the answer variable has no own consensus: (actual, forecast) of the same indicator
SURPRISE_PAIR = {
    'Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons__release_actual': 'Com_Econ_US_nonfarm_payrolls',
    'Com_BLS_PPI_Final_Demand_MoM_Pct__release_actual': 'Com_Econ_US_ppi_yoy',  # no MoM consensus exists
    'Com_Econ_CN_pmi_mfg__release_actual': 'Com_Econ_CN_pmi_mfg',
    'Com_Econ_US_ism_manufacturing_pmi_official__release_actual': 'Com_Econ_US_ism_pmi',
}


def run_notebook(key, book):
    """Execute the commodity notebook's code cells and return its globals (raw, answer, points, ...)."""
    plt.show = lambda *a, **k: None
    nb = json.loads((HERE / f'{key}.ipynb').read_text())
    g = {}
    for c in nb['cells']:
        if c['cell_type'] != 'code': continue
        src = ''.join(c['source']).replace('from IPython.display import display', 'display = lambda *a, **k: None')
        if book: src = src.replace("ROOT/'db/answer.xlsx'", repr(str(Path(book).resolve())))
        exec(src, g)
        plt.close('all')
    return g


def surprise_series(var, raw):
    """Weekly consensus surprise (actual - forecast) on release weeks, from the parquet or the DB."""
    base = SURPRISE_PAIR.get(var, var.removesuffix('__release_actual'))
    fc = f'{base}__release_forecast'
    if fc in raw and f'{base}__release_actual__is_release' in raw:
        rel = raw[f'{base}__release_actual__is_release'].eq(1)
        return (raw[f'{base}__release_actual'] - raw[fc])[rel].dropna()
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        v = pd.read_sql('select col_name, dt, value from value where col_name = any(%s)', con,
                        params=([f'{base}__release_actual', fc],), parse_dates=['dt'])
    if v.col_name.nunique() < 2: return pd.Series(dtype=float)
    v['wk'] = v.dt + pd.to_timedelta((6 - v.dt.dt.dayofweek) % 7, unit='D')
    w = v.pivot_table(index='wk', columns='col_name', values='value', aggfunc='last')
    return (w[f'{base}__release_actual'] - w[fc]).dropna()


def db_release_weeks(cols):
    """{col: (weeks with a DB observation, is_daily)} by the builders' week mapping; reference-period M/Q/A rows skipped."""
    with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
        m = pd.read_sql("select col_name, update_freq f, frequency_detail->>'dt_basis' = 'publication' pub, "
                        "coalesce(weekly_lag_nominal, 0) lag from value_manifest where col_name = any(%s)",
                        con, params=(cols,)).set_index('col_name')
        m = m[m.pub.fillna(False) | ~m.f.isin(['M', 'Q', 'A'])]
        v = pd.read_sql('select col_name, dt from value where col_name = any(%s)', con, params=(list(m.index),), parse_dates=['dt'])
    lag = v.col_name.map(m.lag.where(m.f.eq('W') & ~m.pub.fillna(False), 0)).astype(int)
    v['wk'] = v.dt + pd.to_timedelta((6 - v.dt.dt.dayofweek) % 7 + 7 * lag, unit='D')
    return {c: (pd.DatetimeIndex(w.wk.unique()), m.at[c, 'f'] == 'D') for c, w in v.groupby('col_name')}


def at(s, dates):
    """Latest value of s on or before each date."""
    s = s.sort_index()
    s = s[~s.index.duplicated(keep='last')]
    return s.reindex(s.index.union(dates.unique())).ffill().reindex(dates).to_numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('key'); ap.add_argument('--book'); ap.add_argument('--out')
    a = ap.parse_args()
    g = run_notebook(a.key, a.book)
    raw, ans, tab = g['raw'], g['answer'], g['SHEET']
    ret = raw[g['RETURN_COL']]
    # price side
    rc = next(c for c in ans.columns if '등락' in c)
    p = ans[['date', rc]].dropna()
    pv = pd.to_numeric(p[rc]).to_numpy()
    pv = pv * 100 if np.nanmax(np.abs(pv)) < 1 else pv  # sheet stores a fraction
    price_bad = int((np.abs(pv - ret.reindex(p.date).to_numpy()) > 0.01).sum())
    s = np.sign(ret.reindex(ans.date).to_numpy())
    sign_bad = int((((ans.작용 == '상승') & (s <= 0)) | ((ans.작용 == '하락') & (s >= 0))).sum())
    week_bad = int(((ans.date.dt.dayofweek != 6) | ~ans.date.isin(raw.index)).sum())
    # wording side
    sem = pd.read_csv(SEMANTICS)
    sem = sem[sem.tab == tab].drop(columns=['tab', 'n'], errors='ignore')
    e = ans[ans.variable.isin(raw.columns)].copy()
    e['row'] = e.index + 2
    e = e.merge(sem, on=['variable', '요인'], how='left', indicator=True)
    e['obs'] = np.nan
    xv = e.variable[e.basis.eq('x') & e.variable.isin(g['exog'])].unique()
    weeks = db_release_weeks([v for v in xv if f'{v}__is_release' not in raw and v not in g.get('RELEASE_TWIN', {})])
    notebook_rs = g['release_series']
    g['release_series'] = lambda v: ((lambda s: (s[s.index.isin(weeks[v][0])], True))(raw[v].dropna())
                                     if v in weeks else notebook_rs(v))
    for (v, b), q in e[e.expect.notna() & e.variable.isin(g['exog'])].groupby(['variable', 'basis']):
        d = pd.DatetimeIndex(q.date)
        if b == 'x':
            obs = at(g['release_change'](v)[0], d).copy()
            if v in weeks and weeks[v][1]:
                obs[~d.isin(weeks[v][0])] = np.nan  # daily series: no data in week t
        elif b == 'surprise':
            obs = at(surprise_series(v, raw), d)
        elif b in ('prev', 'actual', 'level50'):
            rs, _ = g['release_series'](v)
            obs = at(rs.diff() if b == 'prev' else rs - (50 if b == 'level50' else 0), d)
        elif b == 'yoy':
            obs = raw[v].reindex(d).to_numpy() - raw[v].reindex(d - pd.Timedelta(weeks=52)).to_numpy()
        e.loc[q.index, 'obs'] = obs
    sign = np.sign(e.obs)
    e['status'] = np.select(
        [~e.variable.isin(g['exog']), e._merge == 'left_only', e.expect.isna(), e.obs.isna(), sign == e.expect],
        ['간선 아닌 열', '의미표 누락', '방향 없음', '데이터 없음', '일치'], '불일치')
    n = len(e); ok = int((e.status == '일치').sum())
    print(f'## {a.key} ({tab}) answer rows {len(ans)} · 등락률 불일치 {price_bad} · 작용 부호 불일치 {sign_bad} · 주 이상 {week_bad}')
    print(f'   간선 행 {n} · 일치 {ok} ({ok / max(n, 1):.2%}) · ' + ' · '.join(f'{k} {v}' for k, v in e.status.value_counts().items() if k != '일치'))
    if a.out:
        e.drop(columns='_merge').to_csv(a.out, index=False)


if __name__ == '__main__':
    main()
