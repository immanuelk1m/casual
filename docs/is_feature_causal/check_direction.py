# /// script
# dependencies = ["pandas", "pyarrow", "openpyxl", "matplotlib", "scipy", "ipython", "psycopg[binary]"]
# ///
"""Answer sheet vs time series: price columns and 요인-wording direction for every notebook edge row.

Each (variable, 요인) pair gets a text-only expected direction from direction_semantics.csv
(expect = 1/-1/0 or empty, basis = x | surprise | prev | actual | yoy | level50). The observed value per basis:
  x        notebook scatter x of that edge (same week)
  surprise consensus surprise of the latest release (actual - forecast of that same release; SURPRISE_PAIR for substitutes)
  prev     latest release minus the release before it
  actual   latest released value
  yoy      value at week t minus 52 weeks earlier
  level50  latest released value minus 50 (PMI)
Release weeks come from the parquet `<col>__is_release` flags (a DB observation fell in week t), so an unchanged
release gives a change of 0. The latest release may be at most one publication cycle old (LIMIT_DAYS by the
manifest update_freq; D and W must be in week t); older, or a release without a consensus, is '데이터 없음'.
A row agrees when sign(observed) == expect (expect 0: observed == 0). 100% = every edge row agrees.
Rows whose col_name is a parquet column outside the edge set (consensus, flag) fail as '간선 아닌 열'.

Run from the repo root: uv run docs/is_feature_causal/check_direction.py copper [--book X.xlsx] [--out rows.csv]
"""
import argparse, json, warnings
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
DSN = "host=/tmp port=5432 user=sonet dbname=commodity"
# surprise comparators where the answer variable has no own consensus: (actual, forecast) of the same indicator
SURPRISE_PAIR = {
    'Com_BLS_CES_Total_Nonfarm_Employment_Monthly_Change_Persons__release_actual': 'Com_Econ_US_nonfarm_payrolls',
    'Com_Econ_CN_pmi_mfg__release_actual': 'Com_Econ_CN_pmi_mfg',
    'Com_Econ_US_ism_manufacturing_pmi_official__release_actual': 'Com_Econ_US_ism_pmi',
}
# oldest release a row may lean on, by value_manifest.update_freq (one publication cycle)
LIMIT_DAYS = {'D': 0, 'W': 0, '10D': 10, '4W': 28, 'M': 35, 'Q': 100, 'SA': 190, 'A': 370, 'EVENT': 60, 'IRREGULAR': 60}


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


def surprise_series(var):
    """Consensus surprise (actual - forecast) per release week from the DB; NaN where that release has no forecast."""
    base = SURPRISE_PAIR.get(var, var.removesuffix('__release_actual'))
    act, fc = f'{base}__release_actual', f'{base}__release_forecast'
    with psycopg.connect(DSN) as con:
        v = pd.read_sql('select col_name, dt, value from value where col_name = any(%s)', con,
                        params=([act, fc],), parse_dates=['dt'])
    v['wk'] = v.dt + pd.to_timedelta((6 - v.dt.dt.dayofweek) % 7, unit='D')
    w = v.pivot_table(index='wk', columns='col_name', values='value', aggfunc='last').reindex(columns=[act, fc])
    return (w[act] - w[fc])[w[act].notna()]


def last_release(weeks, dates):
    """Latest release week on or before each date (NaT before the first release)."""
    weeks = pd.DatetimeIndex(sorted(set(weeks)))
    if weeks.empty: return pd.DatetimeIndex([pd.NaT] * len(dates))
    i = weeks.searchsorted(dates, side='right') - 1
    return weeks[np.clip(i, 0, None)].where(i >= 0)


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
    r = ret.reindex(p.date).to_numpy()
    price_bad = int((np.isnan(r) | (np.abs(pv - r) > 0.01)).sum())
    s = np.sign(ret.reindex(ans.date).to_numpy())
    sign_bad = int((ans.작용.isin(['상승', '하락']) & np.isnan(s)).sum()
                   + (((ans.작용 == '상승') & (s <= 0)) | ((ans.작용 == '하락') & (s >= 0))).sum())
    week_bad = int(((ans.date.dt.dayofweek != 6) | ~ans.date.isin(raw.index)).sum())
    # wording side
    sem = pd.read_csv(SEMANTICS)
    sem = sem[sem.tab == tab].drop(columns=['tab', 'n'], errors='ignore')
    e = ans[ans.variable.isin(raw.columns)].copy()
    e['row'] = e.index + 2
    e = e.merge(sem, on=['variable', '요인'], how='left', indicator=True)
    e['obs'] = np.nan; e['release_week'] = pd.NaT; e['age_days'] = np.nan
    xmap = g['points'].drop_duplicates(['date', 'variable']).set_index(['date', 'variable']).x
    with psycopg.connect(DSN) as con:
        freq = pd.read_sql('select col_name, update_freq from value_manifest where col_name = any(%s)', con,
                           params=(list(g['exog']),)).set_index('col_name').update_freq
    for (v, b), q in e[e.expect.notna() & e.variable.isin(g['exog'])].groupby(['variable', 'basis']):
        d = pd.DatetimeIndex(q.date)
        if b == 'surprise':
            sp = surprise_series(v)
            lw = last_release(sp.index, d)
            obs = sp.reindex(lw).to_numpy()
        else:
            rs, _ = g['release_series'](v)
            lw = last_release(rs.index, d)
            if b == 'x':
                obs = xmap.reindex(list(zip(q.date, q.variable))).to_numpy()
            elif b == 'prev':
                obs = rs.diff().reindex(lw).to_numpy()
            elif b in ('actual', 'level50'):
                obs = (rs - (50 if b == 'level50' else 0)).reindex(lw).to_numpy()
            elif b == 'yoy':
                obs = raw[v].reindex(d).to_numpy() - raw[v].reindex(d - pd.Timedelta(weeks=52)).to_numpy()
        age = (d - lw).days.to_numpy(dtype=float)
        obs = np.where(np.isnan(age) | (age > LIMIT_DAYS.get(freq.get(v), 0)), np.nan, obs.astype(float))
        e.loc[q.index, 'obs'] = obs
        e.loc[q.index, 'release_week'] = lw
        e.loc[q.index, 'age_days'] = age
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
