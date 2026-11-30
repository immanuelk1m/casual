"""후속 조사 결과를 DB에 반영하고 docs/release_dates_monthly.csv에 근거를 추가한다."""
import json, re, warnings
from pathlib import Path
import pandas as pd, psycopg
warnings.filterwarnings('ignore')
HERE = Path(__file__).parent; ROOT = Path('/Users/sonet/Desktop/casual')
L = lambda j: pd.DataFrame(json.load(open(HERE / 'out' / f'{j}.json'))['releases']).drop_duplicates('ref_dt', keep='last')
OK = lambda s: s.str.match(r'^\d{4}-\d{2}-\d{2}$')
TWIN_SQL = """insert into value_manifest (col_name, name, source, unit, currency, data_start, update_freq, source_name_ko, name_en, frequency_detail, metadata_json, target, code, importance)
  select col_name||'__release_actual', name||' (발표일 기준 실제치)', source, unit, currency, data_start, 'EVENT', source_name_ko, coalesce(name_en,name)||' (release-dated actual)',
  jsonb_build_object('note', %s::text, 'field','actual','dt_basis','publication','date_anchor','publication_date','base_col_name',col_name,
    'release_evidence', jsonb_build_object('file','docs/release_dates_monthly.csv (casual repo)','researched','2026-11-29','method','codex exec + web search')),
  '{"storage_family": "non_derivative"}'::jsonb, target, code, importance from value_manifest where col_name=%s
  on conflict (col_name) do nothing"""
NOTE = 'One row per first publication of a reference period; dt = official first release date. value = currently stored base value (may be revised, not first print).'
evid = []


def twin_rows(con, col, rel, note=NOTE):
    """rel: ref_dt, release_dt (+tier, evidence_url, note) -> insert <col>__release_actual rows (value = base value at ref_dt)."""
    base = pd.read_sql("select dt::text ref_dt, value from value where col_name=%s", con, params=(col,))
    m = rel[OK(rel.release_dt)].drop(columns=['value'], errors='ignore').merge(base, on='ref_dt', how='inner').sort_values(['release_dt', 'ref_dt']).drop_duplicates('release_dt', keep='last')
    con.execute(TWIN_SQL, (note, col))
    have = {r[0] for r in con.execute("select dt::text from value where col_name=%s", (col + '__release_actual',))}
    new = m[~m.release_dt.isin(have)]
    with con.cursor() as cur:
        cur.executemany("insert into value (col_name, dt, value) values (%s,%s,%s)", [(col + '__release_actual', r.release_dt, float(r.value)) for r in new.itertuples()])
    for r in rel.itertuples():
        evid.append({'col_name': col, 'ref_dt': r.ref_dt, 'release_dt': r.release_dt, 'evidence_url': r.evidence_url, 'tier': r.tier, 'note': r.note, 'flag': ''})
    print(f'{col[:60]:60s} twin +{len(new)} (dated {int(OK(rel.release_dt).sum())}/{len(rel)})')


with psycopg.connect("host=/tmp port=5432 user=sonet dbname=commodity") as con:
    with con.transaction():
        # 1. Michigan preliminary: dt = release date already
        P = 'Econ_UMich_Consumer_Sentiment_Index_Preliminary_Release'
        u = L('umich_prelim'); u = u[OK(u.release_dt) & u.value.ne('')]
        have = {r[0] for r in con.execute("select dt::text from value where col_name=%s", (P,))}
        new = u[~u.release_dt.isin(have)]
        with con.cursor() as cur:
            cur.executemany("insert into value (col_name, dt, value) values (%s,%s,%s)", [(P, r.release_dt, float(r.value)) for r in new.itertuples()])
        con.execute("update value_manifest set frequency_detail = frequency_detail || %s::jsonb, updated_at=now() where col_name=%s",
                    (json.dumps({'dt_basis': 'publication', 'note': 'dt = preliminary release date; value = preliminary reading (backfilled 2026-11-29 from UMich releases, docs/release_dates_monthly.csv)'}), P))
        for r in u.itertuples(): evid.append({'col_name': P, 'ref_dt': r.ref_dt, 'release_dt': r.release_dt, 'evidence_url': r.evidence_url, 'tier': r.tier, 'note': f'prelim={r.value}. {r.note}', 'flag': ''})
        print(f'Michigan prelim +{len(new)} rows (had {len(have)})')
        # 2. Russia WGC quarterly: new quarter value + release dates
        W = 'Com_WGC_Central_Banks_Dashboard_Russia_Gold_Reserves_Tonnes'
        r = L('russia_wgc')
        for x in r[r.value.ne('')].itertuples():
            con.execute("insert into value (col_name, dt, value) values (%s,%s,%s) on conflict do nothing", (W, x.ref_dt, float(x.value)))
        twin_rows(con, W, r)
        # 3. CBR monthly physical gold (new base col) + twins
        C, CV = 'Com_CBR_Monthly_Gold_Reserves_USD_Mn', 'Com_CBR_Monthly_Gold_Reserves_Volume_Mn_Troy_Oz'
        con.execute("""insert into value_manifest (col_name, name, source, unit, currency, data_start, update_freq, source_name_ko, name_en, frequency_detail, metadata_json)
            select %s, '러시아 중앙은행 월말 금 보유 실물량', source, 'million troy ounces', null, data_start, 'M', source_name_ko,
                   'Bank of Russia month-end gold reserves in physical terms (million troy ounces)',
                   jsonb_build_object('note','dt = month end (reference). Values researched 2026-11-29 (codex web search; CBR international reserves structure), docs/release_dates_monthly.csv'),
                   '{"storage_family": "non_derivative"}'::jsonb from value_manifest where col_name=%s on conflict (col_name) do nothing""", (CV, C))
        cv = L('cbr_gold_volume'); cv = cv[cv.value.ne('')]
        with con.cursor() as cur:
            cur.executemany("insert into value (col_name, dt, value) values (%s,%s,%s) on conflict do nothing", [(CV, x.ref_dt, float(x.value)) for x in cv.itertuples()])
        print(f'CBR volume base {len(cv)} rows')
        twin_rows(con, CV, L('cbr_gold_volume'))
        twin_rows(con, C, L('cbr_gold_usd'))
        # 4. EPU (ALFRED first vintage = upper bound)
        twin_rows(con, 'Com_EPU_Epu_Gepu_Current', L('epu_alfred'), NOTE + ' Release dates are ALFRED first-vintage dates (upper bound of publication).')
        # 5. gaps
        twin_rows(con, 'Com_MDIC_ComexStat_Brazil_Corn_Exports_Million_Tonnes', L('gap_mdic'))
        un = L('gap_unctad').copy()
        un['release_dt'] = un.note.str.extract(r'(\d{4}-\d{2}-\d{2})(?:에|자)')[0].fillna('')  # first confirmed posting date = upper bound
        un['note'] = '게시 확인일(공개일 상한). ' + un.note
        twin_rows(con, 'Auto_unctadstat_unctad_org_ucpi__unctad_ucpi_monthly_all_groups_index_2015', un)
        # 6. NASS
        twin_rows(con, 'Com_USDA_NASS_QuickStats_CORN_FOR_FUEL_ALCOHOL_USAGE_MEASURED_IN_BU', L('nass_crush'))
        twin_rows(con, 'Com_USDA_NASS_QuickStats_Corn_Grain_Sales_Pct_Of_Marketing_Year', L('nass_agprices'))
# evidence: replace rows for re-researched (col, ref) pairs, append the rest
ev = pd.DataFrame(evid); old = pd.read_csv(ROOT / 'docs/release_dates_monthly.csv', keep_default_na=False)
key = lambda d: d.col_name + '|' + d.ref_dt
out = pd.concat([old[~key(old).isin(set(key(ev)))], ev]).sort_values(['col_name', 'ref_dt'])
out.to_csv(ROOT / 'docs/release_dates_monthly.csv', index=False); print('evidence rows', len(old), '->', len(out))
