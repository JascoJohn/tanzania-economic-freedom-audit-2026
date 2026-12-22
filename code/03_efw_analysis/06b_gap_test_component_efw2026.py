"""
Step 6(b) revision - gap test with a component-level leader rule.

For each area, every component (and, for Area 2, the gender factor) is a candidate. Its leading peer
is the best-rated SADC ∪ EAC member (excluding Tanzania) on that specific component, among members
with the component rated in the latest year. The driving component is the candidate with the largest
contribution to Tanzania's shortfall against those component-level leaders
((leader value - Tanzania value) / n, scaled by (1+GDI)/2 for Area 2). It is set to its leader's value
and the area and summary are recomputed; ranks not recomputed.

Only the gap test is rerun: the 1C sensitivity and Steps 1-5 are not re-executed.
The previous two variants (area-level leader: literal and complete coverage) are moved from
report_tables_efw2026.xlsx (S6_gap_test) to validation_efw2026.xlsx (V6_gap_test_area_leader).

Outputs: report_tables_efw2026.xlsx S6_gap_test (replaced), S6_assumptions (gap-test rows updated)
         validation_efw2026.xlsx V6_gap_test_area_leader
         logs/06b_gap_test_component_efw2026.log
"""
import numpy as np
import pandas as pd

import ch2_build_efw2026 as B
import efw_common_efw2026 as C


def main():
    cfg = C.load_config()
    log = C.get_logger("06b_gap_test_component_efw2026")
    gt = cfg["gap_test"]
    focus = cfg["comparators"]["focus"]
    y1 = cfg["window"]["2026"]["end"]
    rpath = C.out_path(cfg, cfg["tables_xlsx"])

    # move the previous variants to the validation workbook (once)
    xl = pd.ExcelFile(rpath)
    if "S6_gap_test" in xl.sheet_names:
        old = pd.read_excel(rpath, "S6_gap_test", header=1)
        if "leader rule" in old.columns:
            C.write_sheet(cfg, "V6_gap_test_area_leader", old, book="tables/validation_efw2026.xlsx",
                          note="Superseded gap-test variants (area-level leader: literal and complete coverage), "
                               "kept for reference; replaced by the component-level rule on 24-10-2026.")
            log.info("moved %d rows of the area-leader variants to validation_efw2026.xlsx", len(old))

    df = C.load_edition(cfg, "2026")
    names = df.drop_duplicates("iso3").set_index("iso3")["country"]
    members = [i for i in C.comparator_sets(cfg)[gt["component_rule_group"]] if i != focus]
    cur = df[(df.year == y1) & df.iso3.isin(members)].set_index("iso3")
    unrated = sorted(set(members) - set(cur.index))
    for i in unrated:
        log.info("excluded from all components: %s - not in the %d EFW ratings (unrated)", i, y1)
    tz = df[(df.iso3 == focus) & (df.year == y1)].iloc[0]
    a = cfg["aggregation"]
    rows, cand_rows = [], []
    for k in range(1, 6):
        area = f"AREA{k}"
        comps = a["areas"]["AREA2_UNADJ" if k == 2 else area]
        n = sum(pd.notna(tz[c]) for c in comps)
        f_tz = (1 + tz["2_GDI"]) / 2 if k == 2 else 1.0
        cands = {}
        for c in comps + (["2_GDI"] if k == 2 else []):
            if pd.isna(tz[c]):
                log.info("%s %s: not rated for Tanzania - not a candidate", area, c)
                continue
            col = cur[c]
            miss = sorted(col[col.isna()].index)
            if miss:
                log.info("%s %s: excluded (component not rated in %d): %s", area, c, y1,
                         ", ".join(f"{names[i]} ({i})" for i in miss))
            rated = col.dropna().sort_values(ascending=False)
            lead_iso, lead_val = rated.index[0], rated.iloc[0]
            ties = list(rated[rated == lead_val].index)
            if c == "2_GDI":
                share = tz["AREA2_UNADJ"] * ((1 + tz["2_GDI"]) / 2 - (1 + lead_val) / 2)
            else:
                share = f_tz * (tz[c] - lead_val) / n
            cands[c] = (share, lead_iso, lead_val, ties, len(rated))
            cand_rows.append({"area": B.AREA_SHORT[area], "candidate": c, "Tanzania value": tz[c],
                              "leading peer": names[lead_iso], "tied leaders": "; ".join(names[t] for t in ties),
                              "leader value": lead_val, "members rated": len(rated),
                              "contribution to shortfall": share})
        drv = min(cands, key=lambda c: cands[c][0])
        share, lead_iso, lead_val, ties, nrated = cands[drv]
        vals = {c: tz[c] for c in comps}
        gdi = tz["2_GDI"]
        if drv == "2_GDI":
            gdi = lead_val
        else:
            vals[drv] = lead_val
        new_area = float(np.mean([v for v in vals.values() if pd.notna(v)]))
        if k == 2:
            new_area = C.gender_adjust(new_area, gdi)
        areas = [tz[f"AREA{j}"] for j in range(1, 6)]
        base_sum = float(np.mean(areas))
        areas[k - 1] = new_area
        summ = float(np.mean(areas))
        rows.append({"area": B.AREA_SHORT[area], "driving component": "GDI" if drv == "2_GDI" else drv,
                     "Tanzania value": tz[drv], "leading peer (component level)": names[lead_iso],
                     "tied leaders": "; ".join(names[t] for t in ties) if len(ties) > 1 else "",
                     "leader value": lead_val, "members rated on component": nrated,
                     "contribution to shortfall": share, "Tanzania area, published": tz[area],
                     "Tanzania area, recomputed": new_area, "area change": new_area - tz[area],
                     "summary, recomputed": summ, "summary change": summ - base_sum, "ranks": "not recomputed"})
        log.info("%s: driver %s %.2f -> %.2f (leader %s%s, %d members rated); area %+.2f; summary %+.3f", area,
                 drv, tz[drv], lead_val, names[lead_iso], f", tied with {len(ties) - 1} more" if len(ties) > 1 else "",
                 nrated, new_area - tz[area], summ - base_sum)
    C.write_sheet(cfg, "S6_gap_test", pd.DataFrame(rows).round(3),
                  note=f"Gap test, {y1}, component-level leader rule: for each area the component contributing most to "
                       "Tanzania's shortfall against the best-rated SADC ∪ EAC member on that component is set to that "
                       "member's level; illustrative, ranks not recomputed. Candidates in S6_gap_candidates.")
    C.write_sheet(cfg, "S6_gap_candidates", pd.DataFrame(cand_rows).round(3),
                  note="All candidate components with their component-level leaders (SADC ∪ EAC, excl. Tanzania)")
    # assumptions: replace the gap-test rows
    asm = pd.read_excel(rpath, "S6_assumptions", header=1)
    asm = asm[~asm.assumption.str.startswith("Gap test")]
    asm = pd.concat([asm, pd.DataFrame([
        ("Gap test leading peer", "Component level: best-rated SADC ∪ EAC member (excl. Tanzania) on the component "
         "being substituted, among members with that component rated in the latest year; ties listed",
         "Exclusions logged (06b log). Area-level variants kept in validation_efw2026.xlsx"),
        ("Gap test driving component", "Largest contribution to Tanzania's shortfall against the component-level "
         "leaders; Area 2 includes the gender factor (GDI) as a candidate", "Step 6(b)")],
        columns=["assumption", "value", "basis"])], ignore_index=True)
    C.write_sheet(cfg, "S6_assumptions", asm, note="Assumptions for the Step 6 sensitivity analyses")
    log.info("STEP 6(b) revision complete")


if __name__ == "__main__":
    main()
