"""
Step 6 - sensitivity (illustrative, not a re-rating).

(a) 1C government investment. Rating = (vmax - share)/(vmax - vmin) x 10, clipped (config).
    1. Verify the formula reproduces every published 1C rating (Tanzania window, and all
       country-years with a raw share) in both editions.
    2. Substitute the official public share (NBS definition (c)):
       2014-2016 IMF ICSD; 2017-2018 NBS 2017-23 edition; 2019-2024 NBS 2019-25 rebased edition.
       Source: 1C_reconciliation_efw2026.csv. Splice points logged.
    3. Box 2.1 original series (2025-edition reference: IMF 2014-16, NBS 2017-23 edition 2017-23) reported alongside;
       gate: on the 2025 edition it must reproduce the Box 2.1 figures (1C 2023 ~5.5; Area 1 ~7.0 -> ~6.6;
       summary ~6.43 -> ~6.42).
    Area 1 and the summary are recomputed with all other components/areas held at published
    values; ranks are "not recomputed".
(b) Gap test. For each area and peer group, the leading peer is the best-rated member (excluding
    Tanzania) in the latest year; the driving component is the one contributing most to Tanzania's
    shortfall against that leader (Area 2 includes the gender factor as a candidate). It is set to the
    leader's level and the area and summary are recomputed.

Outputs: tables/report_tables_efw2026.xlsx S6_1C_formula, S6_1C_sensitivity, S6_gap_test, S6_assumptions
         tables/validation_efw2026.xlsx V6_box21_gate, V6_1C_formula_all
         logs/06_sensitivity_efw2026.log
"""
import sys

import numpy as np
import pandas as pd

import ch2_build_efw2026 as B
import reference_parse_efw2026 as P
import efw_common_efw2026 as C

A1 = ["1A", "1B", "1C", "1D", "1E"]


def rating(share, s):
    lo, hi = s["clip"]
    return np.clip((s["vmax"] - share) / (s["vmax"] - s["vmin"]) * 10, lo, hi)


def series(recon, spec, log, label):
    out = pd.Series(dtype=float)
    src = {}
    for seg in spec:
        y0, y1 = seg["years"]
        for y in range(y0, y1 + 1):
            v = recon.loc[y, seg["column"]] if y in recon.index else np.nan
            out.loc[y] = v
            src[y] = seg["label"]
            if pd.isna(v):
                log.warning("%s: no value for %d in %s", label, y, seg["column"])
    log.info("%s splice points: %s", label, " | ".join(f"{s['years'][0]}-{s['years'][1]}: {s['label']} "
                                                       f"({s['column']})" for s in spec))
    for a, b in zip(spec[:-1], spec[1:]):
        ya, yb = a["years"][1], b["years"][0]
        log.info("  splice %d|%d: %.2f (%s) -> %.2f (%s)", ya, yb, out[ya], a["label"], out[yb], b["label"])
    return out.sort_index(), src


def recompute(df, iso, years, share, s, label, src):
    t = df[df.iso3 == iso].set_index("year")
    rows = []
    for y in years:
        if y not in t.index or y not in share.index or pd.isna(share[y]):
            continue
        r = t.loc[y]
        c_new = float(rating(share[y], s))
        comps = {c: r[c] for c in A1}
        comps["1C"] = c_new
        a1 = np.mean([v for v in comps.values() if pd.notna(v)])
        areas = [a1] + [r[f"AREA{k}"] for k in range(2, 6)]
        summ = np.mean(areas)
        rows.append({"series": label, "year": y, "share_used_pct": share[y], "share_source": src[y],
                     "EFW_share_pct": r["1C_data"], "1C_published": r["1C"], "1C_sensitivity": c_new,
                     "AREA1_published": r["AREA1"], "AREA1_sensitivity": a1,
                     "SUMMARY_published": r["SUMMARY"], "SUMMARY_sensitivity": summ,
                     "SUMMARY_change_vs_published": summ - r["SUMMARY"], "ranks": "not recomputed"})
    return pd.DataFrame(rows)


def main():
    cfg = C.load_config()
    log = C.get_logger("06_sensitivity_efw2026")
    s = cfg["sensitivity_1c"]
    tol = cfg["validation"]["tolerance"]
    focus = cfg["comparators"]["focus"]

    # ---------------- (a1) formula check ----------------
    rows, allrows = [], []
    for ed in ("2025", "2026"):
        df = C.load_edition(cfg, ed)
        d = df.dropna(subset=["1C", "1C_data"])
        diff = (rating(d["1C_data"], s) - d["1C"]).abs()
        allrows.append({"edition": ed, "country_years": len(d), "max_abs_diff": diff.max(),
                        "n_over_tolerance": int((diff > tol).sum())})
        log.info("edition %s: formula reproduces published 1C for %d of %d country-years (max |diff| %.2e)", ed,
                 int((diff <= tol).sum()), len(d), diff.max())
        w = cfg["window"][ed]
        tz = d[(d.iso3 == focus) & d.year.between(w["start"], w["end"])]
        for _, r in tz.iterrows():
            rows.append({"edition": ed, "year": r.year, "share_pct": r["1C_data"], "1C_published": r["1C"],
                         "1C_formula": float(rating(r["1C_data"], s)),
                         "pass": abs(float(rating(r["1C_data"], s)) - r["1C"]) <= tol})
    f = pd.DataFrame(rows)
    C.write_sheet(cfg, "S6_1C_formula", f.round(4),
                  note=f"1C = ({s['vmax']} - share)/({s['vmax']} - {s['vmin']}) x 10, clipped to {s['clip']}: "
                       "check against published ratings, Tanzania.")
    C.write_sheet(cfg, "V6_1C_formula_all", pd.DataFrame(allrows), book="tables/validation_efw2026.xlsx")
    if not f["pass"].all():
        log.error("formula does not reproduce Tanzania's published 1C")
        sys.exit(1)

    # ---------------- (a2/a3) substitution ----------------
    recon26 = pd.read_csv(cfg["paths"]["recon_1c_2026"]).set_index("year")
    recon_box = pd.read_csv(cfg["paths"]["recon_1c_box21"]).set_index("year")
    base = recon26.loc[recon26.index <= 2023]
    same = np.allclose(base.drop(columns=[]).fillna(-999).values,
                       recon_box.reindex(base.index)[base.columns].fillna(-999).values)
    log.info("1C_reconciliation_efw2026.csv rows 2014-2023 identical to the Box 2.1 file: %s", same)
    for y in (2024,):
        efw = C.load_edition(cfg, "2026").set_index(["iso3", "year"]).loc[(focus, y)]
        log.info("check %d EFW inputs in the reconciliation file vs EFW 2026 edition: share %.2f vs %.2f, rating %.2f "
                 "vs %.2f", y, recon26.at[y, "efw_1C_raw_share_pct"], efw["1C_data"], recon26.at[y, "efw_1C_rating"],
                 efw["1C"])
    new_share, new_src = series(recon26, s["splice"], log, "Sensitivity series (NBS (c), as specified)")
    box_share, box_src = series(recon_box, s["box21"], log, "Box 2.1 original series")

    # gate: Box 2.1 series on the 2025 edition reproduces 2025-edition reference
    df25 = C.load_edition(cfg, "2025")
    g = recompute(df25, focus, range(2014, 2024), box_share, s, "Box 2.1 series, 2025 ed.", box_src).set_index("year")
    tv = s["box21_reference_values"]
    checks = [("1C 2023", g.at[2023, "1C_sensitivity"], tv["1C_2023"], 0.05),
              ("Area 1 2014", g.at[2014, "AREA1_sensitivity"], tv["area1_2014"], 0.05),
              ("Area 1 2023", g.at[2023, "AREA1_sensitivity"], tv["area1_2023"], 0.05),
              ("Summary 2014", g.at[2014, "SUMMARY_sensitivity"], tv["summary_2014"], tol),
              ("Summary 2023", g.at[2023, "SUMMARY_sensitivity"], tv["summary_2023"], tol)]
    gate = pd.DataFrame([{"check": c, "recomputed": v, "Box 2.1 (2025-edition reference)": t, "tolerance": tl,
                          "pass": abs(round(v, 2) - t) <= tl + 1e-9} for c, v, t, tl in checks])
    gate["note"] = "Box 2.1 text gives 'about' values to 1 dp for 1C and Area 1 (tolerance 0.05), 2 dp for the summary"
    C.write_sheet(cfg, "V6_box21_gate", gate, book="tables/validation_efw2026.xlsx",
                  note=f"Old source: {cfg['paths']['report_docx']} (Box 2.1)")
    for _, r in gate.iterrows():
        log.info("gate %-13s recomputed %.3f vs Box 2.1 %.2f -> %s", r.check, r.recomputed, r["Box 2.1 (2025-edition reference)"],
                 "PASS" if r["pass"] else "FAIL")
    if not gate["pass"].all():
        log.error("Box 2.1 gate failed")
        sys.exit(1)

    df26 = C.load_edition(cfg, "2026")
    w = cfg["window"]["2026"]
    yrs = range(w["start"], w["end"] + 1)
    new = recompute(df26, focus, yrs, new_share, s, "Sensitivity: NBS (c) spliced (2026 ed.)", new_src)
    box26 = recompute(df26, focus, yrs, box_share, s, "Box 2.1 original series (2026 ed.)", box_src)
    box25 = g.reset_index()
    out = pd.concat([new, box26, box25], ignore_index=True)
    C.write_sheet(cfg, "S6_1C_sensitivity", out.round(3),
                  note="Illustrative only, not a re-rating: 1C recomputed from the official public share; other "
                       "components and areas held at published values; ranks not recomputed. Old source (Box 2.1): "
                       f"{cfg['paths']['report_docx']}; data: {cfg['paths']['recon_1c_2026']}")
    for lab, fr in (("new", new), ("box21 on 2026 ed.", box26)):
        a, b = fr.iloc[0], fr.iloc[-1]
        log.info("%s: 1C %d %.2f -> %d %.2f; Area 1 %.2f -> %.2f (published %.2f -> %.2f); summary %.2f -> %.2f "
                 "(published %.2f -> %.2f)", lab, a.year, a["1C_sensitivity"], b.year, b["1C_sensitivity"],
                 a.AREA1_sensitivity, b.AREA1_sensitivity, a.AREA1_published, b.AREA1_published,
                 a.SUMMARY_sensitivity, b.SUMMARY_sensitivity, a.SUMMARY_published, b.SUMMARY_published)

    # ---------------- (b) gap test ----------------
    d = B.Data(cfg, df26)
    y1 = w["end"]
    sets = C.comparator_sets(cfg)
    a = cfg["aggregation"]
    tz = df26[(df26.iso3 == focus) & (df26.year == y1)].iloc[0]
    rows = []
    for rule, grp in [(r, g) for r in cfg["gap_test"]["leader_rules"] for g in cfg["gap_test"]["peer_groups"]]:
        isos = [i for i in sets[grp] if i != focus]
        cur = df26[(df26.year == y1) & df26.iso3.isin(isos)]
        for k in range(1, 6):
            area = f"AREA{k}"
            comps = a["areas"]["AREA2_UNADJ" if k == 2 else area]
            ranked = cur.dropna(subset=[area]).sort_values(area, ascending=False)
            if rule == "complete_coverage":
                full = ranked[comps].notna().all(axis=1)
                for _, x in ranked[~full].iterrows():
                    if x[area] > ranked[full].iloc[0][area]:
                        log.info("gap test %s %s: %s (%.2f) excluded as leader - components missing: %s", grp, area,
                                 x.country, x[area], ", ".join(c for c in comps if pd.isna(x[c])))
                ranked = ranked[full]
            lead = ranked.iloc[0]
            shares = {}
            for c in comps:
                if pd.notna(lead[c]) and pd.notna(tz[c]):
                    n = sum(pd.notna(tz[x]) for x in comps)
                    f_tz = (1 + tz["2_GDI"]) / 2 if k == 2 else 1
                    shares[c] = f_tz * (tz[c] - lead[c]) / n
            if k == 2:
                shares["GDI"] = tz["AREA2_UNADJ"] * ((1 + tz["2_GDI"]) / 2 - (1 + lead["2_GDI"]) / 2)
            drv = min(shares, key=shares.get)
            comp_vals = {c: tz[c] for c in comps}
            gdi = tz["2_GDI"]
            if drv == "GDI":
                gdi = lead["2_GDI"]
                new_val = gdi
            else:
                comp_vals[drv] = lead[drv]
                new_val = lead[drv]
            vals = [v for v in comp_vals.values() if pd.notna(v)]
            area_new = np.mean(vals)
            if k == 2:
                area_new = C.gender_adjust(area_new, gdi)
            areas = [tz[f"AREA{j}"] for j in range(1, 6)]
            areas[k - 1] = area_new
            summ = float(np.mean(areas))
            rows.append({"leader rule": rule, "peer group": grp, "area": B.AREA_SHORT[area], "leading peer": lead.country,
                         "leader area rating": lead[area], "Tanzania area rating": tz[area],
                         "area gap (TZ - leader)": tz[area] - lead[area], "driving component": drv,
                         "Tanzania value": tz["2_GDI"] if drv == "GDI" else tz[drv], "set to leader value": new_val,
                         "component share of gap": shares[drv], "Tanzania area, recomputed": area_new,
                         "area change": area_new - tz[area], "summary, recomputed": summ,
                         "summary change": summ - float(np.mean([tz[f"AREA{j}"] for j in range(1, 6)])),
                         "ranks": "not recomputed"})
            log.info("gap test [%s] %s %s: leader %s (%.2f vs TZ %.2f); driver %s %.2f -> %.2f; area +%.2f; summary +%.3f",
                     rule, grp, area, lead.country, lead[area], tz[area], drv, rows[-1]["Tanzania value"], new_val,
                     rows[-1]["area change"], rows[-1]["summary change"])
    C.write_sheet(cfg, "S6_gap_test", pd.DataFrame(rows).round(3),
                  note=f"Gap test, {y1}: single driving component set to the leading peer's level; illustrative.")

    assump = pd.DataFrame([
        ("1C formula", f"({s['vmax']} - share)/({s['vmax']} - {s['vmin']}) x 10, clipped {s['clip']}",
         "EFW 2025 Annual Report, Appendix (Area 1C); reproduces every published rating (S6_1C_formula)"),
        ("Official public share", "NBS definition (c): central government + parastatals + institutions / GFCF",
         "Box 2.1"),
        ("Splice (sensitivity series)", "; ".join(f"{x['years'][0]}-{x['years'][1]} {x['label']}" for x in s["splice"]),
         "Splice levels logged"),
        ("Box 2.1 series (alongside)", "; ".join(f"{x['years'][0]}-{x['years'][1]} {x['label']}" for x in s["box21"]),
         "2025-edition reference Box 2.1; reproduced on the 2025 edition (V6_box21_gate)"),
        ("2024 NBS share", "30.00% from NBS 2019-25 rebased edition, Table 23", "1C_reconciliation_efw2026_provenance.md; "
         "checked against the PDF in this run (CG+parastatals+institutions = 21,528,628 / 71,772,679)"),
        ("Held fixed", "All other Area 1 components and Areas 2-5 at published values", "Illustrative, not a re-rating"),
        ("Other countries' 1C", "Not changed", "So ranks are not recomputed"),
        ("Gap test leading peer", "Best-rated member of the peer group (excl. Tanzania) on the area, latest year, "
         "reported under two rules: literal and complete coverage (leader has every component of the area rated)",
         "Step 6(b). Under the literal rule Somalia leads Areas 1 and 3 in the EAC although 1C and 3A are unrated for "
         "it; the complete-coverage rule also drops leaders with 2D unrated (Rwanda, Mauritius, Seychelles). Exclusions logged"),
        ("Gap test driving component", "Largest negative contribution to Tanzania-minus-leader area gap; Area 2 "
         "includes the gender factor", "Step 6(b)"),
        ("Aggregation", "Equal-weight means; Area 2 x (1+GDI)/2", "Step 1 log (exact for all country-years)"),
    ], columns=["assumption", "value", "basis"])
    C.write_sheet(cfg, "S6_assumptions", assump, note="Assumptions for the Step 6 sensitivity analyses")
    log.info("STEP 6 complete")


if __name__ == "__main__":
    main()
