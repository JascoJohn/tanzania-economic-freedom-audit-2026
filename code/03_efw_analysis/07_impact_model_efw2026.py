"""
Step 7 - impact model on the EFW 2026 edition.

Re-estimates the existing panel specification (earlier run on the 2025 edition):
  Spec A: SSA countries, EFW area ratings (Panel sheet) at t-1, controls (lagged log GDP pc,
          population growth, natural resource rents), country + year FE, SE clustered by country.
  Spec B: five-year averages (robustness column of Table 3.2).
Reused verbatim (scripts/lib_*_efw2026.py): fe_cluster (03_estimate.py); wdi_fetch,
consecutive_pct_change, lag1, build_five_year (01_build_panel.py); sig_label (04_scenarios.py).
Changes: EFW 2026 edition; sample extended as far as WDI allows; 2024 baseline; two benchmarks;
three extra outcomes (poverty headcount, child employment, control of corruption) where available.

Scenarios (Chapter 1 / Section 3.2.1 definitions): Low = reforms under way (B5, B7, B14) close half
the gap; Moderate = every mapped reform closes half the gap (3D moves fully - discrete; GDI halfway);
High = full gap. Benchmarks: (i) Kenya/Uganda/Rwanda average, (ii) SADC ∪ EAC top-quartile average.

Gates (2025 edition / previous run):
  G1 Spec A on the previous run's frozen panel reproduces the previous coefficients.
  G2 Scenario deltas (2023 baseline, EAC3 benchmark) reproduce 2025-edition reference Table 3.1.
  G3 Effects from the previous coefficients and 2025-edition reference deltas reproduce 2025-edition reference Table 3.2.

Outputs: tables/report_tables_efw2026.xlsx T3.1_EAC3, T3.1_TOPQ, T3.2_EAC3, T3.2_TOPQ, T3.3_EAC3,
         T3.3_TOPQ, T3.4_EAC3, T3.4_TOPQ, M7_coefficients, M7_scenario_components
         tables/validation_efw2026.xlsx V7_gate1_coefs, V7_gate2_table31, V7_gate3_table32
         tables/panel_ssa_efw2026.csv, tables/panel_ssa_5yr_efw2026.csv, tables/wdi_raw_efw2026.csv
         logs/07_impact_model_efw2026.log (coverage per outcome), logs/wdi_download_meta_efw2026.json
"""
import importlib.util
import json
import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import reference_parse_efw2026 as P
import efw_common_efw2026 as C

HERE = Path(__file__).resolve().parent


def load_lib(name):
    path = HERE / f"lib_{name}_efw2026.py"
    spec = importlib.util.spec_from_file_location(f"prior_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def clean_side_dirs():
    # the reused modules create data/ and results/ next to themselves at import; nothing is written there
    for d in ("data", "results"):
        p = HERE / d
        if p.exists() and not any(p.iterdir()):
            p.rmdir()


LBP = load_lib("build_panel")
LES = load_lib("estimate")
LSC = load_lib("scenarios")
clean_side_dirs()

AREAS = [f"AREA{k}" for k in range(1, 6)]
OUT_LABEL = {"gdppc_growth": ("GDP per capita growth", "pp per year"), "inv_gdp": ("Investment", "pp of GDP"),
             "fdi_gdp": ("FDI inflows", "pp of GDP"), "exports_gdp": ("Exports", "pp of GDP"),
             "emp_growth": ("Employment growth", "pp per year"),
             "poverty_headcount": ("Poverty headcount ($3.00/day, % of population)", "pp of population"),
             "child_employment": ("Children in employment (% ages 7-14)", "pp"),
             "control_corruption": ("Control of corruption (WGI estimate)", "index points")}


# ============================================================ scenarios
def comp_frame(cfg, df, year, iso):
    return df[(df.iso3 == iso) & (df.year == year)].iloc[0]


def benchmarks(cfg, df, year, codes):
    b = cfg["scenarios"]["benchmarks"]
    cur = df[df.year == year]
    eac3 = cur[cur.iso3.isin(b["EAC3"])][codes].mean()
    union = [i for i in C.comparator_sets(cfg)["SADC_EAC"] if i != cfg["comparators"]["focus"]]
    q = cfg["comparators"]["top_quartile_share"]
    topq = {}
    for c in codes:
        v = cur[cur.iso3.isin(union)][c].dropna().sort_values(ascending=False)
        k = max(1, math.ceil(q * len(v)))
        topq[c] = v.iloc[:k].mean()
    return {"EAC3": eac3, "TOPQ": pd.Series(topq)}


def scenario_components(cfg, base, bench, reforms, share_of, discrete_full):
    """Return {scenario: dict(component -> new value), gdi}, and per-reform rows."""
    sc = cfg["scenarios"]
    out, rows = {}, []
    for name in ("Low", "Moderate", "High"):
        vals = {c: base[c] for c in base.index}
        gdi = base["2_GDI"]
        active = sc["low_reforms"] if name == "Low" else list(reforms)
        share = sc[f"share_{name.lower()}"]
        for rf in active:
            spec = reforms[rf]
            for c in spec["components"]:
                if c == "GDI":
                    tgt = spec.get("target", 1.0)
                    if gdi < tgt:
                        gdi = gdi + share * (tgt - gdi)
                    continue
                tgt = bench[c]
                if pd.isna(base[c]) or pd.isna(tgt) or base[c] >= tgt:
                    continue
                new = base[c] + share * (tgt - base[c])
                if "discrete" in spec:   # snap up to the next value the component can take
                    new = min(v for v in spec["discrete"] if v >= new - 1e-9)
                vals[c] = new
        out[name] = (vals, gdi)
    return out


def rebuild(cfg, vals, gdi):
    """Components from subcomponents, areas, summary (index rules)."""
    a = cfg["aggregation"]
    v = dict(vals)
    for comp, subs in a["components_from_subcomponents"].items():
        xs = [v[s] for s in subs if s in v and pd.notna(v[s])]
        if xs:
            v[comp] = float(np.mean(xs))
    return C.area_from_components(cfg, v, gdi), v


def area_deltas(cfg, base_row, scen):
    codes = list(base_row.index)
    b_areas, _ = rebuild(cfg, {c: base_row[c] for c in codes}, base_row["2_GDI"])
    res = {}
    for name, (vals, gdi) in scen.items():
        n_areas, _ = rebuild(cfg, vals, gdi)
        res[name] = {"areas": n_areas, "delta": {k: n_areas[f"AREA{k}" if k != 2 else "AREA2"] -
                                                  b_areas[f"AREA{k}" if k != 2 else "AREA2"] for k in range(1, 6)},
                     "summary": n_areas["SUMMARY"], "summary_delta": n_areas["SUMMARY"] - b_areas["SUMMARY"]}
    return b_areas, res


def per_reform(cfg, base_row, bench, reforms):
    """Full-gap closure for one reform at a time (Table 3.4)."""
    rows = {}
    b_areas, _ = rebuild(cfg, {c: base_row[c] for c in base_row.index}, base_row["2_GDI"])
    for rf, spec in reforms.items():
        vals = {c: base_row[c] for c in base_row.index}
        gdi = base_row["2_GDI"]
        for c in spec["components"]:
            if c == "GDI":
                gdi = max(gdi, spec.get("target", 1.0))
                continue
            if pd.notna(base_row[c]) and pd.notna(bench[c]) and base_row[c] < bench[c]:
                vals[c] = bench[c]
        n, _ = rebuild(cfg, vals, gdi)
        rows[rf] = {"summary_delta": n["SUMMARY"] - b_areas["SUMMARY"],
                    "delta": {k: n["AREA2" if k == 2 else f"AREA{k}"] - b_areas["AREA2" if k == 2 else f"AREA{k}"]
                              for k in range(1, 6)}}
    return rows


# ============================================================ effects
def effects(coefs, vcov, df_t, d, core_p):
    """Core (p < core_p only), full (all) with joint CI from the clustered covariance."""
    names = [f"AREA{k}" for k in range(1, 6)]
    b = np.array([coefs[n]["coef"] for n in names])
    p = np.array([coefs[n]["p"] for n in names])
    dv = np.array([d[k] for k in range(1, 6)])
    core = float((b * (p < core_p)) @ dv)
    tot = float(b @ dv)
    se = float(np.sqrt(dv @ vcov @ dv))
    t = stats.t.ppf(0.975, df_t)
    return core, tot, tot - t * se, tot + t * se, bool((p < core_p).any())


def coef_dict(res, suffix):
    return {f"AREA{k}": {"coef": res.loc[f"AREA{k}{suffix}", "coef"], "p": res.loc[f"AREA{k}{suffix}", "p"]}
            for k in range(1, 6)}


# ============================================================ panel
def build_panel(cfg, log):
    im = cfg["impact"]
    df = C.load_edition(cfg, "2026")
    ssa = C.ssa_list(cfg, df)
    pan = pd.read_excel(cfg["paths"]["efw_2026"], sheet_name=cfg["editions"]["2026"]["panel_sheet"])
    pan = pan.rename(columns={"ISO_Code": "iso3", "Countries": "country", "Year": "year", **im["panel_columns_2026"]})
    pan = pan[["iso3", "year"] + ["SUMMARY"] + AREAS]
    for c in ["SUMMARY"] + AREAS:
        pan[c] = pd.to_numeric(pan[c], errors="coerce")
    idx = df[["iso3", "year"] + AREAS].rename(columns={a: f"{a}_idx" for a in AREAS})
    LBP.WDI_MIN, LBP.YEAR_MAX = im["wdi_min"], im["year_max_request"]
    cache = C.out_path(cfg, "tables", "wdi_raw_efw2026.csv")
    if im.get("use_cached_wdi") and os.path.exists(cache):
        wraw = pd.read_csv(cache)
        with open(C.out_path(cfg, "logs", "wdi_download_meta_efw2026.json")) as f:
            m_ = json.load(f)
        log.info("WDI: cached download reused (%s, downloaded %s)", cache, m_["downloaded"])
        for name, g in wraw.dropna(subset=["value"]).groupby("variable"):
            log.info("WDI %-20s non-missing %4d, years %d-%d", name, len(g), g.year.min(), g.year.max())
    else:
        frames, meta = [], {}
        for code, name in {**im["wdi"], **im["wgi"]}.items():
            raw, lu = LBP.wdi_fetch(code, ssa)
            raw["variable"] = name
            frames.append(raw)
            meta[code] = lu
            nn = raw.dropna(subset=["value"])
            log.info("WDI %-22s %-20s non-missing %4d, years %s-%s, lastupdated %s", code, name, len(nn),
                     nn.year.min() if len(nn) else "-", nn.year.max() if len(nn) else "-", lu)
        wraw = pd.concat(frames, ignore_index=True)
        wraw.to_csv(cache, index=False)
        with open(C.out_path(cfg, "logs", "wdi_download_meta_efw2026.json"), "w") as f:
            json.dump({"downloaded": pd.Timestamp.now().isoformat(timespec="seconds"),
                       "source": "https://api.worldbank.org/v2 (WDI source 2; WGI source 3)", "lastupdated": meta}, f,
                      indent=2)
    w = wraw.pivot_table(index=["iso3", "year"], columns="variable", values="value", aggfunc="first").reset_index()
    grid = pd.MultiIndex.from_product([ssa, range(im["wdi_min"], im["year_max_request"] + 1)],
                                      names=["iso3", "year"]).to_frame(index=False)
    d = grid.merge(w, on=["iso3", "year"], how="left").sort_values(["iso3", "year"]).reset_index(drop=True)
    for c in im["wdi"].values():
        if c not in d:
            d[c] = np.nan
    d["pop_15plus"] = d["pop_total"] - d["pop_0014"]
    d["employment"] = d["emp_pop_ratio"] / 100 * d["pop_15plus"]
    d["emp_growth"] = LBP.consecutive_pct_change(d, "employment")
    d["ln_gdppc"] = np.log(d["gdppc_const"])
    d["ln_gdppc_L1"] = LBP.lag1(d, "ln_gdppc")
    d = d.merge(pan, on=["iso3", "year"], how="left").merge(idx, on=["iso3", "year"], how="left")
    names = df.drop_duplicates("iso3").set_index("iso3")["country"]
    d["country"] = d.iso3.map(names)
    for a in AREAS:
        d[f"{a}_L1"] = LBP.lag1(d, a)
        d[f"{a}_idx_L1"] = LBP.lag1(d, f"{a}_idx")
    # five-year panel via the reused builder (writes to LBP.HERE; redirected to tables/)
    LBP.PERIODS = [tuple(p) for p in im["periods_5yr"]]
    LBP.MIN_YEARS = im["min_years_5yr"]
    LBP.HERE = Path(cfg["paths"]["run_dir"]) / "tables"
    LBP.build_five_year(d)
    shutil.move(str(LBP.HERE / "ssa_efw_wdi_5yr.csv"), C.out_path(cfg, "tables", "panel_ssa_5yr_efw2026.csv"))
    d = d[d.year.between(im["year_min"], im["year_max_request"])]
    d.to_csv(C.out_path(cfg, "tables", "panel_ssa_efw2026.csv"), index=False)
    p5 = pd.read_csv(C.out_path(cfg, "tables", "panel_ssa_5yr_efw2026.csv"))
    log.info("note: the reused five-year builder prints 'last period 2020-23 has 4 years' (hard-coded message); "
             "periods used here are %s", im["periods_5yr"])
    log.info("panel: %d SSA countries, %d-%d; five-year panel %d country-periods", d.iso3.nunique(), d.year.min(),
             d.year.max(), len(p5))
    return d, p5


def main():
    cfg = C.load_config()
    log = C.get_logger("07_impact_model_efw2026")
    im, sc = cfg["impact"], cfg["scenarios"]
    reforms = sc["reforms"]
    vbook = "tables/validation_efw2026.xlsx"
    A = [f"AREA{k}_L1" for k in range(1, 6)]
    ctrl = im["controls"]

    # component codes (column set of the 2025 edition), used by gate G2 and by the 2026 baseline below; defined
    # outside the gates so that public mode has them too
    df25 = C.load_edition(cfg, "2025")
    codes = [c for c in df25.columns if c not in ("iso3", "country", "year", "region") and not c.endswith("RANK")
             and c != "1C_data"]
    prior_res = pd.read_csv(cfg["paths"]["prior_regression_results"])   # prior coefficients (public), used below
    if C.is_public(cfg):
        log.info("PUBLIC MODE: gates G1-G3 skipped. G1 re-estimates on the frozen 2025-edition panel and G3 "
                 "compares with the 2025-edition reference file (neither is distributed); G2 checks 2025-edition reference Table 3.1. The "
                 "authors' gate results are sheets V7_gate1_coefs, V7_gate2_table31 and V7_gate3_table32 of the "
                 "published validation_efw2026.xlsx.")
    else:
        # ---------------- G1: estimator reproduces previous coefficients ----------------
        prior = pd.read_csv(im["prior_panel_csv"])
        prior_res = pd.read_csv(cfg["paths"]["prior_regression_results"])
        g1 = []
        for y in im["outcomes_reference"]:
            co, meta, vc, _ = LES.fe_cluster(prior, y, A + ctrl)
            pr = prior_res[prior_res.reg_id == f"A|{y}|joint"].set_index("variable")
            for _, r in co.iterrows():
                g1.append({"outcome": y, "variable": r.variable, "coef_rerun": r.coef, "coef_prior": pr.at[r.variable, "coef"],
                           "se_rerun": r.se, "se_prior": pr.at[r.variable, "se"],
                           "abs_diff": abs(r.coef - pr.at[r.variable, "coef"])})
        g1 = pd.DataFrame(g1)
        C.write_sheet(cfg, "V7_gate1_coefs", g1, book=vbook,
                      note=f"Spec A rerun on {im['prior_panel_csv']} vs {cfg['paths']['prior_regression_results']}")
        log.info("G1: max |coef diff| %.2e, max |se diff| %.2e over %d coefficients", g1.abs_diff.max(),
                 (g1.se_rerun - g1.se_prior).abs().max(), len(g1))
        if g1.abs_diff.max() > 1e-8:
            log.error("G1 failed")
            sys.exit(1)

        # ---------------- G2: Table 3.1 deltas ----------------
        by = sc["baseline_year_2025_gate"]
        base25 = comp_frame(cfg, df25, by, "TZA")[codes]
        bench25 = benchmarks(cfg, df25, by, codes)["EAC3"]
        _, r25 = area_deltas(cfg, base25, scenario_components(cfg, base25, bench25, reforms, None, None))
        g2 = []
        for name, tgt in sc["reference_table31"].items():
            for k, v in tgt.items():
                mine = r25[name]["delta"][k]
                g2.append({"scenario": name, "area": k, "reference": v, "rebuilt": mine, "diff": round(mine, 2) - v,
                           "pass": abs(round(mine, 2) - v) <= cfg["validation"]["tolerance"]})
        g2 = pd.DataFrame(g2)
        bad = g2[~g2["pass"]]
        for _, r in bad.iterrows():
            log.warning("G2 %s Area %d: 2025-edition reference %+.2f, rebuilt with the documented rule %+.2f", r.scenario, r.area,
                        r.reference, r.rebuilt)
        expl = {("Moderate", 5): ("Not reproducible from the documented rule (half of every mapped gap gives 0.22). "
                                  "The 2025-edition reference's 0.18 equals half the gap with 5Dii (business permits) left out, although "
                                  "5Dii is in B18's full-closure effect (Table 3.4, +0.04). The documented rule is used "
                                  "here; 2025-edition reference Moderate effects are understated by this difference.")}
        g2["explanation"] = [expl.get((r.scenario, r.area), "") if not r["pass"] else "" for _, r in g2.iterrows()]
        C.write_sheet(cfg, "V7_gate2_table31", g2, book=vbook,
                      note="Scenario deltas rebuilt on the 2025 edition (2023 baseline, EAC3) vs 2025-edition reference Table 3.1")
        unexplained = bad[[(r.scenario, r.area) not in expl for _, r in bad.iterrows()]]
        log.info("G2: %d of %d area deltas reproduced; %d explained discrepancy, %d unexplained", g2["pass"].sum(), len(g2),
                 len(bad) - len(unexplained), len(unexplained))
        for (s_, a_), e in expl.items():
            if ((g2.scenario == s_) & (g2.area == a_) & ~g2["pass"]).any():
                log.warning("G2 note %s Area %d: %s", s_, a_, e)
        if len(unexplained):
            log.error("G2 failed")
            sys.exit(1)

        # ---------------- G3: Table 3.2 from previous coefficients ----------------
        vcov_prior = pd.read_csv(Path(cfg["paths"]["prior_regression_results"]).parent / "vcov_areas.csv")
        meta_prior = pd.read_csv(Path(cfg["paths"]["prior_regression_results"]).parent / "regression_meta.csv").set_index("reg_id")
        t32 = P.tables_by_number(cfg["paths"]["report_docx"])["3.2"]
        g3 = []
        for row, y in zip(t32[1:], im["outcomes_reference"]):
            for spec, suf, col_core in (("A", "_L1", True), ("B", "_Lp", False)):
                rid = f"{spec}|{y}|joint"
                pr = prior_res[prior_res.reg_id == rid].set_index("variable")
                cd = coef_dict(pr, suf)
                names = [f"AREA{k}{suf}" for k in range(1, 6)]
                V = vcov_prior[vcov_prior.reg_id == rid].pivot(index="var1", columns="var2", values="cov").loc[names, names].values
                dft = meta_prior.at[rid, "df_t"]
                for j, sname in enumerate(("Low", "Moderate", "High")):
                    core, tot, lo, hi, anysig = effects(cd, V, dft, sc["reference_table31"][sname], im["core_p"])
                    if spec == "A":
                        cell = row[1 + j]
                        dv = P.to_float(cell)
                        if dv is not None:
                            g3.append({"outcome": y, "column": f"Core: {sname}", "reference": dv, "rebuilt": core,
                                       "pass": abs(round(core, 2) - dv) <= 0.01})
                        else:
                            g3.append({"outcome": y, "column": f"Core: {sname}", "reference": cell, "rebuilt": core,
                                       "pass": (not anysig) or abs(core) < 1e-12})
                    if sname == "High":
                        cell = row[4] if spec == "A" else row[5]
                        dv = P.to_float(cell.split("[")[0])
                        g3.append({"outcome": y, "column": "Full model: High" if spec == "A" else "Five-year: High",
                                   "reference": dv, "rebuilt": tot, "pass": abs(round(tot, 2) - dv) <= 0.01})
        g3 = pd.DataFrame(g3)
        C.write_sheet(cfg, "V7_gate3_table32", g3, book=vbook,
                      note="Effects from the previous coefficients and 2025-edition reference deltas vs 2025-edition reference Table 3.2")
        log.info("G3: %d of %d Table 3.2 cells reproduced", g3["pass"].sum(), len(g3))
        for _, r in g3[~g3["pass"]].iterrows():
            log.warning("G3 %s %s: reference %s rebuilt %.3f", r.outcome, r.column, r.reference, r.rebuilt)
        if not g3["pass"].all():
            log.error("G3 failed")
            sys.exit(1)

    # ---------------- new panel + estimation ----------------
    ann, p5 = build_panel(cfg, log)
    B5 = [f"AREA{k}_Lp" for k in range(1, 6)]
    est, coef_rows = {}, []
    for y in im["outcomes"]:
        for spec, xs, data, time in (("A", A + ctrl, ann, "year"),
                                     ("A_noRents", A + ["ln_gdppc_L1", "pop_growth"], ann, "year"),
                                     ("B", B5 + ["ln_gdppc_init", "pop_growth", "nat_res_rents"], p5, "period")):
            if spec == "B" and y not in im["outcomes_reference"]:
                continue
            obs = data.dropna(subset=[y] + xs) if y in data else pd.DataFrame()
            if obs.iso3.nunique() < 10 if len(obs) else True:
                log.info("coverage %-20s spec %-9s: insufficient (%d obs, %d countries) - not estimated", y, spec,
                         len(obs), obs.iso3.nunique() if len(obs) else 0)
                continue
            try:
                co, meta, vc, used = LES.fe_cluster(data, y, xs, time=time)
            except SystemExit as e:
                log.info("coverage %-20s spec %-9s: not estimable (%s)", y, spec, e)
                continue
            est[(spec, y)] = (co.set_index("variable"), vc, meta)
            log.info("coverage %-20s spec %-9s: N=%d, countries=%d, %s %s-%s, within R2 %.3f", y, spec, meta["N"],
                     meta["countries"], time, meta["time_min"], meta["time_max"], meta["within_r2"])
            for _, r in co.iterrows():
                coef_rows.append({"spec": spec, "outcome": y, **r.to_dict(), "N": meta["N"],
                                  "countries": meta["countries"], "sample": f"{meta['time_min']}-{meta['time_max']}"})
    cdf = pd.DataFrame(coef_rows)
    # old vs new coefficient comparison (Spec A)
    oldA = prior_res[prior_res.spec == "A"][["outcome", "variable", "coef", "p"]].rename(
        columns={"coef": "coef_prior", "p": "p_prior"})
    cdf = cdf.merge(oldA, on=["outcome", "variable"], how="left") if len(cdf) else cdf
    C.write_sheet(cfg, "M7_coefficients", cdf.round(4),
                  note=f"Panel estimates, EFW 2026 edition; prior = {cfg['paths']['prior_regression_results']}")
    for y in im["outcomes_reference"]:
        co = est[("A", y)][0]
        log.info("Spec A %-13s: %s", y, "; ".join(f"A{k} {co.at[f'AREA{k}_L1', 'coef']:+.2f}"
                                                  f"{'*' if co.at[f'AREA{k}_L1', 'p'] < im['core_p'] else ''}"
                                                  for k in range(1, 6)))

    # ---------------- scenarios on 2024 baseline ----------------
    df26 = C.load_edition(cfg, "2026")
    by = sc["baseline_year"]
    base = comp_frame(cfg, df26, by, "TZA")[codes]
    benches = benchmarks(cfg, df26, by, codes)
    comp_rows = []
    phase = im["phase_in"]
    years = list(range(min(phase), im["horizon"] + 1))
    fac = [phase.get(yy, 1.0) if yy >= min(phase) else 0 for yy in years]
    fac = [phase[yy] if yy in phase else 1.0 for yy in years]
    allres, all32 = {}, {}
    area_rows = []   # M7_reform_area_deltas
    for bname, bench in benches.items():
        scen = scenario_components(cfg, base, bench, reforms, None, None)
        b_areas, res = area_deltas(cfg, base, scen)
        allres[bname] = (b_areas, res)
        for name, (vals, gdi) in scen.items():
            for rf, spec in reforms.items():
                for c in spec["components"]:
                    old_v = base["2_GDI"] if c == "GDI" else base[c]
                    new_v = gdi if c == "GDI" else vals[c]
                    comp_rows.append({"benchmark": bname, "scenario": name, "reform": rf, "component": c,
                                      "baseline_2024": old_v, "benchmark_value": 1.0 if c == "GDI" else bench[c],
                                      "scenario_value": new_v, "moved": abs(new_v - old_v) > 1e-12})
        # Table 3.1
        rows = [["Baseline (%d)" % by] + [round(b_areas["AREA2" if k == 2 else f"AREA{k}"], 2) for k in range(1, 6)] +
                [round(b_areas["SUMMARY"], 2), "—"]]
        for name in ("Low", "Moderate", "High"):
            ar = res[name]["areas"]
            rows.append([name] + [round(ar["AREA2" if k == 2 else f"AREA{k}"], 2) for k in range(1, 6)] +
                        [round(ar["SUMMARY"], 2), f"{res[name]['summary_delta']:+.2f}"])
        t31 = pd.DataFrame(rows, columns=["Scenario", "Area 1", "Area 2", "Area 3", "Area 4", "Area 5", "Summary rating",
                                          "Change in summary rating"])
        C.write_sheet(cfg, f"T3.1_{bname}", t31,
                      note=f"Table 3.1: Scenario changes in Tanzania's EFW ratings from the {by} baseline; benchmark "
                           f"{bname} ({'Kenya/Uganda/Rwanda average' if bname == 'EAC3' else 'SADC ∪ EAC top-quartile average'}). "
                           "Baseline areas recomputed from components (published summary 6.26).")
        log.info("T3.1 %s: %s", bname, "; ".join(f"{n} Δ " + " ".join(f"{res[n]['delta'][k]:+.2f}" for k in range(1, 6)) +
                                              f" summary {res[n]['summary_delta']:+.2f}" for n in res))
        # Table 3.2 + 3.3
        t32_rows, t33 = [], {}
        for y in im["outcomes"]:
            if ("A", y) not in est:
                continue
            co, vc, meta = est[("A", y)]
            cd = coef_dict(co, "_L1")
            V = vc.loc[A, A].values
            r = [OUT_LABEL[y][0]]
            core_vals = {}
            for name in ("Low", "Moderate", "High"):
                core, tot, lo, hi, anysig = effects(cd, V, meta["df_t"], res[name]["delta"], im["core_p"])
                core_vals[name] = core if anysig else np.nan
                r.append(f"{core:.2f}" if anysig else "No reliable effect")
            core, tot, lo, hi, _ = effects(cd, V, meta["df_t"], res["High"]["delta"], im["core_p"])
            r.append(f"{tot:.2f} [{lo:.2f}, {hi:.2f}]")
            if ("B", y) in est:
                cob, vcb, mb = est[("B", y)]
                cdb = coef_dict(cob, "_Lp")
                Vb = vcb.loc[B5, B5].values
                _, tb, lb, hb, _ = effects(cdb, Vb, mb["df_t"], res["High"]["delta"], im["core_p"])
                r.append(f"{tb:.2f} [{lb:.2f}, {hb:.2f}]")
            else:
                r.append("not estimated")
            if ("A_noRents", y) in est:
                con, vcn, mn = est[("A_noRents", y)]
                cdn = coef_dict(con, "_L1")
                Vn = vcn.loc[A, A].values
                cn, tn, ln_, hn, sn = effects(cdn, Vn, mn["df_t"], res["High"]["delta"], im["core_p"])
                r.append((f"{cn:.2f}" if sn else "No reliable effect") +
                         f" (N={mn['N']}, {mn['time_min']}-{mn['time_max']})")
            else:
                r.append("not estimated")
            r.append(OUT_LABEL[y][1])
            r.append(f"N={meta['N']}, {meta['countries']} countries, {meta['time_min']}-{meta['time_max']}")
            t32_rows.append(r)
            t33[y] = core_vals
        t32 = pd.DataFrame(t32_rows, columns=["Outcome", "Core: Low", "Core: Moderate", "Core: High",
                                              "Full model: High [95% CI]", "Five-year: High [95% CI]",
                                              "Extended sample, no rents control: Core High", "Unit", "Sample"])
        all32[bname] = t32
        C.write_sheet(cfg, f"T3.2_{bname}", t32,
                      note=f"Table 3.2: steady-state annual effects by scenario, benchmark {bname}. Core uses coefficients "
                           f"with p<{im['core_p']}; CI joint 95% from the clustered covariance (t(G-1)). Rows after "
                           "employment growth are additional outcomes (coverage in the log). The main specification ends in 2021 "
                           "because WDI natural resource rents end in 2021; the extended-sample column drops that "
                           "control so the sample runs to the latest WDI year.")
        gdp, emp = im["gdp_2025_usd_bn"], im["employment_m"]
        r33 = {"Increase in the level of GDP by %d" % im["horizon"]: [], "Equivalent value at 2025 GDP (US$ bn)": [],
               "Additional investment per year at full effect (US$ bn)": [], "Additional jobs by %d" % im["horizon"]: []}
        for name in ("Low", "Moderate", "High"):
            g = t33["gdppc_growth"][name]
            lvl = np.prod([1 + (0 if pd.isna(g) else g) * f / 100 for f in fac]) - 1
            inv = t33["inv_gdp"][name]
            e = t33["emp_growth"][name]
            jobs = (np.prod([1 + (0 if pd.isna(e) else e) * f / 100 for f in fac]) - 1) * emp * 1e6
            NR = "No reliable effect"
            r33["Increase in the level of GDP by %d" % im["horizon"]].append(NR if pd.isna(g) else f"{100 * lvl:.1f}%")
            r33["Equivalent value at 2025 GDP (US$ bn)"].append(NR if pd.isna(g) else f"about {lvl * gdp:.1f}")
            r33["Additional investment per year at full effect (US$ bn)"].append(
                NR if pd.isna(inv) else ("—" if inv == 0 else f"about {inv / 100 * gdp:.1f}"))
            r33["Additional jobs by %d" % im["horizon"]].append(NR if pd.isna(e) else f"about {round(jobs, -4):,.0f}")
        t33df = pd.DataFrame([[k] + v for k, v in r33.items()], columns=["Indicator", "Low", "Moderate", "High"])
        C.write_sheet(cfg, f"T3.3_{bname}", t33df,
                      note=f"Table 3.3: cumulative effects by {im['horizon']} (core estimates), benchmark {bname}; phase-in "
                           f"{phase}; GDP US${gdp}bn (2025), employment {emp}m (2025-edition reference §3.2.2).")
        # Table 3.4
        pr = per_reform(cfg, base, bench, reforms)
        for rf, v in pr.items():
            area_rows.append({"benchmark": bname, "reform": rf,
                              **{f"Area {k} delta": round(float(v["delta"][k]), 6) for k in range(1, 6)},
                              "summary_delta": round(float(v["summary_delta"]), 6)})
        coA = {y: coef_dict(est[("A", y)][0], "_L1") for y in ("gdppc_growth", "inv_gdp")}
        rows = []
        for rf, v in pr.items():
            if abs(v["summary_delta"]) < 1e-9:
                rows.append([rf, "0.00 (no gap)", "—", "—", "—"])
                continue
            dv = np.array([v["delta"][k] for k in range(1, 6)])
            out = [rf, f"{v['summary_delta']:+.2f}"]
            for y, kind in (("gdppc_growth", "core"), ("gdppc_growth", "full"), ("inv_gdp", "core")):
                b = np.array([coA[y][f"AREA{k}"]["coef"] for k in range(1, 6)])
                p = np.array([coA[y][f"AREA{k}"]["p"] for k in range(1, 6)])
                touched = dv != 0
                if kind == "core":
                    if not (p[touched] < im["core_p"]).any():
                        out.append("Not reliable" if y == "gdppc_growth" else "—")
                    else:
                        out.append(f"{float((b * (p < im['core_p'])) @ dv):.2f}".replace("-0.00", "0.00"))
                else:
                    out.append(f"{float(b @ dv) + 0.0:.2f}".replace("-0.00", "0.00"))
            rows.append(out)
        t34 = pd.DataFrame(rows, columns=["Reform (Reform Matrix reference)", "Change in summary rating",
                                          "Growth effect, core (pp)", "Growth effect, full model (pp)",
                                          "Investment effect, core (pp of GDP)"])
        C.write_sheet(cfg, f"T3.4_{bname}", t34,
                      note=f"Table 3.4: contribution of individual reforms (full gap closure), benchmark {bname}, "
                           f"{by} baseline.")
    C.write_sheet(cfg, "M7_reform_area_deltas", pd.DataFrame(area_rows),
                  note="Per-reform change in each EFW area rating and in the summary rating when the reform alone "
                       "closes its full gap to the benchmark (the basis of Table 3.4; brief Annex Table A.2). EAC3 = "
                       "Kenya/Uganda/Rwanda average, TOPQ = SADC and EAC top-quartile average; baseline year as in T3.4.")
    # ---------------- benchmark (i) vs (ii), side by side ----------------
    lab = {"EAC3": "(i) Kenya/Uganda/Rwanda average", "TOPQ": "(ii) SADC ∪ EAC top-quartile average"}
    rows = []
    b_areas = allres["EAC3"][0]
    rows.append([f"Baseline ({by})", "—"] + [round(b_areas["AREA2" if k == 2 else f"AREA{k}"], 2) for k in range(1, 6)] +
                [round(b_areas["SUMMARY"], 2), "—"])
    for name in ("Low", "Moderate", "High"):
        for bn in ("EAC3", "TOPQ"):
            ar = allres[bn][1][name]
            rows.append([name, lab[bn]] + [round(ar["areas"]["AREA2" if k == 2 else f"AREA{k}"], 2) for k in range(1, 6)] +
                        [round(ar["summary"], 2), f"{ar['summary_delta']:+.2f}"])
    C.write_sheet(cfg, "T3.1_benchmarks", pd.DataFrame(rows, columns=["Scenario", "Benchmark", "Area 1", "Area 2",
                                                                     "Area 3", "Area 4", "Area 5", "Summary rating",
                                                                     "Change in summary rating"]),
                  note=f"Table 3.1 under both benchmarks, {by} baseline. Benchmark (ii) = mean of the top quartile "
                       "(ceil 25%) of rated SADC ∪ EAC members (excl. Tanzania) on each component.")
    cols = ["Core: Low", "Core: Moderate", "Core: High", "Full model: High [95% CI]", "Five-year: High [95% CI]"]
    cmp_ = all32["EAC3"][["Outcome"] + cols].merge(all32["TOPQ"][["Outcome"] + cols + ["Unit"]], on="Outcome",
                                                     suffixes=(" (i)", " (ii)"))
    C.write_sheet(cfg, "T3.2_benchmarks", cmp_,
                  note="Table 3.2 under benchmark (i) Kenya/Uganda/Rwanda average and (ii) SADC ∪ EAC top-quartile "
                       "average; same coefficients (Spec A, EFW 2026 edition).")

    # ---------------- welfare outcomes (same specification) ----------------
    wr = []
    for y in im["welfare_outcomes"]:
        for spec in ("A", "A_noRents"):
            if (spec, y) not in est:
                wr.append({"outcome": OUT_LABEL[y][0], "spec": spec, "N": "not estimated (coverage)"})
                continue
            co, vc, meta = est[(spec, y)]
            cd = coef_dict(co, "_L1")
            V = vc.loc[A, A].values
            r = {"outcome": OUT_LABEL[y][0], "unit": OUT_LABEL[y][1],
                 "spec": "A (main)" if spec == "A" else "A without rents (extended sample)",
                 "N": meta["N"], "countries": meta["countries"], "years": f"{meta['time_min']}-{meta['time_max']}",
                 "within R2": round(meta["within_r2"], 3)}
            for k in range(1, 6):
                v = f"AREA{k}_L1"
                pv = co.at[v, "p"]
                st = "***" if pv < .01 else "**" if pv < .05 else "*" if pv < .1 else ""
                r[f"Area {k} coef (SE)"] = f"{co.at[v, 'coef']:.3f}{st} ({co.at[v, 'se']:.3f})"
            for bn in ("EAC3", "TOPQ"):
                for name in ("Low", "Moderate", "High"):
                    core, tot, lo, hi, anysig = effects(cd, V, meta["df_t"], allres[bn][1][name]["delta"], im["core_p"])
                    r[f"{name} core, {bn}"] = f"{core:.2f}" if anysig else "No reliable effect"
                _, tot, lo, hi, _ = effects(cd, V, meta["df_t"], allres[bn][1]["High"]["delta"], im["core_p"])
                r[f"High full [95% CI], {bn}"] = f"{tot:.2f} [{lo:.2f}, {hi:.2f}]"
            wr.append(r)
            log.info("welfare %-20s %-9s N=%d countries=%d %s-%s", y, spec, meta["N"], meta["countries"],
                     meta["time_min"], meta["time_max"])
    C.write_sheet(cfg, "T3.6_welfare", pd.DataFrame(wr),
                  note="New table: welfare and governance outcomes, same specification as Table 3.2 (SSA, EFW areas at "
                       "t-1, lagged log GDP pc, population growth, natural resource rents, country + year FE, SE "
                       "clustered by country). Effects under benchmarks (i) EAC3 and (ii) SADC ∪ EAC top quartile. "
                       "Sources: WDI SI.POV.DDAY, SL.TLF.0714.ZS; WGI GOV_WGI_CC.EST. *** p<0.01 ** p<0.05 * p<0.10. "
                       "Child employment data end in 2015 (thin sample: treat as indicative only).")
    C.write_sheet(cfg, "M7_scenario_components", pd.DataFrame(comp_rows).round(4),
                  note="Component-level scenario construction (reform mapping in config scenarios.reforms)")
    rents_end = int(ann.dropna(subset=["nat_res_rents"]).year.max())
    log.info("sample end: main specification limited to %d by natural resource rents (WDI); extended variant "
             "(A_noRents) runs to %s", rents_end, est[("A_noRents", "gdppc_growth")][2]["time_max"])
    log.info("STEP 7 complete")


if __name__ == "__main__":
    main()
