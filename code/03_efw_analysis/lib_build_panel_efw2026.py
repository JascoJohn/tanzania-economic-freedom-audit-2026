"""
Stage 1: build the SSA EFW + WDI panel.

Inputs : ../../corpus/efotw-2025-master-index-data-for-researchers-iso.xlsx (read only)
         World Bank WDI REST API (api.worldbank.org/v2), downloaded live
Outputs: data/efw_panel_raw.csv, data/efw_index_raw.csv, data/wdi_raw.csv,
         ssa_efw_wdi_panel.csv, variable_dictionary.csv

No imputation or interpolation: missing values stay missing. Growth rates and
lags are computed only when both adjacent years are observed.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
EFW_XLSX = HERE.parents[1] / "corpus" / "efotw-2025-master-index-data-for-researchers-iso.xlsx"
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)

YEAR_MIN, YEAR_MAX = 2000, 2023
WDI_MIN = 1999  # one extra year so 2000 growth rates / lags can be formed

# Published Tanzania 2023 ratings (Fraser website export, corpus/economicdata2023-2023-TZA.csv)
TZA_2023_PUBLISHED = {"SUMMARY": 6.27, "AREA1": 5.87, "AREA2": 5.22,
                      "AREA3": 7.92, "AREA4": 5.76, "AREA5": 6.60}

WDI = {
    # outcomes
    "NY.GDP.PCAP.KD.ZG": "gdppc_growth",
    "NE.GDI.TOTL.ZS": "inv_gdp",
    "BX.KLT.DINV.WD.GD.ZS": "fdi_gdp",
    "NE.EXP.GNFS.ZS": "exports_gdp",
    # employment construction
    "SL.EMP.TOTL.SP.ZS": "emp_pop_ratio",
    "SP.POP.TOTL": "pop_total",
    "SP.POP.0014.TO": "pop_0014",
    # controls
    "NY.GDP.PCAP.KD": "gdppc_const",
    "SP.POP.GROW": "pop_growth",
    "NY.GDP.TOTL.RT.ZS": "nat_res_rents",
    "TT.PRI.MRCH.XD.WD": "tot_index",
}


# ---------------------------------------------------------------- EFW
def load_efw():
    idx = pd.read_excel(EFW_XLSX, sheet_name="EFW Index 1970-2023", header=3)
    idx = idx.rename(columns={
        "ISO_Code": "iso3", "Countries": "country", "Year": "year",
        "ECONOMIC FREEDOM ALL AREAS": "SUMMARY_idx",
        "Area 1 Size of Government": "AREA1_idx",
        "Area 2 Legal System & Property Rights -- With Gender Adjustment": "AREA2_idx",
        "Area 2 Legal System & Property Rights -- Without Gender Adjustment": "AREA2_nogender_idx",
        "Area 3 Sound Money": "AREA3_idx",
        "Area 4 Freedom to trade internationally": "AREA4_idx",
        "Area 5 Regulation": "AREA5_idx",
        "World Bank Region": "wb_region",
    })
    needed = ["iso3", "country", "year", "wb_region", "SUMMARY_idx", "AREA1_idx", "AREA2_idx",
              "AREA2_nogender_idx", "AREA3_idx", "AREA4_idx", "AREA5_idx"]
    missing = [c for c in needed if c not in idx.columns]
    if missing:
        sys.exit(f"Index sheet columns not found: {missing}")
    idx = idx[needed].dropna(subset=["iso3", "year"])
    idx["year"] = idx["year"].astype(int)

    pan = pd.read_excel(EFW_XLSX, sheet_name="EFW Panel Dataset")
    pan = pan.rename(columns={"ISO_Code": "iso3", "Countries": "country", "Year": "year",
                              "Summary": "SUMMARY", "Area 1": "AREA1", "Area 2": "AREA2",
                              "Area 3": "AREA3", "Area 4": "AREA4", "Area 5": "AREA5",
                              "World Bank Region": "wb_region"})
    pan = pan[["iso3", "country", "year", "wb_region", "SUMMARY",
               "AREA1", "AREA2", "AREA3", "AREA4", "AREA5"]].dropna(subset=["iso3", "year"])
    pan["year"] = pan["year"].astype(int)

    # Sample definition: World Bank region "Sub-Saharan Africa" in the Index sheet
    ssa = sorted(idx.loc[idx["wb_region"] == "Sub-Saharan Africa", "iso3"].unique())
    pan_ssa = sorted(pan.loc[pan["wb_region"] == "Sub-Saharan Africa", "iso3"].unique())
    if set(ssa) != set(pan_ssa):
        print("NOTE: SSA membership differs between sheets. Index-only:",
              sorted(set(ssa) - set(pan_ssa)), "Panel-only:", sorted(set(pan_ssa) - set(ssa)))

    idx = idx[idx.iso3.isin(ssa) & idx.year.between(YEAR_MIN, YEAR_MAX)]
    pan = pan[pan.iso3.isin(ssa) & pan.year.between(YEAR_MIN, YEAR_MAX)]
    for c in ["SUMMARY", "AREA1", "AREA2", "AREA3", "AREA4", "AREA5"]:
        pan[c] = pd.to_numeric(pan[c], errors="coerce")
    for c in [c for c in idx.columns if c.endswith("_idx")]:
        idx[c] = pd.to_numeric(idx[c], errors="coerce")
    return ssa, pan, idx


def verify_tza(pan, idx):
    p = pan[(pan.iso3 == "TZA") & (pan.year == 2023)].iloc[0]
    i = idx[(idx.iso3 == "TZA") & (idx.year == 2023)].iloc[0]
    rows = []
    for k, pub in TZA_2023_PUBLISHED.items():
        rows.append({"variable": k, "published": pub,
                     "panel_sheet": round(p[k], 4), "index_sheet": round(i[f"{k}_idx"], 4),
                     "panel_matches": abs(round(p[k], 2) - pub) < 0.006,
                     "index_matches": abs(round(i[f"{k}_idx"], 2) - pub) < 0.006})
    out = pd.DataFrame(rows)
    out.to_csv(DATA / "tza_2023_verification.csv", index=False)
    print("\nTanzania 2023 check vs published ratings:\n", out.to_string(index=False))
    if not (out.panel_matches.all() and out.index_matches.all()):
        print("WARNING: Tanzania 2023 extracted ratings do not all match published values.")
    return out


# ---------------------------------------------------------------- WDI
def wdi_fetch(indicator, iso_list):
    url = (f"https://api.worldbank.org/v2/country/{';'.join(iso_list)}/indicator/{indicator}"
           f"?format=json&date={WDI_MIN}:{YEAR_MAX}&per_page=20000")
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=90)
            r.raise_for_status()
            js = r.json()
            break
        except Exception as e:  # network / JSON error
            if attempt == 3:
                sys.exit(f"World Bank API unreachable for {indicator}: {e}. Stopping (no substitute sources).")
            time.sleep(3 * (attempt + 1))
    if len(js) < 2 or js[1] is None:
        msg = js[0].get("message") if isinstance(js[0], dict) else js
        sys.exit(f"World Bank API returned no data for {indicator}: {msg}")
    meta = js[0]
    if meta.get("pages", 1) > 1:
        sys.exit(f"{indicator}: paged response not handled (pages={meta['pages']}).")
    rows = [{"iso3": d["countryiso3code"], "year": int(d["date"]), "indicator": indicator,
             "value": d["value"]} for d in js[1]]
    return pd.DataFrame(rows), meta.get("lastupdated")


def load_wdi(ssa):
    frames, updated = [], {}
    for code in WDI:
        df, lu = wdi_fetch(code, ssa)
        frames.append(df)
        updated[code] = lu
        print(f"  {code:24s} rows={len(df):5d} non-missing={df.value.notna().sum():5d} lastupdated={lu}")
    raw = pd.concat(frames, ignore_index=True)
    raw.to_csv(DATA / "wdi_raw.csv", index=False)
    (DATA / "wdi_download_meta.json").write_text(json.dumps(
        {"downloaded": pd.Timestamp.now().isoformat(timespec="seconds"),
         "source": "https://api.worldbank.org/v2 (WDI, source 2)", "lastupdated": updated}, indent=2))
    wide = raw.pivot_table(index=["iso3", "year"], columns="indicator", values="value",
                           aggfunc="first").rename(columns=WDI).reset_index()
    return wide


def consecutive_pct_change(df, col):
    """% change vs previous calendar year; missing unless year t-1 is observed."""
    prev = df[["iso3", "year", col]].copy()
    prev["year"] += 1
    m = df[["iso3", "year"]].merge(prev, on=["iso3", "year"], how="left")[col]
    return 100 * (df[col].values / m.values - 1)


def lag1(df, col):
    prev = df[["iso3", "year", col]].copy()
    prev["year"] += 1
    return df[["iso3", "year"]].merge(prev, on=["iso3", "year"], how="left")[col].values


# ---------------------------------------------------------------- main
def main():
    print("Reading EFW workbook:", EFW_XLSX)
    ssa, pan, idx = load_efw()
    print(f"SSA countries in Index sheet: {len(ssa)}")
    pan.to_csv(DATA / "efw_panel_raw.csv", index=False)
    idx.to_csv(DATA / "efw_index_raw.csv", index=False)
    verify_tza(pan, idx)

    print("\nDownloading WDI ...")
    wdi = load_wdi(ssa)
    for c in WDI.values():
        if c not in wdi:
            wdi[c] = np.nan

    # full grid: SSA countries x 1999-2023
    grid = pd.MultiIndex.from_product([ssa, range(WDI_MIN, YEAR_MAX + 1)],
                                      names=["iso3", "year"]).to_frame(index=False)
    df = grid.merge(wdi, on=["iso3", "year"], how="left")

    # derived WDI variables
    df["pop_15plus"] = df["pop_total"] - df["pop_0014"]
    df["employment"] = df["emp_pop_ratio"] / 100 * df["pop_15plus"]
    df = df.sort_values(["iso3", "year"]).reset_index(drop=True)
    df["emp_growth"] = consecutive_pct_change(df, "employment")
    df["tot_change"] = consecutive_pct_change(df, "tot_index")
    df["ln_gdppc"] = np.log(df["gdppc_const"])
    df["ln_gdppc_L1"] = lag1(df, "ln_gdppc")

    # merge EFW
    names = (pd.concat([pan[["iso3", "country"]], idx[["iso3", "country"]]])
             .drop_duplicates("iso3").set_index("iso3")["country"])
    df["country"] = df["iso3"].map(names)
    df = df.merge(pan.drop(columns=["country", "wb_region"]), on=["iso3", "year"], how="left")
    df = df.merge(idx.drop(columns=["country", "wb_region"]), on=["iso3", "year"], how="left")
    for k in range(1, 6):
        df[f"AREA{k}_L1"] = lag1(df, f"AREA{k}")
        df[f"AREA{k}_idx_L1"] = lag1(df, f"AREA{k}_idx")

    build_five_year(df)

    df = df[df.year.between(YEAR_MIN, YEAR_MAX)]
    cols = (["iso3", "country", "year",
             "gdppc_growth", "inv_gdp", "fdi_gdp", "exports_gdp", "emp_growth",
             "SUMMARY", "AREA1", "AREA2", "AREA3", "AREA4", "AREA5",
             "AREA1_L1", "AREA2_L1", "AREA3_L1", "AREA4_L1", "AREA5_L1",
             "SUMMARY_idx", "AREA1_idx", "AREA2_idx", "AREA2_nogender_idx", "AREA3_idx",
             "AREA4_idx", "AREA5_idx",
             "AREA1_idx_L1", "AREA2_idx_L1", "AREA3_idx_L1", "AREA4_idx_L1", "AREA5_idx_L1",
             "ln_gdppc_L1", "pop_growth", "nat_res_rents", "tot_change",
             "gdppc_const", "ln_gdppc", "tot_index",
             "emp_pop_ratio", "pop_total", "pop_0014", "pop_15plus", "employment"])
    df = df[cols].sort_values(["iso3", "year"])
    df.to_csv(HERE / "ssa_efw_wdi_panel.csv", index=False)
    print(f"\nSaved ssa_efw_wdi_panel.csv: {df.shape[0]} rows x {df.shape[1]} cols "
          f"({df.iso3.nunique()} countries, {df.year.min()}-{df.year.max()})")

    write_dictionary(cols)


PERIODS = [(2000, 2004), (2005, 2009), (2010, 2014), (2015, 2019), (2020, 2023)]
MIN_YEARS = 3  # min. observed years for a period average of an outcome or of the EFW areas


def build_five_year(df):
    """Non-overlapping period averages (Spec B and GMM). Averages use observed years only.

    - outcomes: mean over observed years; missing if < MIN_YEARS observed
    - EFW areas (panel and index sheet): mean over years in which all five areas are observed;
      missing if < MIN_YEARS such years. AREAk_Lp = previous period's average.
    - pop_growth, nat_res_rents: mean over observed years (rents end 2021, so 2020-23 uses 2 years)
    - ln_gdppc_init: log GDP pc in the last year of the previous period (e.g. 2004 for 2005-09)
    - n_years_* columns record how many years each average uses.
    """
    outcomes = ["gdppc_growth", "inv_gdp", "fdi_gdp", "exports_gdp", "emp_growth"]
    areas = [f"AREA{k}" for k in range(1, 6)]
    areas_idx = [a + "_idx" for a in areas]
    rows = []
    for pi, (y0, y1) in enumerate(PERIODS, start=1):
        sub = df[df.year.between(y0, y1)]
        for iso, g in sub.groupby("iso3"):
            r = {"iso3": iso, "country": g.country.iloc[0], "period": pi,
                 "period_label": f"{y0}-{y1}", "period_years": y1 - y0 + 1}
            for v in outcomes:
                n = g[v].notna().sum()
                r[v] = g[v].mean() if n >= MIN_YEARS else np.nan
                r[f"n_years_{v}"] = n
            for cols, tag in [(areas, ""), (areas_idx, "_idx")]:
                ok = g[cols].notna().all(axis=1)
                n = ok.sum()
                for c in cols:
                    r[c] = g.loc[ok, c].mean() if n >= MIN_YEARS else np.nan
                r[f"n_years_areas{tag}"] = n
            for v in ["pop_growth", "nat_res_rents"]:
                r[v] = g[v].mean()
                r[f"n_years_{v}"] = g[v].notna().sum()
            init = df[(df.iso3 == iso) & (df.year == y0 - 1)]["ln_gdppc"]
            r["ln_gdppc_init"] = init.iloc[0] if len(init) else np.nan
            rows.append(r)
    p5 = pd.DataFrame(rows).sort_values(["iso3", "period"])
    for c in areas + areas_idx:
        prev = p5[["iso3", "period", c]].copy()
        prev["period"] += 1
        p5[c + "_Lp"] = p5[["iso3", "period"]].merge(prev, on=["iso3", "period"], how="left")[c].values
    p5.to_csv(HERE / "ssa_efw_wdi_5yr.csv", index=False)
    print(f"Saved ssa_efw_wdi_5yr.csv: {len(p5)} country-periods "
          f"(last period 2020-23 has 4 years; MIN_YEARS={MIN_YEARS})")


def write_dictionary(cols):
    d = {
        "iso3": ("ISO3 country code", "EFW workbook", "merge key"),
        "country": ("Country name", "EFW workbook", ""),
        "year": ("Calendar year", "", "2000-2023"),
        "gdppc_growth": ("Real GDP per capita growth, annual %", "WDI NY.GDP.PCAP.KD.ZG", "OUTCOME"),
        "inv_gdp": ("Gross capital formation, % of GDP", "WDI NE.GDI.TOTL.ZS", "OUTCOME"),
        "fdi_gdp": ("FDI, net inflows, % of GDP", "WDI BX.KLT.DINV.WD.GD.ZS", "OUTCOME"),
        "exports_gdp": ("Exports of goods and services, % of GDP", "WDI NE.EXP.GNFS.ZS", "OUTCOME"),
        "emp_growth": ("Employment growth, annual % (constructed)",
                       "100*(employment_t/employment_t-1 - 1)",
                       "OUTCOME; based on MODELLED ILO estimate; missing unless t-1 observed"),
        "SUMMARY": ("EFW summary rating (0-10)", "EFW Panel Dataset sheet (chain-linked)", ""),
        **{f"AREA{k}": (f"EFW Area {k} rating (0-10)", "EFW Panel Dataset sheet (chain-linked)",
                        "Area 2 = gender-adjusted" if k == 2 else "") for k in range(1, 6)},
        **{f"AREA{k}_L1": (f"AREA{k}, lagged one year", "derived", "missing unless t-1 observed")
           for k in range(1, 6)},
        "SUMMARY_idx": ("EFW summary rating", "EFW Index 1970-2023 sheet", "robustness"),
        **{f"AREA{k}_idx": (f"EFW Area {k} rating", "EFW Index 1970-2023 sheet",
                            "robustness (Spec D); Area 2 = with gender adjustment" if k == 2
                            else "robustness (Spec D)") for k in range(1, 6)},
        "AREA2_nogender_idx": ("EFW Area 2 without gender adjustment", "EFW Index 1970-2023 sheet",
                               "reference only, not used"),
        **{f"AREA{k}_idx_L1": (f"AREA{k}_idx, lagged one year", "derived", "") for k in range(1, 6)},
        "ln_gdppc_L1": ("log real GDP per capita (const 2015 US$), lagged one year",
                        "WDI NY.GDP.PCAP.KD", "CONTROL (convergence)"),
        "pop_growth": ("Population growth, annual %", "WDI SP.POP.GROW", "CONTROL"),
        "nat_res_rents": ("Total natural resource rents, % of GDP", "WDI NY.GDP.TOTL.RT.ZS", "CONTROL"),
        "tot_change": ("Net barter terms of trade, annual % change",
                       "WDI TT.PRI.MRCH.XD.WD", "CONTROL (if coverage allows)"),
        "gdppc_const": ("GDP per capita, constant 2015 US$", "WDI NY.GDP.PCAP.KD", "level"),
        "ln_gdppc": ("log GDP per capita", "derived", ""),
        "tot_index": ("Net barter terms of trade index (2015=100)", "WDI TT.PRI.MRCH.XD.WD", "level"),
        "emp_pop_ratio": ("Employment to population ratio, 15+, % (modelled ILO estimate)",
                          "WDI SL.EMP.TOTL.SP.ZS", "MODELLED ILO series"),
        "pop_total": ("Population, total", "WDI SP.POP.TOTL", ""),
        "pop_0014": ("Population ages 0-14, total", "WDI SP.POP.0014.TO", ""),
        "pop_15plus": ("Population 15+ = pop_total - pop_0014", "derived", ""),
        "employment": ("Employment level = emp_pop_ratio/100 * pop_15plus", "derived", "modelled ILO basis"),
    }
    out = pd.DataFrame([{"variable": c, "description": d[c][0], "source": d[c][1], "notes": d[c][2]}
                        for c in cols])
    out.to_csv(HERE / "variable_dictionary.csv", index=False)


if __name__ == "__main__":
    main()
