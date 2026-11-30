"""out/*.json → release_dates_monthly.csv + 검증 요약. usage: python merge.py <out.csv>"""
import json, re, sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
cols = json.load(open(HERE / 'job_cols.json'))
IN_MONTH = {'philly', 'empire', 'umich', 'cb_consumer', 'boe_mpc'}  # released within the reference month
rows, summary = [], []
for jid, cs in cols.items():
    o = HERE / 'out' / f'{jid}.json'
    t = HERE / 'jobs' / f'{jid}.txt'
    body = json.loads(re.search(r'```json\n(.*)\n```', t.read_text(), re.S).group(1))
    refs = [r[0] for r in body['refs']]; hints = {h[0] for h in body['hints']}
    if not o.exists() or not o.stat().st_size:
        summary.append((jid, len(refs), 0, 0, 0, 0, '', 'NO OUTPUT')); continue
    rel = pd.DataFrame(json.load(open(o))['releases']).drop_duplicates('ref_dt', keep='last')
    rel = rel[rel.ref_dt.isin(refs)].copy()
    if jid == 'epu_global':  # no publisher release date: ALFRED first-vintage date is an upper bound (never look-ahead)
        alf = rel.evidence_url.str.extract(r'rd=(\d{4}-\d{2}-\d{2})')[0]
        m = rel.release_dt.eq('') & alf.notna()
        rel.loc[m, 'release_dt'] = alf[m]; rel.loc[m, 'tier'] = 'data_vendor'
        rel.loc[m, 'note'] = 'ALFRED 최초 수록일(공개일 상한). ' + rel.loc[m, 'note']
    ok = rel[rel.release_dt.str.match(r'^\d{4}-\d{2}-\d{2}$')].copy()
    ok['ref'] = pd.to_datetime(ok.ref_dt); ok['rel'] = pd.to_datetime(ok.release_dt)
    pe = ok.ref + pd.offsets.MonthEnd(0); ms = ok.ref.dt.to_period('M').dt.start_time  # ref month end / start (Q/A refs: checked loosely)
    bad_order = ok[(ok.rel < ms) if jid in IN_MONTH or jid.startswith(('wgc', 'nass', 'bea_gdp')) else (ok.rel <= pe)]
    if jid in IN_MONTH: bad_order = pd.concat([bad_order, ok[ok.rel > pe + pd.Timedelta(days=7)]])
    wk = ok[ok.rel.dt.day_of_week >= 5]
    hint_match = f'{ok.release_dt.isin(hints).mean():.0%}' if hints else ''
    summary.append((jid, len(refs), len(ok), len(refs) - len(ok), len(bad_order), len(wk), hint_match, ''))
    for c in cs:
        for r in rel.itertuples():
            rows.append({'col_name': c, 'ref_dt': r.ref_dt, 'release_dt': r.release_dt, 'evidence_url': r.evidence_url,
                         'tier': r.tier, 'note': r.note, 'job': jid,
                         'flag': ('order' if r.ref_dt in set(bad_order.ref_dt) else '') + ('weekend' if r.ref_dt in set(wk.ref_dt) else '')})
s = pd.DataFrame(summary, columns=['job', 'refs', 'dated', 'missing', 'bad_order', 'weekend', 'hint_match', 'status'])
print(s.to_string(index=False))
out = pd.DataFrame(rows); out.to_csv(sys.argv[1], index=False)
print('rows', len(out), 'flagged', int((out.flag != '').sum()))
