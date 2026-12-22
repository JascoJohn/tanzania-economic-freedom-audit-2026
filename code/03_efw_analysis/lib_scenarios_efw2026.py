"""
Stage 4: translate the pre-computed Tanzania reform scenarios (changes in EFW area ratings
from the 2023 baseline) into outcome changes. Applies estimated coefficients; nothing is
re-estimated here.

Inputs : results/all_results.csv, results/vcov_areas.csv, results/regression_meta.csv,
         results/gmm_diagnostics.csv (optional, console only)
Outputs: scenario_effects.xlsx, results/scenario_effects_long.csv, results_summary.md,
         console summary

Effect = sum_k beta_k * dAREAk, for three coefficient sets:
  A  main spec (Panel sheet, annual)  - headline
  D  Index-sheet areas (annual)       - the shocks were computed on the index-sheet scale
  B  five-year averages               - robustness
Range ("CI-bound range") = sum_k beta_k^lo * dAREAk .. sum_k beta_k^hi * dAREAk, as requested.
Because every dAREAk >= 0, this is the sum of the per-area 95% bounds; it ignores the
covariance between coefficients and is wider than a joint CI. The joint 95% CI of the total
(delta method, t(G-1)) is reported alongside.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
RES = HERE / "results"

SCENARIOS = {  # change in Tanzania's area ratings from 2023 baseline (index-sheet scale)
    "Low":      {1: 0.00, 2: 0.09, 3: 0.00, 4: 0.28, 5: 0.00},
    "Moderate": {1: 0.13, 2: 0.25, 3: 1.25, 4: 0.61, 5: 0.18},
    "High":     {1: 0.26, 2: 0.51, 3: 1.25, 4: 1.22, 5: 0.44},
}
SETS = {"A": ("A — main (Panel sheet, annual)", "_L1"),
        "D": ("D — Index sheet (annual)", "_idx_L1"),
        "B": ("B — five-year averages", "_Lp")}
OUTCOMES = {"gdppc_growth": ("GDP per capita growth", "pp of annual growth"),
            "inv_gdp": ("Investment / GDP", "pp of GDP"),
            "fdi_gdp": ("FDI inflows / GDP", "pp of GDP"),
            "exports_gdp": ("Exports / GDP", "pp of GDP"),
            "emp_growth": ("Employment growth (modelled ILO)", "pp of annual employment growth")}
AREA_NAME = {1: "Size of government", 2: "Legal system & property rights", 3: "Sound money",
             4: "Freedom to trade", 5: "Regulation"}


def sig_label(p):
    if p < 0.01:
        return "significant (1%)"
    if p < 0.05:
        return "significant (5%)"
    if p < 0.10:
        return "NOT significant at 5% (10% only)"
    return "NOT significant"


def compute():
    res = pd.read_csv(RES / "all_results.csv")
    vc = pd.read_csv(RES / "vcov_areas.csv")
    meta = pd.read_csv(RES / "regression_meta.csv").set_index("reg_id")
    rows = []
    for spec, (spec_lab, suf) in SETS.items():
        for y, (ylab, unit) in OUTCOMES.items():
            rid = f"{spec}|{y}|joint"
            r = res[res.reg_id == rid].set_index("variable")
            V = vc[vc.reg_id == rid].pivot(index="var1", columns="var2", values="cov")
            m = meta.loc[rid]
            names = [f"AREA{k}{suf}" for k in range(1, 6)]
            for sc, dk in SCENARIOS.items():
                d = np.array([dk[k] for k in range(1, 6)])
                for k, v in zip(range(1, 6), names):
                    b = r.loc[v]
                    rows.append({"coef_set": spec_lab, "spec": spec, "outcome": ylab, "unit": unit,
                                 "scenario": sc, "component": f"Area {k} {AREA_NAME[k]}",
                                 "delta_area": dk[k], "beta": b.coef, "beta_se": b.se, "beta_p": b.p,
                                 "effect": b.coef * dk[k], "range_lo": b.ci_lo * dk[k],
                                 "range_hi": b.ci_hi * dk[k], "joint_ci_lo": np.nan, "joint_ci_hi": np.nan,
                                 "significance": sig_label(b.p) if dk[k] else "no shock",
                                 "N": m.N, "countries": m.countries,
                                 "sample": f"{m.time_min}-{m.time_max}"})
                beta = r.loc[names, "coef"].values
                Vk = V.loc[names, names].values
                tot = beta @ d
                se = np.sqrt(d @ Vk @ d)
                tcrit = stats.t.ppf(0.975, m.df_t)
                p = 2 * stats.t.sf(abs(tot / se), m.df_t) if se > 0 else np.nan
                rows.append({"coef_set": spec_lab, "spec": spec, "outcome": ylab, "unit": unit,
                             "scenario": sc, "component": "TOTAL", "delta_area": np.nan,
                             "beta": np.nan, "beta_se": se, "beta_p": p, "effect": tot,
                             "range_lo": (r.loc[names, "ci_lo"].values @ d),
                             "range_hi": (r.loc[names, "ci_hi"].values @ d),
                             "joint_ci_lo": tot - tcrit * se, "joint_ci_hi": tot + tcrit * se,
                             "significance": sig_label(p), "N": m.N, "countries": m.countries,
                             "sample": f"{m.time_min}-{m.time_max}"})
    return pd.DataFrame(rows), res, meta


def a_vs_d(res):
    rows = []
    for y, (ylab, _) in OUTCOMES.items():
        for k in (1, 5):
            a = res[(res.reg_id == f"A|{y}|joint") & (res.variable == f"AREA{k}_L1")].iloc[0]
            d = res[(res.reg_id == f"D|{y}|joint") & (res.variable == f"AREA{k}_idx_L1")].iloc[0]
            # material = the coefficient itself differs: a sign flip where either estimate is
            # significant at 10%, or a gap larger than one SE of the main (A) estimate
            reasons = []
            if np.sign(a.coef) != np.sign(d.coef) and min(a.p, d.p) < 0.10:
                reasons.append("sign differs")
            if abs(a.coef - d.coef) > a.se:
                reasons.append("gap > 1 SE(A)")
            rows.append({"outcome": ylab, "area": k, "beta_A": a.coef, "se_A": a.se, "p_A": a.p,
                         "beta_D": d.coef, "se_D": d.se, "p_D": d.p, "diff": d.coef - a.coef,
                         "material": bool(reasons), "why": "; ".join(reasons),
                         "5% verdict differs": (a.p < 0.05) != (d.p < 0.05)})
    return pd.DataFrame(rows)


def stability(res):
    """Sign/significance of each area across the FE specifications."""
    specs = {"A": "_L1", "A_sep": "_L1", "A_ToT": "_L1", "A_noRents": "_L1", "B": "_Lp", "D": "_idx_L1"}
    rows = []
    for y, (ylab, _) in OUTCOMES.items():
        for k in range(1, 6):
            r = {"outcome": ylab, "area": f"{k} {AREA_NAME[k]}"}
            signs, sig10 = [], 0
            for s, suf in specs.items():
                rid = f"{s}|{y}|" + (f"AREA{k}_L1 only" if s == "A_sep" else "joint")
                x = res[(res.reg_id == rid) & (res.variable == f"AREA{k}{suf}")].iloc[0]
                star = "***" if x.p < .01 else "**" if x.p < .05 else "*" if x.p < .1 else ""
                r[s] = f"{x.coef:.2f}{star}"
                signs.append(np.sign(x.coef))
                sig10 += x.p < 0.10
            pa = res[(res.reg_id == f"A|{y}|joint") & (res.variable == f"AREA{k}_L1")].iloc[0].p
            same = len(set(signs)) == 1
            r["same sign in all 6"] = same
            r["# specs p<0.10"] = sig10
            r["verdict"] = ("robust" if pa < 0.05 and same and sig10 >= 4 else
                            "suggestive" if pa < 0.10 and same else
                            "fragile" if pa < 0.10 else "not significant")
            rows.append(r)
    return pd.DataFrame(rows)


def write_summary(stab, avd, eff):
    L = ["# Results summary (plain language)\n",
         "Specs compared: A (main, annual two-way FE, Panel sheet), A_sep (each area alone), "
         "A_ToT (+ terms of trade, 2006–21), A_noRents (no rents, to 2023), B (five-year averages), "
         "D (Index-sheet areas). Stars: *** p<0.01, ** p<0.05, * p<0.10.\n",
         "Verdict rule: **robust** = p<0.05 in A, same sign in all six specs and p<0.10 in at least four; "
         "**suggestive** = p<0.10 in A with the same sign everywhere; **fragile** = p<0.10 in A but the "
         "sign flips somewhere; otherwise **not significant**.\n",
         stab.to_markdown(index=False), "\n"]
    for v in ["robust", "suggestive", "fragile"]:
        s = stab[stab.verdict == v]
        L.append(f"- **{v.capitalize()}**: " + ("; ".join(f"{r.area} → {r.outcome}" for _, r in s.iterrows())
                                                  if len(s) else "none"))
    L.append(f"- All other outcome × area pairs ({(stab.verdict == 'not significant').sum()} of {len(stab)}) "
             "are not significant at 10% in the main specification.\n")
    L.append("## Panel sheet (A) vs Index sheet (D): Areas 1 and 5\n")
    L.append("Flagged as **material** if the coefficient itself differs: a sign flip where either estimate is "
             "significant at 10%, or a gap larger than one SE of the A estimate. `5% verdict differs` is shown "
             "separately: it marks cases where nearly identical estimates fall on opposite sides of p = 0.05.\n")
    L.append(avd.to_markdown(index=False, floatfmt=".3f") + "\n")
    mat = avd[avd.material]
    L.append("**Flag (material):** " + ("; ".join(f"Area {r.area} → {r.outcome} ({r.why})" for _, r in mat.iterrows())
                                        if len(mat) else "no material differences.") + "\n")
    inf = avd[avd["5% verdict differs"]]
    L.append("**5% verdict differs:** " + ("; ".join(f"Area {r.area} → {r.outcome} (p_A={r.p_A:.3f}, p_D={r.p_D:.3f})"
                                                     for _, r in inf.iterrows()) if len(inf) else "none") + "\n")
    L += gmm_section(stab)
    (HERE / "results_summary.md").write_text("\n".join(L), encoding="utf-8")


def gmm_section(stab):
    """Spec C (system GMM) summary: diagnostics and comparison with the FE results. Indicative only."""
    L = ["## System GMM (Spec C): indicative only, not used for scenarios\n"]
    fr, fd = RES / "gmm_results.csv", RES / "gmm_diagnostics.csv"
    if not (fr.exists() and fd.exists()):
        L.append("Not run: run `03_estimate_gmm.R` (needs R), then re-run 03 and 04.\n")
        return L
    g, dg = pd.read_csv(fr), pd.read_csv(fd)
    two, one = "two-step (Windmeijer SE)", "one-step (robust SE)"
    ylab = {k: v[0] for k, v in OUTCOMES.items()}
    star = lambda p: "***" if p < .01 else "**" if p < .05 else "*" if p < .1 else ""

    L.append("Blundell–Bond system GMM (`plm::pgmm`) on the five-year panel. The lagged outcome and the "
             "previous-period area averages are treated as endogenous; instruments are lags 2–3, collapsed. "
             "Controls are treated as exogenous, and period dummies are included. The two-step model "
             "(Windmeijer-corrected SE) is the reference; one-step (robust SE) is shown for comparison. "
             "With at most four outcome periods per country, these estimates are imprecise and the "
             "specification tests have low power.\n")

    # diagnostics
    rows = []
    for _, r in dg.iterrows():
        rows.append({"outcome": ylab[r.outcome], "model": r.model.split(" (")[0],
                     "N": r.N, "countries": r.countries, "periods": r.periods,
                     "instruments": r.n_instruments,
                     "instr ≤ countries": "yes" if r.n_instruments <= r.countries else "NO",
                     "AR(1) p": f"{r.ar1_p:.3f}", "AR(2) p": f"{r.ar2_p:.3f}",
                     "Hansen J (df)": f"{r.hansen:.2f} ({r.hansen_df:.0f})", "Hansen p": f"{r.hansen_p:.3f}",
                     "AR(2) ok (p≥0.10)": "yes" if r.ar2_p >= 0.10 else "NO",
                     "Hansen ok (p≥0.10)": "yes" if r.hansen_p >= 0.10 else "NO"})
    L.append("### Diagnostics\n")
    L.append(pd.DataFrame(rows).to_markdown(index=False) + "\n")
    d2 = dg[dg.model == two]
    fail_h = [ylab[o] for o in d2[d2.hansen_p < 0.10].outcome]
    fail_ar2 = [ylab[o] for o in d2[d2.ar2_p < 0.10].outcome]
    weak_ar1 = [ylab[o] for o in d2[d2.ar1_p >= 0.05].outcome]
    L.append(f"- **Instrument count:** {int(d2.n_instruments.max())}, below the number of countries "
             f"({int(d2.countries.min())}–{int(d2.countries.max())}) in every equation.")
    L.append("- **AR(2), two-step:** " + ("no evidence of second-order serial correlation in any equation."
                                         if not fail_ar2 else "rejected (p<0.10) for " + ", ".join(fail_ar2) + "."))
    L.append("- **AR(1), two-step:** the expected first-order correlation is not significant at 5% for "
             + (", ".join(weak_ar1) if weak_ar1 else "none") + ". This is a sign of low power with four periods.")
    L.append("- **Hansen, two-step:** " + ("instrument validity is not rejected in any equation."
                                          if not fail_h else "instrument validity is **rejected** (p<0.10) for "
                                          + ", ".join(fail_h) + ", so that equation should not be read even as a "
                                          "cross-check. The other equations pass."))
    L.append("- **One-step:** the one-step Hansen statistic is not robust to heteroskedasticity, so it rejects "
             "more often; it is shown for completeness.\n")

    # coefficients vs FE
    res = pd.read_csv(RES / "all_results.csv")
    rows, flips, agree = [], [], []
    for y in OUTCOMES:
        for k in range(1, 6):
            a = res[(res.reg_id == f"A|{y}|joint") & (res.variable == f"AREA{k}_L1")].iloc[0]
            c2 = g[(g.model == two) & (g.outcome == y) & (g.variable == f"AREA{k}")].iloc[0]
            c1 = g[(g.model == one) & (g.outcome == y) & (g.variable == f"AREA{k}")].iloc[0]
            v = stab[(stab.outcome == ylab[y]) & stab.area.str.startswith(f"{k} ")].iloc[0].verdict
            same = np.sign(a.coef) == np.sign(c2.coef)
            rows.append({"outcome": ylab[y], "area": f"{k} {AREA_NAME[k]}",
                         "A (FE)": f"{a.coef:.2f}{star(a.p)}", "FE verdict": v,
                         "C two-step": f"{c2.coef:.2f}{star(c2.p)} ({c2.se:.2f})",
                         "C one-step": f"{c1.coef:.2f}{star(c1.p)} ({c1.se:.2f})",
                         "same sign as A": "yes" if same else "NO"})
            if v != "not significant":
                (agree if same else flips).append((ylab[y], k, a.coef, c2.coef, c2.p, v))
    L.append("### Area coefficients: GMM vs main FE specification\n")
    L.append(pd.DataFrame(rows).to_markdown(index=False) + "\n")
    lag = g[(g.model == two) & (g.variable == "lag_y")]
    L.append("Lagged dependent variable (two-step): " + "; ".join(
        f"{ylab[r.outcome]} {r.coef:.2f}{star(r.p)}" for _, r in lag.iterrows()) + ".\n")

    L.append("### What the GMM adds\n")
    L.append("- **FE results that the GMM supports (same sign):** " + ("; ".join(
        f"Area {k} → {o} (FE {fa:.2f}, GMM {fc:.2f}, p={pc:.2f})" for o, k, fa, fc, pc, _ in agree) or "none") + ".")
    L.append("- **FE results whose sign flips under GMM:** " + ("; ".join(
        f"Area {k} → {o} (FE {fa:.2f}, GMM {fc:.2f}, p={pc:.2f})" for o, k, fa, fc, pc, _ in flips) or "none") + ".")
    c2sig = g[(g.model == two) & g.variable.str.startswith("AREA") & (g.p < 0.05)]
    new = []
    for _, r in c2sig.iterrows():
        a = res[(res.reg_id == f"A|{r.outcome}|joint") & (res.variable == f"{r.variable}_L1")].iloc[0]
        caveat = "; **equation fails Hansen**" if ylab[r.outcome] in fail_h else ""
        new.append(f"{r.variable.replace('AREA', 'Area ')} → {ylab[r.outcome]} (GMM {r.coef:.2f}, p={r.p:.3f}; "
                   f"FE {a.coef:.2f}, p={a.p:.2f}{caveat})")
    L.append("- **Significant at 5% in two-step GMM:** " + ("; ".join(new) or "none") + ".")
    L.append("- **Reading:** the GMM is too imprecise and unstable to confirm or overturn the FE results. "
             "Where the GMM and FE disagree, the FE estimates remain the basis for the scenarios, as decided. "
             "GMM coefficients are not used in `scenario_effects.xlsx`.\n")
    return L


def write_excel(eff, avd, stab):
    from openpyxl.styles import Font, PatternFill
    piv_rows = []
    for (spec, y, sc), g in eff[eff.component == "TOTAL"].groupby(["coef_set", "outcome", "scenario"], sort=False):
        t = g.iloc[0]
        piv_rows.append({"coef_set": spec, "outcome": y, "unit": t.unit, "scenario": sc,
                         "point": round(t.effect, 3),
                         "CI-bound range": f"[{t.range_lo:.2f}, {t.range_hi:.2f}]",
                         "joint 95% CI": f"[{t.joint_ci_lo:.2f}, {t.joint_ci_hi:.2f}]",
                         "total significance": t.significance, "N": t.N, "countries": t.countries,
                         "sample": t["sample"]})
    summ = pd.DataFrame(piv_rows)
    shocks = pd.DataFrame(SCENARIOS).T
    shocks.columns = [f"ΔArea{k}" for k in shocks.columns]
    notes = pd.DataFrame({"Notes": [
        "Effects are changes in the outcome relative to what it would otherwise be, associated with the "
        "scenario's change in Tanzania's EFW area ratings (from the 2023 baseline), using SSA panel coefficients.",
        "Units: GDP pc growth and employment growth in percentage points of the annual growth rate; investment, "
        "FDI and exports in percentage points of GDP.",
        "Annual specs (A, D): effect on the outcome one year after the rating change (areas enter at t-1).",
        "Five-year spec (B): effect on the average outcome over the following five-year period.",
        "Point = sum_k beta_k * dAREAk. CI-bound range = sum of per-area 95% CI bounds times the shocks, as "
        "requested; it ignores coefficient covariance and is conservative. Joint 95% CI = delta method using the "
        "clustered covariance matrix, t(G-1).",
        "Every component is computed, including non-significant ones; see the 'significance' column.",
        "Scenario shocks are on the Index-sheet scale. Set A uses Panel-sheet (chain-linked) coefficients; set D "
        "uses Index-sheet coefficients and matches the scale of the shocks.",
        "GMM (Spec C) coefficients are NOT used (indicative only).",
        "Employment growth is built from the ILO modelled employment-to-population ratio.",
    ]})
    path = HERE / "scenario_effects.xlsx"
    red = PatternFill("solid", fgColor="FDE9E7")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        notes.to_excel(xw, sheet_name="README", index=False)
        shocks.to_excel(xw, sheet_name="shocks")
        summ.to_excel(xw, sheet_name="summary_totals", index=False)
        for spec, (lab, _) in SETS.items():
            e = eff[eff.spec == spec].drop(columns=["coef_set", "spec"])
            e.to_excel(xw, sheet_name=f"{spec}_by_area", index=False)
            ws = xw.sheets[f"{spec}_by_area"]
            sig_col = list(e.columns).index("significance") + 1
            for i in range(2, ws.max_row + 1):
                c = ws.cell(row=i, column=sig_col)
                if str(c.value).startswith("NOT"):
                    for j in range(1, ws.max_column + 1):
                        ws.cell(row=i, column=j).fill = red
                if ws.cell(row=i, column=3).value == "TOTAL":
                    for j in range(1, ws.max_column + 1):
                        ws.cell(row=i, column=j).font = Font(bold=True)
        avd.to_excel(xw, sheet_name="A_vs_D_area1_5", index=False)
        stab.to_excel(xw, sheet_name="stability", index=False)
        for ws in xw.sheets.values():
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 22
    print("Saved", path.name)


def console(eff, res, meta, avd, stab):
    print("\n" + "=" * 100 + "\nFINAL SUMMARY\n" + "=" * 100)
    m = meta.reset_index()
    print("\n[1] N / countries / time per regression (joint-area specs; A_sep in results/regression_meta.csv)")
    j = m[m.regressors == "joint"][["spec", "outcome", "N", "countries", "n_time", "time_min", "time_max",
                                     "within_r2"]]
    print(j.to_string(index=False, float_format="%.3f"))
    s = m[m.spec == "A_sep"]
    print(f"    A_sep: N {s.N.min()}–{s.N.max()}, countries {s.countries.min()}–{s.countries.max()}, "
          f"years {s.time_min.min()}–{s.time_max.max()}")
    print("\n[2] Main spec (A): area coefficients, clustered SE in parentheses")
    a = res[(res.spec == "A") & res.variable.str.startswith("AREA")].copy()
    a["cell"] = a.apply(lambda r: f"{r.coef:6.2f}{'***' if r.p < .01 else '**' if r.p < .05 else '*' if r.p < .1 else '':3s}({r.se:.2f})", axis=1)
    print(a.pivot(index="variable", columns="outcome", values="cell")[list(OUTCOMES)].to_string())
    print("\n    Stability verdicts (non-'not significant' only):")
    print(stab[stab.verdict != "not significant"][["outcome", "area", "A", "A_sep", "A_ToT", "A_noRents", "B", "D",
                                                    "verdict"]].to_string(index=False))
    print("\n[3] GMM diagnostics (Spec C)")
    f = RES / "gmm_diagnostics.csv"
    if f.exists():
        print(pd.read_csv(f).to_string(index=False, float_format="%.3f"))
    else:
        print("    NOT RUN: R not installed. Run `Rscript 03_estimate_gmm.R` then re-run 03 and 04.")
    print("\n[4] Scenario effects: TOTAL, point [CI-bound range] {joint 95% CI}; n.s. = total not significant at 5%")
    t = eff[eff.component == "TOTAL"].copy()
    t["cell"] = t.apply(lambda r: f"{r.effect:6.2f} [{r.range_lo:6.2f},{r.range_hi:6.2f}] "
                                  f"{{{r.joint_ci_lo:.2f},{r.joint_ci_hi:.2f}}}"
                                  f"{'' if r.beta_p < .05 else ' n.s.'}", axis=1)
    for spec, (lab, _) in SETS.items():
        print(f"\n  {lab}")
        tt = t[t.spec == spec].pivot(index="outcome", columns="scenario", values="cell")
        print(tt[["Low", "Moderate", "High"]].reindex([v[0] for v in OUTCOMES.values()]).to_string())
    print("\n[5] A vs D (Areas 1 and 5): material differences flagged")
    print(avd[["outcome", "area", "beta_A", "p_A", "beta_D", "p_D", "material", "why", "5% verdict differs"]]
          .to_string(index=False, float_format="%.3f"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    eff, res, meta = compute()
    eff.to_csv(RES / "scenario_effects_long.csv", index=False)
    avd = a_vs_d(res)
    stab = stability(res)
    write_excel(eff, avd, stab)
    write_summary(stab, avd, eff)
    console(eff, res, meta, avd, stab)


if __name__ == "__main__":
    main()
