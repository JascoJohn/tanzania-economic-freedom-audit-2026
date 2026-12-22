"""
Stage 3: estimation (Specs A, A-separate, A-ToT, A-noRents, B, D) and output tables.

Inputs : ssa_efw_wdi_panel.csv, ssa_efw_wdi_5yr.csv,
         data/gmm_results.csv (+ data/gmm_diagnostics.csv) if 03_estimate_gmm.R has been run
Outputs: results/all_results.csv        every coefficient of every regression
         results/regression_meta.csv    N, countries, periods, within R2, sample per regression
         results/vcov_areas.csv         covariance of the area coefficients (used by stage 4)
         regression_results.xlsx        journal-style tables, one sheet per specification
         coefficients_for_scenarios.csv main-spec beta, SE, 95% CI by outcome x area

Estimator: two-way fixed effects, by Frisch-Waugh. Time dummies are included as regressors and
all variables are demeaned within country (exact for unbalanced panels). SEs are clustered by
country with the Stata small-sample factor G/(G-1)*(N-1)/(N-K). p-values and CIs use
t(G-1). Within R2 = 1 - SSR / within-country TSS of y; time dummies count as explained, as in
Stata xtreg, fe with i.year. Singleton countries are dropped.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
RES.mkdir(exist_ok=True)

OUTCOMES = {"gdppc_growth": "GDP pc growth (%)", "inv_gdp": "Investment (% GDP)",
            "fdi_gdp": "FDI inflows (% GDP)", "exports_gdp": "Exports (% GDP)",
            "emp_growth": "Employment growth (%)†"}
AREA_LABEL = {1: "Area 1 Size of government", 2: "Area 2 Legal system & property rights",
              3: "Area 3 Sound money", 4: "Area 4 Freedom to trade", 5: "Area 5 Regulation"}
CONTROLS = ["ln_gdppc_L1", "pop_growth", "nat_res_rents"]
CONTROLS_5Y = ["ln_gdppc_init", "pop_growth", "nat_res_rents"]
CTRL_LABEL = {"ln_gdppc_L1": "log GDP pc (t-1)", "ln_gdppc_init": "log GDP pc (start of period)",
              "pop_growth": "Population growth", "nat_res_rents": "Natural resource rents",
              "tot_change": "Δ terms of trade", "lag_y": "Lagged dependent variable"}


# ---------------------------------------------------------------- estimator
def fe_cluster(df, y, xs, entity="iso3", time="year"):
    d = df.dropna(subset=[y] + xs).copy()
    while True:  # drop singleton entities
        n = d.groupby(entity)[y].transform("size")
        if (n > 1).all():
            break
        d = d[n > 1]
    td = pd.get_dummies(d[time], prefix="T", drop_first=True, dtype=float)
    X = pd.concat([d[xs].astype(float), td], axis=1)
    Y = d[y].astype(float)
    g = d[entity].values
    Xd = X - X.groupby(g).transform("mean")
    Yd = Y - Y.groupby(g).transform("mean")
    keep = Xd.columns[(Xd.abs().max() > 1e-12)]  # drop time dummies with no within variation
    dropped_x = [c for c in xs if c not in keep]
    if dropped_x:
        sys.exit(f"Regressor(s) without within variation: {dropped_x}")
    Xm, Ym = Xd[keep].values, Yd.values
    XtX_inv = np.linalg.pinv(Xm.T @ Xm)
    b = XtX_inv @ Xm.T @ Ym
    e = Ym - Xm @ b
    N, K = Xm.shape
    groups = pd.unique(g)
    G = len(groups)
    meat = np.zeros((K, K))
    for gg in groups:
        s = Xm[g == gg].T @ e[g == gg]
        meat += np.outer(s, s)
    c = G / (G - 1) * (N - 1) / (N - K - 1)
    V = c * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(V))
    tcrit = stats.t.ppf(0.975, G - 1)
    tval = b / se
    coefs = pd.DataFrame({"variable": list(keep), "coef": b, "se": se, "t": tval,
                          "p": 2 * stats.t.sf(np.abs(tval), G - 1),
                          "ci_lo": b - tcrit * se, "ci_hi": b + tcrit * se})
    coefs = coefs[~coefs.variable.str.startswith("T_")].reset_index(drop=True)
    tvals = sorted(d[time].unique())
    meta = {"N": N, "countries": G, "n_time": len(tvals), "time_min": tvals[0], "time_max": tvals[-1],
            "within_r2": 1 - (e @ e) / (Ym @ Ym), "df_t": G - 1}
    idx = [list(keep).index(x) for x in xs]
    vcov = pd.DataFrame(V[np.ix_(idx, idx)], index=xs, columns=xs)
    return coefs, meta, vcov, d


def crosscheck(df, y, xs):
    """Coefficient cross-check against linearmodels PanelOLS (two-way FE)."""
    try:
        from linearmodels.panel import PanelOLS
    except ImportError:
        return None
    d = df.dropna(subset=[y] + xs).set_index(["iso3", "year"])
    m = PanelOLS(d[y], d[xs], entity_effects=True, time_effects=True).fit(
        cov_type="clustered", cluster_entity=True)
    return m.params


# ---------------------------------------------------------------- runner
RESULTS, META, VCOV = [], [], []


def run(spec, outcome, xs, df, time, sample_note, label=None):
    coefs, meta, vcov, used = fe_cluster(df, outcome, xs, time=time)
    rid = f"{spec}|{outcome}|{label or 'joint'}"
    coefs.insert(0, "reg_id", rid)
    coefs.insert(1, "spec", spec)
    coefs.insert(2, "outcome", outcome)
    coefs.insert(3, "regressors", label or "joint")
    RESULTS.append(coefs)
    META.append({"reg_id": rid, "spec": spec, "outcome": outcome, "regressors": label or "joint",
                 **meta, "time_unit": time, "sample": sample_note,
                 "countries_list": " ".join(sorted(used.iso3.unique()))})
    v = vcov.stack().rename("cov").reset_index()
    v.columns = ["var1", "var2", "cov"]
    v.insert(0, "reg_id", rid)
    VCOV.append(v)
    return coefs, meta


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ann = pd.read_csv(HERE / "ssa_efw_wdi_panel.csv")
    p5 = pd.read_csv(HERE / "ssa_efw_wdi_5yr.csv")
    A = [f"AREA{k}_L1" for k in range(1, 6)]
    D = [f"AREA{k}_idx_L1" for k in range(1, 6)]
    B = [f"AREA{k}_Lp" for k in range(1, 6)]

    base_note = ("SSA (World Bank region) 2000-2023 grid; obs with outcome, all five areas at t-1 and "
                 "controls observed (listwise); singletons dropped; country FE + year FE; "
                 "SE clustered by country")
    for y in OUTCOMES:
        run("A", y, A + CONTROLS, ann, "year", base_note)
        for k in range(1, 6):
            run("A_sep", y, [f"AREA{k}_L1"] + CONTROLS, ann, "year",
                base_note.replace("all five areas", f"Area {k}"), label=f"AREA{k}_L1 only")
        run("A_ToT", y, A + CONTROLS + ["tot_change"], ann, "year",
            base_note + "; + Δ terms of trade (ToT index from 2005, so sample from 2006)")
        run("A_noRents", y, A + ["ln_gdppc_L1", "pop_growth"], ann, "year",
            base_note + "; natural resource rents EXCLUDED (sample can extend to 2023)")
        run("D", y, D + CONTROLS, ann, "year",
            base_note.replace("all five areas", "all five INDEX-SHEET areas"))
        run("B", y, B + CONTROLS_5Y, p5, "period",
            "Five-year periods 2000-04,05-09,10-14,15-19,20-23 (last = 4 yrs); outcome = period mean "
            "(>=3 obs yrs); areas = previous-period mean (>=3 yrs with all five areas); controls: log GDP pc "
            "in last year of previous period, period-mean pop growth and rents (rents 2020-21 only in "
            "last period); country FE + period FE; SE clustered by country")

    res = pd.concat(RESULTS, ignore_index=True)
    meta = pd.DataFrame(META)
    plab = p5.drop_duplicates("period").set_index("period")["period_label"]
    isB = meta.spec == "B"
    meta[["time_min", "time_max"]] = meta[["time_min", "time_max"]].astype(object)
    meta.loc[isB, "time_min"] = meta.loc[isB, "time_min"].map(plab)
    meta.loc[isB, "time_max"] = meta.loc[isB, "time_max"].map(plab)
    vc = pd.concat(VCOV, ignore_index=True)
    res.to_csv(RES / "all_results.csv", index=False)
    meta.to_csv(RES / "regression_meta.csv", index=False)
    vc.to_csv(RES / "vcov_areas.csv", index=False)

    # cross-check main spec against linearmodels
    worst = 0.0
    for y in OUTCOMES:
        lm = crosscheck(ann, y, A + CONTROLS)
        if lm is not None:
            mine = res[(res.spec == "A") & (res.outcome == y)].set_index("variable")["coef"]
            worst = max(worst, (mine - lm[mine.index]).abs().max())
    print(f"Cross-check vs linearmodels PanelOLS (Spec A): max |coef diff| = {worst:.2e}")

    # coefficients for scenarios
    cs = res[(res.spec == "A") & res.variable.str.startswith("AREA")].copy()
    cs["area"] = cs.variable.str.extract(r"AREA(\d)").astype(int)
    cs = cs.merge(meta[["reg_id", "N", "countries", "time_min", "time_max"]], on="reg_id")
    cs["significant_5pct"] = cs.p < 0.05
    cs = cs[["outcome", "area", "coef", "se", "ci_lo", "ci_hi", "p", "significant_5pct",
             "N", "countries", "time_min", "time_max"]].rename(
        columns={"coef": "beta", "ci_lo": "ci95_lower", "ci_hi": "ci95_upper"})
    cs.to_csv(HERE / "coefficients_for_scenarios.csv", index=False)

    write_excel(res, meta)
    console(res, meta)


# ---------------------------------------------------------------- tables
def stars(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def journal_table(res, meta, spec, areas, ctrls, time_word):
    rows = []
    for k, a in enumerate(areas, start=1):
        r1, r2 = {"": AREA_LABEL[k]}, {"": ""}
        for y, lab in OUTCOMES.items():
            x = res[(res.spec == spec) & (res.outcome == y) & (res.variable == a)]
            if len(x):
                x = x.iloc[0]
                r1[lab] = f"{x.coef:.3f}{stars(x.p)}"
                r2[lab] = f"({x.se:.3f})"
        rows += [r1, r2]
    for c in ctrls:
        r1, r2 = {"": CTRL_LABEL.get(c, c)}, {"": ""}
        for y, lab in OUTCOMES.items():
            x = res[(res.spec == spec) & (res.outcome == y) & (res.variable == c)]
            if len(x):
                x = x.iloc[0]
                r1[lab] = f"{x.coef:.3f}{stars(x.p)}"
                r2[lab] = f"({x.se:.3f})"
        rows += [r1, r2]
    foot = {"Observations": "N", "Countries": "countries", f"{time_word}": "n_time",
            "Sample": None, "Within R²": "within_r2"}
    for name, col in foot.items():
        r = {"": name}
        for y, lab in OUTCOMES.items():
            m = meta[(meta.spec == spec) & (meta.outcome == y)].iloc[0]
            if name == "Sample":
                r[lab] = f"{m.time_min}–{m.time_max}" if time_word == "Years" else \
                    f"{m.time_min} to {m.time_max}"
            elif col == "within_r2":
                r[lab] = f"{m.within_r2:.3f}"
            else:
                r[lab] = int(m[col])
        rows.append(r)
    for name in ["Country FE", f"{time_word[:-1]} FE"]:
        rows.append({"": name, **{lab: "Yes" for lab in OUTCOMES.values()}})
    return pd.DataFrame(rows)


def separate_table(res, meta):
    rows = []
    for k in range(1, 6):
        a = f"AREA{k}_L1"
        r1, r2, r3 = {"": AREA_LABEL[k] + " (alone)"}, {"": ""}, {"": "  N / countries / years"}
        for y, lab in OUTCOMES.items():
            rid = f"A_sep|{y}|{a} only"
            x = res[(res.reg_id == rid) & (res.variable == a)].iloc[0]
            m = meta[meta.reg_id == rid].iloc[0]
            r1[lab] = f"{x.coef:.3f}{stars(x.p)}"
            r2[lab] = f"({x.se:.3f})"
            r3[lab] = f"{m.N} / {m.countries} / {m.n_time} ({m.time_min}–{m.time_max})"
        rows += [r1, r2, r3]
    rows.append({"": "Controls", **{lab: "log GDP pc(t-1), pop growth, rents" for lab in OUTCOMES.values()}})
    rows.append({"": "Country FE / Year FE", **{lab: "Yes / Yes" for lab in OUTCOMES.values()}})
    return pd.DataFrame(rows)


NOTES = {
    "A": "Spec A (main). Annual two-way FE; all five EFW areas (Panel sheet, chain-linked) enter jointly at t-1.",
    "A-separate": "Spec A, each area entered alone (5 regressions per outcome); same controls and FE.",
    "A-ToT": "Sensitivity: Spec A + Δ terms of trade. ToT index available from 2005, so sample is 2006–2021.",
    "A-noRents": "Sensitivity: Spec A without natural resource rents (rents end 2021); sample can run to 2023.",
    "B": "Spec B. Five-year averages; outcome = period mean; areas = previous-period mean; country + period FE. "
         "Last period 2020–23 has 4 years.",
    "C": "Spec C. System GMM (Blundell–Bond) on five-year panel. INDICATIVE ONLY; not used for scenarios.",
    "D": "Spec D. As Spec A but with EFW Index-sheet areas (Area 2 gender-adjusted).",
}
FOOT = ("Coefficient with country-clustered SE in parentheses. *** p<0.01, ** p<0.05, * p<0.10 "
        "(t with G−1 df). † Employment growth is built from the ILO modelled employment-to-population ratio.")


def write_excel(res, meta):
    from openpyxl.styles import Alignment, Border, Font, Side
    from openpyxl.utils import get_column_letter

    A = [f"AREA{k}_L1" for k in range(1, 6)]
    sheets = {
        "A": journal_table(res, meta, "A", A, CONTROLS, "Years"),
        "A-separate": separate_table(res, meta),
        "A-ToT": journal_table(res, meta, "A_ToT", A, CONTROLS + ["tot_change"], "Years"),
        "A-noRents": journal_table(res, meta, "A_noRents", A, ["ln_gdppc_L1", "pop_growth"], "Years"),
        "B": journal_table(res, meta, "B", [f"AREA{k}_Lp" for k in range(1, 6)], CONTROLS_5Y, "Periods"),
        "C": gmm_table(),
        "D": journal_table(res, meta, "D", [f"AREA{k}_idx_L1" for k in range(1, 6)], CONTROLS, "Years"),
    }
    path = HERE / "regression_results.xlsx"
    thin = Side(style="thin")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, t in sheets.items():
            t.to_excel(xw, sheet_name=name, index=False, startrow=2)
            ws = xw.sheets[name]
            ws["A1"] = NOTES[name]
            ws["A1"].font = Font(bold=True)
            last = ws.max_row + 2
            ws.cell(row=last, column=1, value=FOOT).font = Font(italic=True, size=9)
            ws.column_dimensions["A"].width = 40
            for j in range(2, ws.max_column + 1):
                ws.column_dimensions[get_column_letter(j)].width = 24
                for i in range(3, ws.max_row + 1):
                    ws.cell(row=i, column=j).alignment = Alignment(horizontal="center")
            for j in range(1, ws.max_column + 1):
                ws.cell(row=3, column=j).border = Border(top=thin, bottom=thin)
                ws.cell(row=3, column=j).font = Font(bold=True)
        res.to_excel(xw, sheet_name="all_coefficients", index=False)
        meta.to_excel(xw, sheet_name="regression_meta", index=False)
    print("Saved", path.name)


def gmm_table():
    f = RES / "gmm_results.csv"
    if not f.exists():
        return pd.DataFrame({"": ["Pending: run 03_estimate_gmm.R once R is installed, then re-run 03_estimate.py."]})
    g = pd.read_csv(f)
    dg = pd.read_csv(RES / "gmm_diagnostics.csv")
    rows = []
    vars_ = ["lag_y"] + [f"AREA{k}" for k in range(1, 6)] + CONTROLS_5Y
    for model in g.model.unique():
        rows.append({"": f"— {model} —"})
        for v in vars_:
            r1, r2 = {"": AREA_LABEL[int(v[-1])] if v.startswith("AREA") else CTRL_LABEL.get(v, v)}, {"": ""}
            for y, lab in OUTCOMES.items():
                x = g[(g.model == model) & (g.outcome == y) & (g.variable == v)]
                if len(x):
                    x = x.iloc[0]
                    r1[lab] = f"{x.coef:.3f}{stars(x.p)}"
                    r2[lab] = f"({x.se:.3f})"
            rows += [r1, r2]
        for name, col, fmt in [("Observations", "N", "{:.0f}"), ("Countries", "countries", "{:.0f}"),
                               ("Periods", "n_periods", "{:.0f}"), ("Instruments", "n_instruments", "{:.0f}"),
                               ("AR(1) p", "ar1_p", "{:.3f}"), ("AR(2) p", "ar2_p", "{:.3f}"),
                               ("Hansen J", "hansen", "{:.2f}"), ("Hansen p", "hansen_p", "{:.3f}")]:
            r = {"": name}
            for y, lab in OUTCOMES.items():
                m = dg[(dg.model == model) & (dg.outcome == y)]
                if len(m) and pd.notna(m.iloc[0][col]):
                    r[lab] = fmt.format(m.iloc[0][col])
            rows.append(r)
    return pd.DataFrame(rows)


def console(res, meta):
    print("\n=== Regressions: N / countries / time periods ===")
    m = meta[meta.regressors == "joint"]
    print(m[["spec", "outcome", "N", "countries", "n_time", "time_min", "time_max", "within_r2"]]
          .to_string(index=False, float_format="%.3f"))
    print("\n=== Spec A (main): area coefficients (SE) ===")
    a = res[(res.spec == "A") & res.variable.str.startswith("AREA")].copy()
    a["cell"] = a.apply(lambda r: f"{r.coef:7.3f}{stars(r.p):3s} ({r.se:.3f})", axis=1)
    print(a.pivot(index="variable", columns="outcome", values="cell")[list(OUTCOMES)].to_string())


if __name__ == "__main__":
    main()
