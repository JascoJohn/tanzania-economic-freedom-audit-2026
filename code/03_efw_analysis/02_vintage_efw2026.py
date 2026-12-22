"""
Step 2 - vintage reconciliation, EFW 2025 vs 2026 edition, 2014-2023.
Countries: Tanzania, SADC ∪ EAC and the old six comparators (all in config).
Variables: summary, ranks, areas (incl. Area 2 unadjusted and the GDI), components,
subcomponents and the 1C raw input share.

Outputs: tables/report_tables_efw2026.xlsx  T_REV (every |diff| >= threshold, flagged)
                                             T2.5 (2025-edition reference Table 2.5 + EFW 2026 edition columns)
         tables/validation_efw2026.xlsx      V2_vintage_all (every comparison), V2_vintage_summary
         logs/02_vintage_efw2026.log
"""
import numpy as np
import pandas as pd

import reference_parse_efw2026 as P
import efw_common_efw2026 as C

ID = ["iso3", "country", "year", "region"]


def ordinal(n):
    n = int(n)
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def main():
    cfg = C.load_config()
    log = C.get_logger("02_vintage_efw2026")
    thr = cfg["vintage"]["diff_threshold"]
    y0, y1 = cfg["vintage"]["years"]
    sets = C.comparator_sets(cfg)
    old6 = sum(cfg["comparators"]["old_six"].values(), [])
    countries = sorted(set(sets["SADC_EAC"]) | set(old6))
    a, b = C.load_edition(cfg, "2025"), C.load_edition(cfg, "2026")
    vars_ = [c for c in a.columns if c not in ID and c in b.columns]
    log.info("comparing %d variables for %d countries, %d-%d", len(vars_), len(countries), y0, y1)
    A = a[a.iso3.isin(countries) & a.year.between(y0, y1)].melt(id_vars=ID, value_vars=vars_, var_name="variable",
                                                                  value_name="ed2025")
    Bm = b[b.iso3.isin(countries) & b.year.between(y0, y1)].melt(id_vars=ID, value_vars=vars_, var_name="variable",
                                                                   value_name="ed2026")
    m = A.merge(Bm[["iso3", "year", "variable", "ed2026"]], on=["iso3", "year", "variable"], how="outer")
    m["diff"] = m.ed2026 - m.ed2025
    m["is_rank"] = m.variable.str.endswith("RANK")
    m["status"] = np.select(
        [m.ed2025.isna() & m.ed2026.isna(), m.ed2025.isna(), m.ed2026.isna(),
         m.is_rank & (m["diff"].abs() >= 1), ~m.is_rank & (m["diff"].abs() >= thr - 1e-9)],   # float-safe
        ["both missing", "added in 2026", "dropped in 2026", "REVISED (rank)", "REVISED"], default="unchanged")
    m["flag"] = m.status.str.startswith("REVISED") | m.status.isin(["added in 2026", "dropped in 2026"])
    m = m[m.status != "both missing"]
    rev = m[m.flag].sort_values(["iso3", "variable", "year"])
    C.write_sheet(cfg, "T_REV", rev.drop(columns=["region"]).round(4),
                  note=f"Vintage revisions EFW 2025 -> 2026 edition, {y0}-{y1}: every rating difference >= {thr} and "
                       f"every rank change, for TZA, SADC ∪ EAC and the old six comparators. Old source: "
                       f"{cfg['paths']['efw_2025']}; new: {cfg['paths']['efw_2026']}")
    C.write_sheet(cfg, "V2_vintage_all", m.drop(columns=["region"]).round(6), book="tables/validation_efw2026.xlsx")
    summ = (m.groupby(["iso3", "status"]).size().unstack(fill_value=0).reset_index())
    C.write_sheet(cfg, "V2_vintage_summary", summ, book="tables/validation_efw2026.xlsx")
    log.info("T_REV: %d flagged cells (%d countries)", len(rev), rev.iso3.nunique())
    tz = rev[rev.iso3 == "TZA"]
    for _, r in tz[tz.variable.isin(["SUMMARY", "SUMMARY_RANK", "AREA1", "AREA2", "AREA2_UNADJ", "AREA3", "AREA4",
                                     "AREA5"])].iterrows():
        log.info("  TZA %d %-12s %s -> %s (%+.3f) %s", r.year, r.variable, r.ed2025, r.ed2026, r["diff"], r.status)
    log.info("  TZA revised components: %s", ", ".join(sorted(tz[~tz.variable.str.contains("AREA|SUMMARY")].variable.unique())))
    # 1C inputs unchanged? (provenance note of 1C_reconciliation_efw2026.csv claims identical 2014-2023)
    c1 = m[(m.iso3 == "TZA") & m.variable.isin(["1C", "1C_data"])]
    log.info("TZA 1C rating and raw share 2014-2023 identical across editions: %s (max |diff| %.2e)",
             bool((c1["diff"].abs() < 1e-9).all()), c1["diff"].abs().max())

    # ---------------- Table 2.5 extended ----------------
    if C.is_public(cfg):
        log.info("PUBLIC MODE: T2.5 (Table 2.5 extended) skipped: its 2025-edition reference columns come from the 2025-edition reference file, "
                 "which is not distributed. The published sheet is in outputs/efw2026/tables/report_tables_efw2026.xlsx.")
        log.info("STEP 2 complete")
        return
    d25 = P.tables_by_number(cfg["paths"]["report_docx"])["2.5"]
    t = b[(b.iso3 == "TZA")].set_index("year")
    yl = cfg["editions"]["2026"]["last_year"]
    n_rated = int(b[b.year == yl].SUMMARY.notna().sum())
    codes = ["SUMMARY", "SUMMARY_RANK", "AREA1", "AREA2", "AREA3", "AREA4", "AREA5"]
    hdr = d25[0] + [f"EFW 2026 edition, {yl - 1} data (revised)", f"EFW 2026 edition, {yl} data"]
    rows = []
    for row, code in zip(d25[1:], codes):
        if code == "SUMMARY_RANK":
            new = [f"{ordinal(t.at[yl - 1, code])} of {n_rated} globally", f"{ordinal(t.at[yl, code])} of {n_rated} globally"]
        else:
            new = [f"{t.at[yl - 1, code]:.2f}", f"{t.at[yl, code]:.2f}"]
        rows.append(row + new)
    C.write_sheet(cfg, "T2.5", pd.DataFrame(rows, columns=hdr),
                  note="Table 2.5 extended: 2025-edition reference columns unchanged (old source: "
                       f"{cfg['paths']['report_docx']}); two columns added from the EFW 2026 edition.")
    log.info("T2.5 extended with %s", hdr[-2:])
    log.info("STEP 2 complete")


if __name__ == "__main__":
    main()
