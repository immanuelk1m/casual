"""4차 판정표 → remap(세계은행 + 오매핑) / refac(요인문구오류) 배치. usage: python build_remap_refac.py <repo root>"""
import json, sys, warnings
from pathlib import Path
import pandas as pd, psycopg
warnings.filterwarnings('ignore')

HERE = Path(__file__).parent
ROOT = Path(sys.argv[1])
CHUNK = 30
a = pd.read_excel(ROOT / 'db/answer.xlsx', sheet_name='옥수수'); a['row'] = a.index + 2
v = pd.read_csv(ROOT / 'docs/issue_corn_round4_verdict.csv').drop(columns=['grain_id']).merge(a[['row', '요인', '작용', '등락률(%)', 'grain_id']], on='row', suffixes=('', '_s')).rename(columns={'등락률(%)': 'ret'})
sgn = v['ret'].map(lambda x: '상승' if x > 0 else '하락')
skip = (v.작용 != sgn) | (v.act_logic == 'no')  # rule 1·4: deleted anyway
wb = v.col_name.str.contains('WorldBank_CMO')
remap = v[~skip & (wb | (v.verdict == '오매핑')) & (v.verdict != '판단불가')]
refac = v[~skip & ~wb & (v.verdict == '요인문구오류')]
with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    news = pd.read_sql("select grain_id, date_publish, title, content from raw.news where grain_id = any(%s)", con,
                       params=(list(set(remap.grain_id) | set(refac.grain_id)),)).set_index('grain_id')
raw = pd.read_parquet(ROOT / 'db/corn.parquet')
PRI = [c for c in raw.columns if c not in ('dt', 'corn_front', 'corn_front_pct')] + [
    'wheat_front (CBOT SRW 밀 근월물 주간 종가)', 'Com_Barchart_Cash_National_Soybean_Index (Barchart 대두 전국 현물 지수, 일간)',
    'Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_CORN_Unmilled_401_Weekly_Net_Sales__release_actual (FAS 주간 순판매, 실제 공개일 기준)']


def art(g):
    n = news.loc[g]; return {'date_publish': str(n.date_publish), 'title': n.title, 'content': (n.content or '')[:6000]}


def write(job, df, rowf, extra):
    p = (HERE / job / 'prompt.md').read_text(); k = 0
    for i in range(0, len(df), CHUNK):
        g = df.iloc[i:i + CHUNK]
        body = {**extra, 'rows': [rowf(r) for r in g.itertuples()], 'articles': {x: art(x) for x in g.grain_id.unique()}}
        (HERE / job / 'batches' / f'r{k:03d}.txt').write_text(p + '\n\n```json\n' + json.dumps(body, ensure_ascii=False, indent=1) + '\n```\n'); k += 1
    print(job, len(df), 'rows', k, 'batches')


write('remap', remap.sort_values(['col_name', '주']), lambda r: {
    'row': int(r.row), '주': r.주, '요인': r.요인, 'col_name': r.col_name, '작용': r.작용, 'grain_id': r.grain_id,
    'prev_verdict': r.verdict, 'prev_better_col': '' if pd.isna(r.better_col) else r.better_col, 'prev_note': r.note}, {'priority_candidates': PRI})
write('refac', refac.sort_values(['col_name', '주']), lambda r: {
    'row': int(r.row), '주': r.주, '요인': r.요인, 'col_name': r.col_name, '작용': r.작용, '옥수수_주간등락률(%)': round(float(r.ret), 3),
    'grain_id': r.grain_id, 'prev_claim': r.news_claim, 'prev_evidence': r.data_evidence, 'prev_note': r.note}, {})
print('skipped (flip/act_logic=no):', int(skip.sum()))
