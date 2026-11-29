"""out/*.json → verdict_all.csv + 요약. usage: python merge.py <repo root>"""
import json, re, sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
ROOT = Path(sys.argv[1])
want, got = {}, []
for b in sorted((HERE / 'batches').glob('b*.txt')):
    t = b.read_text(); j = json.loads(t.split('```json\n', 1)[1].rsplit('```', 1)[0])
    want[b.stem] = {r['row']: (r['col_name'], r['주_t(일요일)'], r['notebook']['released_this_week']) for r in j['rows']}
    o = HERE / 'out' / f'{b.stem}.json'
    if o.exists() and o.stat().st_size:
        for r in json.loads(o.read_text())['results']:
            if r['row'] in want[b.stem]: got.append({**r, 'batch': b.stem})
v = pd.DataFrame(got).drop_duplicates('row')
exp = {r: m for d in want.values() for r, m in d.items()}
missing = sorted(set(exp) - set(v.row))
missing_batches = sorted({b for b, d in want.items() for r in d if r in missing})
v['col_name'] = v.row.map(lambda r: exp[r][0]); v['주'] = v.row.map(lambda r: exp[r][1]); v['released_this_week'] = v.row.map(lambda r: exp[r][2])
v = pd.concat([v, pd.read_csv(HERE / 'short_rows.csv').rename(columns={'var': 'col_name'}).assign(verdict='판단불가', note='본문 300자 이하')])
v.sort_values('row').to_csv(HERE / 'verdict_all.csv', index=False)
print(f'judged {len(got)} / {len(exp)}; missing rows {len(missing)} in batches {missing_batches}')
print(v.verdict.value_counts().to_string())
print('\n== data_match (판정 행)'); print(v.data_match.value_counts().to_string())
print('\n== timing'); print(v.timing.value_counts().to_string())
print('\n== act_logic'); print(v.act_logic.value_counts().to_string())
t = v[v.verdict.notna()].pivot_table(index='col_name', columns='verdict', values='row', aggfunc='count', fill_value=0)
t['n'] = t.sum(axis=1); t['OK%'] = (100 * t.get('OK', 0) / t.n).round(0)
t.index = [re.sub(r'^(Com_|Oil_)', '', c)[:55] for c in t.index]
print('\n== 변수별'); print(t.sort_values('n', ascending=False).to_string())
