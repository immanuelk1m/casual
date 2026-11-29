"""4차 판정 + 5차 remap/refac/judge → 행별 처리표. usage: python make_actions.py <repo root> <out.csv>
action: delete | set_D (new col, '' = 비움) | set_C (new 요인) | keep"""
import json, glob, sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent; ROOT = Path(sys.argv[1])
FAS = 'Com_USDA_FAS_Export_Sales_Weekly_Historical_Data_CORN_Unmilled_401_Weekly_Net_Sales'; TW = FAS + '__release_actual'
DOL = 'fed_h10_nominal_broad_dollar_index_daily'
a = pd.read_excel(ROOT / 'db/answer.xlsx', sheet_name='옥수수'); a['row'] = a.index + 2
a['sgn'] = a['등락률(%)'].map(lambda x: '상승' if x > 0 else '하락' if x < 0 else '0')
v = pd.read_csv(ROOT / 'docs/issue_corn_round4_verdict.csv').drop(columns=['grain_id', 'col_name', '주']).set_index('row')
load = lambda job: pd.DataFrame([r for o in glob.glob(str(HERE / job / 'out/*.json')) for r in json.load(open(o))['results']]).drop_duplicates('row').set_index('row')
rm, rf, jd = load('remap'), load('refac'), load('judge')
rm['target_col'] = rm.target_col.replace({'Com_Investing_ICE_U_S_Dollar_Index_DXY_Daily_Change_Percent': DOL, FAS: TW})
ov = pd.read_csv(HERE / 'judge/override.csv').set_index('row').col
assert set(ov.index) == set(jd.index), 'judge rows missing'

out = []
for r in a.itertuples():
    row, col = r.row, (r.col_name.strip() if isinstance(r.col_name, str) else '')
    def add(action, new='', why=''): out.append({'row': row, 'grain_id': r.grain_id, '주': str(r.주)[:10], '요인': r.요인, 'col_name': col,
                                                 '작용': r.작용, 'action': action, 'new_value': new, 'why': why})
    p = v.loc[row] if row in v.index else None
    if r.작용 != r.sgn:
        add('delete', why='작용≠등락률 부호(2차 뒤집은 행): 부호로 되돌리면 요인이 가격 방향과 반대'); continue
    if p is None: continue  # not an edge row
    if p.act_logic == 'no':
        add('delete', why=f'4차 act_logic=no: {p.note}'); continue
    if row in jd.index:  # judged on new col (remap target or FAS release-dated twin)
        j, new = jd.loc[row], ov[row]
        if new == 'Com_Barchart_Cash_National_Soybean_Index' and j.verdict == '오매핑' and j.better_col == '':
            # user-chosen proxy for CBOT soybean futures: partial only because it is cash, so decide by data direction
            j = j.copy(); j['verdict'] = {'yes': 'OK', 'no': '데이터불일치'}.get(j.data_match, '오매핑')
        if j.verdict in ('시점불일치', '데이터불일치') or j.act_logic == 'no':
            add('delete', why=f'5차 {new} 기준 {j.verdict}/act_logic={j.act_logic}: {j.note}')
        elif j.verdict == '오매핑':
            add('set_D', '', f'5차 {new} 기준 오매핑: {j.note}')
        else:
            add('set_D', new, f'5차 {new} 기준 {j.verdict}: {j.note}') if new != col else None
        continue
    if row in rm.index and rm.loc[row, 'target_col'] == '':
        add('set_D', '', f'5차 remap 맞는 열 없음: {rm.loc[row, "reason"]}'); continue
    if row in rf.index:
        f = rf.loc[row]
        if f.dir_vs_act == 'opposite':
            add('delete', why=f'새 문구 "{f.new_factor}"가 작용과 반대(구리 12차)')
        elif f.new_factor.strip() != str(r.요인).strip():
            add('set_C', f.new_factor.strip(), f'4차 요인문구오류: {f.reason}')
        continue
    if p.verdict in ('시점불일치', '데이터불일치'):
        add('delete', why=f'4차 {p.verdict}({p.timing}): {p.note}'); continue
    if col == FAS:  # 판단불가·OK 남은 FAS 행도 공개일 계열로 통일
        add('set_D', TW, 'FAS 순판매 → 실제 공개일 계열로 통일')
t = pd.DataFrame(out)
t.to_csv(sys.argv[2], index=False)
print(t.action.value_counts().to_string())
print('set_D targets:'); print(t[t.action == 'set_D'].new_value.replace('', '(비움)').value_counts().head(12).to_string())
