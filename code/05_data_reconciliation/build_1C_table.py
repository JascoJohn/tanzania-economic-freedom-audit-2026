"""Build 1C_reconciliation.csv from the extracted source files in this folder.

No series is imputed or adjusted: every column is either a published value or a
ratio of two published values from the same source and vintage (formula stated).
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# --- Package-relative paths from config/config_efw2026.yaml
import os as _os
import yaml as _yaml
_PKG = _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
with open(_os.path.join(_PKG, "config", "config_efw2026.yaml"), encoding="utf-8") as _f:
    _CFG = _yaml.safe_load(_f)


def _p(key):
    v = _CFG["paths"][key]
    return v if _os.path.isabs(v) else _os.path.normpath(_os.path.join(_PKG, v))
# --- end path fix
_IN, _OUT = _p("nbs_1c_dir"), _p("nbs_1c_out")   # inputs in data/raw/nbs_1c, outputs to build/1C
os.makedirs(_OUT, exist_ok=True)
P = lambda f: os.path.join(_OUT if f in ("1C_reconciliation.csv", "1C_peer_check.csv") else _IN, f)
YEARS = range(2014, 2024)

# EFW 2025 master file, sheet "EFW Index 1970-2023", col N (1C rating) and col O ("data")
efw = {(r["iso"], int(r["year"])): r for r in csv.DictReader(open(P("efw_1C_extract.csv")))}

# NBS, National Accounts of Mainland Tanzania 2017-2023 (Nov 2024), Table 23, TZS million, current prices
NBS_2017_23 = {  # year: (GFCF, central govt, parastatals, institutions, private)
    2017: (41748533, 10812870, 1001965, 1085462, 28848236),
    2018: (41141962, 10716619, 903317, 862257, 28659770),
    2019: (50010814, 12602717, 1050226, 1200259, 35157613),
    2020: (60119039, 15570831, 1442857, 1563095, 41542256),
    2021: (67221823, 16939888, 1645300, 1749614, 46887021),
    2022: (68247459, 16738193, 1744776, 1748131, 48016360),
    2023: (74222050, 19223511, 1781329, 1929773, 51287437),
}
# Later NBS vintages (Table "GCF by Public and Private Sectors"), same layout; filled from extract_nbs_vintages.py
VINTAGES = {}
if os.path.exists(P("nbs_vintages.json")):
    VINTAGES = {k: {int(y): tuple(v) for y, v in d.items()} for k, d in json.load(open(P("nbs_vintages.json"))).items()}

# World Bank WDI API (source 2), downloaded 2026-10-04, lastupdated 2026-07-13
def wdi(ind):
    out = {}
    for r in json.load(open(P(f"wdi_{ind}.json")))[1]:
        out[(r["countryiso3code"], int(r["date"]))] = r["value"]
    return out
wtot, wprv = wdi("NE.GDI.FTOT.ZS"), wdi("NE.GDI.FPRV.ZS")

# IMF ICSD (IMF.FAD/ICSD 1.0.0, published 2025-07-01), current-price LCU
icsd = {(r["iso"], int(r["year"])): r for r in csv.DictReader(open(P("icsd_extract.csv")))}

def r2(x):
    return "" if x is None else round(x, 2)

def nbs_shares(t):
    g, cg, pa, ins, pv = t
    return 100 * cg / g, 100 * (cg + pa) / g, 100 * (cg + pa + ins) / g

cols = ["year", "efw_1C_raw_share_pct", "efw_1C_rating", "efw_rating_recomputed",
        "nbs2017_23_a_cg_pct", "nbs2017_23_b_cg_para_pct", "nbs2017_23_c_all_public_pct"]
for k in VINTAGES:
    cols += [f"nbs{k}_a_cg_pct", f"nbs{k}_b_cg_para_pct", f"nbs{k}_c_all_public_pct"]
cols += ["wdi_gfcf_pct_gdp", "wdi_private_gfcf_pct_gdp", "wdi_implied_public_share_pct",
         "imf_icsd_gg_share_pct"]

rows = []
for y in YEARS:
    e = efw[("TZA", y)]
    v, rt = float(e["efw_1C_data_govt_inv_share_pct"]), float(e["efw_1C_rating"])
    row = {"year": y, "efw_1C_raw_share_pct": r2(v), "efw_1C_rating": r2(rt),
           "efw_rating_recomputed": r2(min(10, max(0, (50 - v) / 35 * 10)))}
    a = nbs_shares(NBS_2017_23[y]) if y in NBS_2017_23 else (None,) * 3
    row.update(dict(zip(cols[4:7], map(r2, a))))
    for k, d in VINTAGES.items():
        a = nbs_shares(d[y]) if y in d else (None,) * 3
        row.update(dict(zip([f"nbs{k}_a_cg_pct", f"nbs{k}_b_cg_para_pct", f"nbs{k}_c_all_public_pct"], map(r2, a))))
    t, p = wtot.get(("TZA", y)), wprv.get(("TZA", y))
    row["wdi_gfcf_pct_gdp"], row["wdi_private_gfcf_pct_gdp"] = r2(t), r2(p)
    row["wdi_implied_public_share_pct"] = r2(100 * (1 - p / t)) if t and p else ""
    ic = icsd.get(("TZA", y))
    row["imf_icsd_gg_share_pct"] = ic["gg_share_of_gg_plus_private_pct"] if ic else ""
    rows.append(row)

with open(P("1C_reconciliation.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)

# Peer check: EFW raw vs ICSD vs WDI implied, 2014-2023
with open(P("1C_peer_check.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["iso", "year", "efw_1C_raw_share_pct", "efw_1C_rating", "imf_icsd_gg_share_pct", "wdi_implied_public_share_pct"])
    for c in ["TZA", "KEN", "UGA", "RWA"]:
        for y in range(2000, 2024):
            e = efw[(c, y)]
            t, p = wtot.get((c, y)), wprv.get((c, y))
            ic = icsd.get((c, y))
            w.writerow([c, y, r2(float(e["efw_1C_data_govt_inv_share_pct"])), r2(float(e["efw_1C_rating"])),
                        ic["gg_share_of_gg_plus_private_pct"] if ic else "",
                        r2(100 * (1 - p / t)) if t and p else ""])

for row in rows:
    print(row)
