"""Figures for report drawn directly from published EFW 2026 data and the code-agent
output tables (report_tables_efw2026.xlsx). No estimation is done here."""
import pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BLUE='#2B7BD4'; GREY='#C9C8C3'; ORANGE='#EB6A35'; INK='#333333'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                     'axes.edgecolor':'#AAAAAA','axes.labelcolor':INK,'xtick.color':'#555555','ytick.color':'#555555'})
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
EFW=_p('efw_2026')
TAB=_p('report_tables_xlsx')
OUT=_os.path.join(_p('report_out'), 'figs') + _os.sep; _os.makedirs(OUT, exist_ok=True)
df=pd.read_excel(EFW,sheet_name='EFW Ratings',header=3)
S='ECONOMIC FREEDOM ALL AREAS'
mem={'AGO':'Angola','BWA':'Botswana','COM':'Comoros','COD':'Congo, Dem. Rep.','SWZ':'Eswatini','LSO':'Lesotho',
 'MDG':'Madagascar','MWI':'Malawi','MUS':'Mauritius','MOZ':'Mozambique','NAM':'Namibia','SYC':'Seychelles',
 'ZAF':'South Africa','TZA':'Tanzania','ZMB':'Zambia','ZWE':'Zimbabwe','BDI':'Burundi','KEN':'Kenya','RWA':'Rwanda',
 'SOM':'Somalia','UGA':'Uganda'}
d=df[df.ISO_Code.isin(mem)]
p=d.pivot_table(index='ISO_Code',columns='Year',values=S)
ch=(p[2024]-p[2014]).dropna().sort_values()
# Figure 2.5: change in summary rating 2014-2024
fig,ax=plt.subplots(figsize=(7.5,5.6))
names=[mem[k] for k in ch.index]; cols=[BLUE if k=='TZA' else GREY for k in ch.index]
ax.barh(names,ch.values,color=cols,height=0.7)
for i,v in enumerate(ch.values):
    ax.text(v+(0.02 if v>=0 else -0.02),i,f'{v:+.2f}',va='center',ha='left' if v>=0 else 'right',fontsize=8.5,
            fontweight='bold' if ch.index[i]=='TZA' else 'normal',color=INK)
ax.axvline(0,color='#777777',lw=0.8); ax.set_xlim(ch.min()-0.35,ch.max()+0.3)
ax.set_xlabel('Change in EFW summary rating, 2014–2024 (points)'); ax.grid(axis='x',color='#EEEEEE'); ax.set_axisbelow(True)
ax.set_title('Change in EFW summary rating, SADC ∪ EAC members, 2014–2024',loc='left',fontsize=11)
fig.text(0.01,0.01,'Comoros and Somalia not rated in 2014; South Sudan unrated. Source: EFW 2026 edition.',fontsize=8,color='#555555')
fig.tight_layout(rect=(0,0.03,1,1)); fig.savefig(OUT+'F2_5_change_summary_2014_2024.png',dpi=200); plt.close(fig)

# Component figures: 2014 vs 2024 from report tables
def comp_fig(sheet,title,fname,skip=('rating','rank','average','unadjusted','gender')):
    t=pd.read_excel(TAB,sheet_name=sheet,header=None)
    hdr=t.iloc[1].tolist(); body=t.iloc[2:]
    i14=hdr.index(2014.0) if 2014.0 in hdr else 1; i24=hdr.index(2024.0) if 2024.0 in hdr else 7
    rows=[r for _,r in body.iterrows() if not any(s in str(r[0]).lower() for s in skip)]
    labels=[str(r[0]) for r in rows][::-1]; v14=[float(r[i14]) for r in rows][::-1]; v24=[float(r[i24]) for r in rows][::-1]
    import numpy as np
    y=np.arange(len(labels)); h=0.38
    fig,ax=plt.subplots(figsize=(7.5,0.42*len(labels)+1.4))
    ax.barh(y+h/2,v14,h,color=GREY,label='2014'); ax.barh(y-h/2,v24,h,color=BLUE,label='2024')
    for yy,a,b in zip(y,v14,v24):
        ax.text(a+0.08,yy+h/2,f'{a:.2f}',va='center',fontsize=7.5,color='#555555')
        ax.text(b+0.08,yy-h/2,f'{b:.2f}',va='center',fontsize=7.5,color=INK)
    ax.set_yticks(y); ax.set_yticklabels(labels,fontsize=8.5); ax.set_xlim(0,10.6); ax.set_xlabel('EFW rating (0–10)')
    ax.grid(axis='x',color='#EEEEEE'); ax.set_axisbelow(True)
    ax.legend(loc='lower right',frameon=False,fontsize=8.5); ax.set_title(title,loc='left',fontsize=11)
    fig.text(0.01,0.01,'Source: EFW 2026 edition; report_tables_efw2026.xlsx.',fontsize=8,color='#555555')
    fig.tight_layout(rect=(0,0.03,1,1)); fig.savefig(OUT+fname,dpi=200); plt.close(fig)
comp_fig('T2.6',"Tanzania’s Area 1 component ratings, 2014 and 2024",'F2_6_area1_components.png')
comp_fig('T2.8',"Tanzania’s Area 2 component ratings, 2014 and 2024",'F2_8_area2_components.png')
comp_fig('T2.10',"Tanzania’s Area 3 component ratings, 2014 and 2024",'F2_10_area3_components.png')
comp_fig('T2.12',"Tanzania’s Area 4 ratings, 2014 and 2024",'F2_12_area4_components.png')
comp_fig('T2.14',"Tanzania’s Area 5 ratings, 2014 and 2024",'F2_14_area5_components.png')

# Figure 3.1: scenarios
t=pd.read_excel(TAB,sheet_name='T3.1_EAC3',header=None).iloc[2:]
lab=[str(x) for x in t[0]]; val=[float(x) for x in t[6]]
fig,ax=plt.subplots(figsize=(7.0,3.4))
cols=[GREY,BLUE,BLUE,BLUE]; alph=[1,0.55,0.75,1]
for i,(l,v) in enumerate(zip(lab,val)):
    ax.bar(i,v,color=cols[i],alpha=alph[i],width=0.6); ax.text(i,v+0.04,f'{v:.2f}',ha='center',fontsize=9)
ax.set_xticks(range(4)); ax.set_xticklabels(lab); ax.set_ylim(5.5,7.4); ax.set_xlim(-0.5,3.5); ax.set_ylabel('EFW summary rating')
for ref,name,ls in [(6.76,'Kenya/Uganda/Rwanda average, 2024',':'),(6.05,'SADC ∪ EAC average, 2024','--')]:
    ax.axhline(ref,color='#777777',lw=0.9,ls=ls); ax.text(-0.42,ref+0.025,name,ha='left',fontsize=8,color='#444444',bbox=dict(facecolor='white',edgecolor='none',pad=1))
ax.set_title("Tanzania’s EFW summary rating under the reform scenarios (2024 baseline)",loc='left',fontsize=11)
fig.text(0.01,0.01,'Benchmark (i): Kenya/Uganda/Rwanda component averages. Source: T3.1_EAC3, report_tables_efw2026.xlsx.',fontsize=7.5,color='#555555')
fig.tight_layout(rect=(0,0.04,1,1)); fig.savefig(OUT+'F3_1_scenarios.png',dpi=200); plt.close(fig)

# Figure 3.2: reform contributions
names={'B1':'B1 Public investment governance','B5':'B5 Land documentation','B6':'B6 Women’s economic rights','B7':'B7 Judicial efficiency',
 'B8':'B8 Investor predictability','B12':'B12 Foreign-currency accounts','B14':'B14 Border facilitation','B15':'B15 Non-tariff barriers',
 'B16':'B16 Capital account','B18':'B18 Licensing reform','B20':'B20 Tax compliance','B22':'B22 Labour regulation'}
t=pd.read_excel(TAB,sheet_name='T3.4_EAC3',header=None).iloc[2:]
rows=[]
for _,r in t.iterrows():
    k=str(r[0]).strip()
    if k not in names: continue
    rat=float(str(r[1]).replace('+',''))
    core=r[2]; full=float(r[3])
    rel=str(core) not in ('Not reliable','—','nan')
    rows.append((names[k],rat,full,rel))
rows.sort(key=lambda x:x[1])
import numpy as np
fig,(a1,a2)=plt.subplots(1,2,figsize=(8.2,4.6),sharey=True,gridspec_kw={'width_ratios':[1,1.2]})
y=np.arange(len(rows))
a1.barh(y,[r[1] for r in rows],color=BLUE,height=0.6); a1.set_yticks(y); a1.set_yticklabels([r[0] for r in rows],fontsize=8.5)
a1.set_xlabel('Change in summary rating'); a1.set_title('Effect on the EFW rating',fontsize=10,loc='left')
a2.barh(y,[r[2] for r in rows],color=[BLUE if r[3] else GREY for r in rows],height=0.6)
a2.set_xlabel('Growth effect, full model (pp per year)'); a2.set_title('Growth effect (blue = reliably estimated)',fontsize=10,loc='left')
for a in (a1,a2): a.grid(axis='x',color='#EEEEEE'); a.set_axisbelow(True)
fig.text(0.01,0.01,'Full gap closure, benchmark (i). Grey: core coefficient not significant at 10%. Source: T3.4_EAC3.',fontsize=7.5,color='#555555')
fig.tight_layout(rect=(0,0.04,1,1)); fig.savefig(OUT+'F3_2_reform_contributions.png',dpi=200); plt.close(fig)
print('ok')
