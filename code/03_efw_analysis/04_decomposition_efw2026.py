"""
Step 4 - decomposition of Tanzania's rating changes.

Area contributions to the summary change = one-fifth of each area's change (Table 2.2 rule).
Within-area contributions: component c of an area with n components present in both years
contributes delta_c / n to the area change (Area 2: scaled by the end-year gender factor
(1+GDI)/2, plus a separate GDI term U0 * delta f). Components built from subcomponents are
further split into subcomponent contributions (delta_s / n_sub / n). If the set of available
components differs between the two years, the residual is shown as a composition term so that
contributions always sum to the total. The method generalises the Area 1 rule in
Size of Government/Analysis/phase2_4_analysis.py (delta/5), which is reused unchanged for Area 1.

Gate (2025 edition, 2014-2023): area contributions vs 2025-edition reference Table 2.2, and Area 1 component
contributions 2015-2023 vs the previous output
  data/intermediate/prior_run_efw2025/04_area1_score_decomposition.csv
Then 2026 edition: 2014-2024 and 2023-2024.

Outputs: tables/report_tables_efw2026.xlsx sheets D2.2_areas, D2.2_within
         tables/validation_efw2026.xlsx sheet V4_gate_decomp
         figures/F2.2_contributions_efw2026.png/.svg
         logs/04_decomposition_efw2026.log
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import ch2_build_efw2026 as B
import reference_parse_efw2026 as P
import efw_common_efw2026 as C

PRIOR_A1 = C.load_config()["paths"]["prior_area1_decomp"]


def decompose(cfg, df, iso, y0, y1):
    a = cfg["aggregation"]
    t = df.set_index(["iso3", "year"])
    r0, r1 = t.loc[(iso, y0)], t.loc[(iso, y1)]
    areas, within = [], []
    for k in range(1, 6):
        area = f"AREA{k}"
        akey = "AREA2_UNADJ" if k == 2 else area
        comps = a["areas"][akey]
        tot_area = r1[area] - r0[area]
        areas.append({"period": f"{y0}–{y1}", "area": area, "start": r0[area], "end": r1[area],
                      "change": tot_area, "contribution_to_summary": tot_area / 5})
        present = [c for c in comps if pd.notna(r0[c]) and pd.notna(r1[c])]
        n = len(present)
        scale = (1 + r1["2_GDI"]) / 2 if k == 2 else 1.0
        acc = 0.0
        for c in present:
            dc = r1[c] - r0[c]
            contrib = scale * dc / n
            acc += contrib
            within.append({"period": f"{y0}–{y1}", "area": area, "item": c, "level": "component",
                           "start": r0[c], "end": r1[c], "change": dc, "contribution_to_area": contrib,
                           "contribution_to_summary": contrib / 5,
                           "share_of_area_change_pct": 100 * contrib / tot_area if tot_area else np.nan})
            subs = a["components_from_subcomponents"].get(c)
            if subs:
                sp = [s for s in subs if pd.notna(r0[s]) and pd.notna(r1[s])]
                sacc = 0.0
                for s in sp:
                    sc = scale * (r1[s] - r0[s]) / len(sp) / n
                    sacc += sc
                    within.append({"period": f"{y0}–{y1}", "area": area, "item": s, "level": f"subcomponent of {c}",
                                   "start": r0[s], "end": r1[s], "change": r1[s] - r0[s],
                                   "contribution_to_area": sc, "contribution_to_summary": sc / 5,
                                   "share_of_area_change_pct": 100 * sc / tot_area if tot_area else np.nan})
                if abs(sacc - contrib) > 1e-9:
                    within.append({"period": f"{y0}–{y1}", "area": area, "item": f"{c} composition",
                                   "level": f"subcomponent of {c}", "contribution_to_area": contrib - sacc,
                                   "contribution_to_summary": (contrib - sacc) / 5})
        if k == 2:
            g = r0["AREA2_UNADJ"] * ((1 + r1["2_GDI"]) / 2 - (1 + r0["2_GDI"]) / 2)
            acc += g
            within.append({"period": f"{y0}–{y1}", "area": area, "item": "Gender adjustment (GDI)",
                           "level": "adjustment", "start": r0["2_GDI"], "end": r1["2_GDI"],
                           "change": r1["2_GDI"] - r0["2_GDI"], "contribution_to_area": g,
                           "contribution_to_summary": g / 5})
        resid = tot_area - acc
        if abs(resid) > cfg["decomposition"]["sum_tolerance"]:
            within.append({"period": f"{y0}–{y1}", "area": area, "item": "Composition (components missing in one year)",
                           "level": "composition", "contribution_to_area": resid, "contribution_to_summary": resid / 5})
    s_change = r1["SUMMARY"] - r0["SUMMARY"]
    ar = pd.DataFrame(areas)
    ar = pd.concat([ar, pd.DataFrame([{"period": f"{y0}–{y1}", "area": "SUMMARY (published)", "start": r0["SUMMARY"],
                                       "end": r1["SUMMARY"], "change": s_change,
                                       "contribution_to_summary": ar.contribution_to_summary.sum()}])],
                   ignore_index=True)
    return ar, pd.DataFrame(within), s_change


def checks(log, ar, wi, s_change, tol_sum):
    ok = True
    sum_areas = ar.iloc[:-1].contribution_to_summary.sum()
    log.info("  sum of area contributions %.6f vs published summary change %.6f (diff %.4f; published summary is "
             "rounded to 2 dp)", sum_areas, s_change, sum_areas - s_change)
    if abs(sum_areas - s_change) > 0.01:
        ok = False
    for area, g in wi[wi.level.isin(["component", "adjustment", "composition"])].groupby("area"):
        tot = ar.loc[ar.area == area, "change"].iloc[0]
        s = g.contribution_to_area.sum()
        flag = abs(s - tot) <= tol_sum
        ok &= flag
        log.info("  %s: within-area contributions sum %.10f vs area change %.10f -> %s", area, s, tot,
                 "OK" if flag else "FAIL")
    return ok


def figure(cfg, ar, wi, period, stem):
    a = ar[ar.area.str.startswith("AREA")]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    cols = [cfg["figures"]["negative_color"] if v < 0 else cfg["figures"]["positive_color"]
            for v in a.contribution_to_summary]
    labels = [B.AREA_SHORT[x] for x in a.area]
    ax.barh(labels[::-1], a.contribution_to_summary.values[::-1], color=cols[::-1])
    ax.axvline(0, color="black", lw=0.8)
    for i, v in enumerate(a.contribution_to_summary.values[::-1]):
        ax.text(v + (0.005 if v >= 0 else -0.005), i, f"{v:+.2f}", va="center", ha="left" if v >= 0 else "right",
                fontsize=8)
    total = ar.iloc[-1]
    ax.set_title(f"Contribution of each area to the change in Tanzania's summary rating, {period}\n"
                 f"(summary change {total.change:+.2f})", fontsize=9)
    ax.set_xlabel("Points of the summary rating")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(C.out_path(cfg, "figures", f"{stem}_efw2026.{ext}"), dpi=cfg["figures"]["dpi"])
    plt.close(fig)


def main():
    cfg = C.load_config()
    log = C.get_logger("04_decomposition_efw2026")
    tol = cfg["validation"]["tolerance"]
    tsum = cfg["decomposition"]["sum_tolerance"]
    gate = []
    # ---------------- gate ----------------
    df25 = C.load_edition(cfg, "2025")
    y0, y1 = cfg["decomposition"]["periods_2025_gate"][0]
    ar, wi, sc = decompose(cfg, df25, "TZA", y0, y1)
    log.info("GATE 2025 edition %d-%d", y0, y1)
    ok = checks(log, ar, wi, sc, tsum)
    if C.is_public(cfg):
        log.info("PUBLIC MODE: the Table 2.2 part of the gate is skipped (it reads the 2025-edition reference file, which is not "
                 "distributed); the check against the prior run's Area 1 output still runs.")
        d22 = []
    else:
        d22 = P.tables_by_number(cfg["paths"]["report_docx"])["2.2"]
    for row, (_, r) in zip(d22[1:6], ar.iloc[:5].iterrows()):
        dv = P.parse_cell(row[4])["value"]
        passed = abs(round(r.contribution_to_summary, 2) - dv) <= tol
        rchg = round(r.end, 2) - round(r.start, 2)
        alt = round(rchg / 5, 2)
        expl = ""
        if round(r.contribution_to_summary, 2) != dv and abs(alt - dv) < 1e-9:
            expl = (f"explained: 2025-edition reference divides the change between rounded ratings ({rchg:+.2f}/5 = {alt:+.2f}); "
                    f"this run divides the unrounded change ({r.change:+.4f}/5 = {r.contribution_to_summary:+.4f})")
            log.info("gate note %s: %s", row[0], expl)
        gate.append({"check": "Table 2.2 contribution", "item": row[0], "reference": dv,
                     "recomputed": r.contribution_to_summary, "pass": passed, "explanation": expl})
        ok &= passed
    prior = pd.read_csv(PRIOR_A1)
    pr = prior[(prior.from_year == 2015) & (prior.to_year == 2023) & prior.component.isin(["1A", "1B", "1C", "1D", "1E"])]
    _, wi15, _ = decompose(cfg, df25, "TZA", 2015, 2023)
    for _, p in pr.iterrows():
        mine = wi15[(wi15.area == "AREA1") & (wi15["item"] == p.component)].contribution_to_area.iloc[0]
        passed = abs(mine - p.contribution_to_area1_change) <= 1e-4
        gate.append({"check": "Area 1 2015–2023 vs prior output", "item": p.component,
                     "reference": p.contribution_to_area1_change, "recomputed": mine, "pass": passed,
                     "prior_file": PRIOR_A1})
        ok &= passed
    gdf = pd.DataFrame(gate)
    C.write_sheet(cfg, "V4_gate_decomp", gdf, book="tables/validation_efw2026.xlsx")
    for g in gate:
        log.info("gate %-36s %-42s reference/prior %+.4f recomputed %+.4f %s", g["check"], g["item"], g["reference"],
                 g["recomputed"], "PASS" if g["pass"] else "FAIL")
    if not ok:
        log.error("GATE FAILED - stopping")
        sys.exit(1)
    log.info("GATE PASSED")

    # ---------------- 2026 edition ----------------
    df26 = C.load_edition(cfg, "2026")
    all_a, all_w = [], []
    for y0, y1 in cfg["decomposition"]["periods"]:
        log.info("2026 edition %d-%d", y0, y1)
        ar, wi, sc = decompose(cfg, df26, "TZA", y0, y1)
        if not checks(log, ar, wi, sc, tsum):
            log.error("contributions do not sum to the total for %d-%d", y0, y1)
            sys.exit(1)
        all_a.append(ar)
        all_w.append(wi)
        figure(cfg, ar, wi, f"{y0}–{y1}", f"F2.2_contributions_{y0}_{y1}")
        top = wi[wi.level == "component"].reindex(wi[wi.level == "component"].contribution_to_summary.abs()
                                                 .sort_values(ascending=False).index).head(5)
        log.info("  largest component contributions to the summary change: %s",
                 "; ".join(f"{r['item']} {r.contribution_to_summary:+.3f}" for _, r in top.iterrows()))
    A = pd.concat(all_a, ignore_index=True)
    W = pd.concat(all_w, ignore_index=True)
    C.write_sheet(cfg, "D2.2_areas", A.round(4),
                  note="Decomposition (Table 2.2 / Figure 2.2): area contribution = one-fifth of area change; "
                       "EFW 2026 edition.")
    C.write_sheet(cfg, "D2.2_within", W.round(4),
                  note="Within-area component and subcomponent contributions; contributions sum to the area change.")
    log.info("STEP 4 complete")


if __name__ == "__main__":
    main()
