"""Values for report appendix tables (A6.1 baselines/targets, A8.1 dashboard), computed from
published EFW 2026 data. Averages unweighted; group averages exclude Tanzania (as in report_tables_efw2026)."""
import pandas as pd, json
# --- Package-relative paths from config/config_efw2026.yaml
import os as _os
import yaml as _yaml
_PKG = _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", ".."))
with open(_os.path.join(_PKG, "config", "config_efw2026.yaml"), encoding="utf-8") as _f:
    _CFG = _yaml.safe_load(_f)


def _p(key):
    v = _CFG["paths"][key]
    return v if _os.path.isabs(v) else _os.path.normpath(_os.path.join(_PKG, v))
# --- end path fix
df=pd.read_excel(_p('efw_2026'),sheet_name='EFW Ratings',header=3)
SADC=['AGO','BWA','COM','COD','SWZ','LSO','MDG','MWI','MUS','MOZ','NAM','SYC','ZAF','ZMB','ZWE']
EAC=['BDI','COD','KEN','RWA','SOM','UGA','SSD']
C={'S':'ECONOMIC FREEDOM ALL AREAS','A1':'Area 1 Size of Government','A2':'Area 2 Legal System & Property Rights -- With Gender Adjustment',
'A3':'Area 3 Sound Money','A4':'Area 4 Freedom to trade internationally','A5':'Area 5 Regulation',
'1B':'1B  Transfers and subsidies','1C':'1C  Government investment','1E':'IE State ownership','2B':'2B  Impartial courts','2C':'2C  Property rights',
'2F':'2F Contracts','2H':'2H Police and crime','GDI':'Gender Disparity Index','3A':'3A  Money growth','3C':'3C  Inflation','3D':'3D  Foreign currency bank accounts',
'4B':'4B  Regulatory trade barriers','4Bii':'4Bii  Costs of importing and exporting','4Dii':'4Dii  Capital controls','4Div':'4Div Protection of Foreign Assets',
'5A':'5A  Credit market regulation','5Aii':'5Aii Private sector credit','5B':'5B  Labor market regulations','5C':'5C  Business regulation','5Cii':'5Cii  Bureacracy costs','5Civ':'5Civ Tax compliance'}
R={'S':'EFW RANK','A1':'Area 1 Rank','A2':'Area 2 Rank','A3':'Area 3 Rank','A4':'Area 4 Rank','A5':'Area 5 Rank'}
def v(iso,k,y=2024):
    r=df[(df.ISO_Code==iso)&(df.Year==y)]
    return None if r.empty else r[C[k]].iloc[0]
def avg(isos,k,y=2024):
    s=df[(df.ISO_Code.isin(isos))&(df.Year==y)][C[k]].dropna(); return s.mean()
ssa=df[(df['World Bank Region']=='Sub-Saharan Africa')]
out={}
for k in C:
    out[k]={'TZA':v('TZA',k),'KEN':v('KEN',k),'UGA':v('UGA',k),'RWA':v('RWA',k),
            'SADC':avg(SADC,k),'EAC':avg(EAC,k),'SET':avg(list(set(SADC+EAC)),k),
            'SSA':ssa[ssa.Year==2024][C[k]].dropna().mean(),'SSA_exTZ':ssa[(ssa.Year==2024)&(ssa.ISO_Code!='TZA')][C[k]].dropna().mean(),
            'EAC3':pd.Series([v('KEN',k),v('UGA',k),v('RWA',k)]).mean()}
    for iso in ['TZA','KEN','UGA','RWA']:
        a,b=v(iso,k,2014),v(iso,k,2024); out[k]['chg_'+iso]=None if (a is None or b is None or pd.isna(a) or pd.isna(b)) else b-a
    out[k]['chg_SADC']=avg(SADC,k)-avg(SADC,k,2014); out[k]['chg_EAC']=avg(EAC,k)-avg(EAC,k,2014); out[k]['chg_SET']=avg(list(set(SADC+EAC)),k)-avg(list(set(SADC+EAC)),k,2014)
    out[k]['chg_SSA']=ssa[ssa.Year==2024][C[k]].dropna().mean()-ssa[ssa.Year==2014][C[k]].dropna().mean()
for k in R:
    for iso in ['TZA','KEN','UGA','RWA']:
        r=df[(df.ISO_Code==iso)&(df.Year==2024)][R[k]].iloc[0]; out[k]['rk_'+iso]=int(r)
json.dump(out,open((_os.makedirs(_p('report_out'), exist_ok=True) or _os.path.join(_p('report_out'), 'data_appendices.json')),'w'),indent=1,default=float)
for k in ['S','A1','A4','2C','4B']: print(k,{a:(round(b,2) if isinstance(b,float) else b) for a,b in out[k].items()})
