"""
Step 1 - load and validate.
  (a) Confirm the published Tanzania anchor values (2026 edition: 2024 summary 6.26, rank 104;
      2025 edition: 2023 summary 6.27, rank 102).
  (b) Reproduce published area and summary ratings from components (and components from
      subcomponents) for Tanzania over the window of each edition; tolerance from config.
  (c) Check the aggregation rules on every rated country-year (logged only).
Outputs: tables/validation_efw2026.xlsx (sheets V1_anchor, V1_tza_reproduction, V1_rules),
         logs/01_load_validate_efw2026.log
"""
import sys

import numpy as np
import pandas as pd

import efw_common_efw2026 as C

LEVELS = ["1A", "1D", "4A", "4B", "4D", "5A", "5B", "5C", "5D",
          "AREA1", "AREA2_UNADJ", "AREA2", "AREA3", "AREA4", "AREA5", "SUMMARY"]


def main():
    cfg = C.load_config()
    log = C.get_logger("01_load_validate_efw2026")
    tol = cfg["validation"]["tolerance"]
    book = "tables/validation_efw2026.xlsx"
    anchors, repro, rules = [], [], []
    ok_all = True
    for ed in ("2025", "2026"):
        df = C.load_edition(cfg, ed)
        e, w = cfg["editions"][ed], cfg["window"][ed]
        log.info("edition %s: sheet '%s', %d rows, years %d-%d, %d columns parsed", ed, e["sheet"], len(df),
                 df.year.min(), df.year.max(), df.shape[1])
        if df.year.max() != e["last_year"]:
            log.error("edition %s: last year %d, config expects %d", ed, df.year.max(), e["last_year"])
            ok_all = False
        n_rated = df[df.year == e["last_year"]].SUMMARY.notna().sum()
        log.info("edition %s: %d jurisdictions rated in %d", ed, n_rated, e["last_year"])
        # (a) anchor
        p = cfg["validation"]["tza_published"][ed]
        t = df[(df.iso3 == "TZA") & (df.year == p["year"])].iloc[0]
        ok = abs(t.SUMMARY - p["summary"]) <= tol and int(t.SUMMARY_RANK) == p["rank"]
        anchors.append({"edition": ed, "year": p["year"], "summary_published": p["summary"],
                        "summary_file": t.SUMMARY, "rank_published": p["rank"],
                        "rank_file": int(t.SUMMARY_RANK), "n_rated": n_rated, "pass": ok})
        log.info("edition %s anchor TZA %d: summary %.2f rank %d -> %s", ed, p["year"], t.SUMMARY,
                 t.SUMMARY_RANK, "PASS" if ok else "FAIL")
        ok_all &= ok
        # (b) Tanzania reproduction
        a = C.aggregate(cfg, df)
        tz = a[(a.iso3 == "TZA") & a.year.between(w["start"], w["end"])]
        for _, r in tz.iterrows():
            for lv in LEVELS:
                pub, calc = r[lv], r[f"{lv}_calc"]
                d = abs(pub - calc) if pd.notna(pub) and pd.notna(calc) else np.nan
                passed = bool(d <= tol) if pd.notna(d) else False
                repro.append({"edition": ed, "year": int(r.year), "level": lv, "published": pub,
                              "recomputed": calc, "abs_diff": d, "pass": passed})
                if not passed:
                    log.warning("edition %s TZA %d %s: published %.4f recomputed %.4f diff %s", ed, r.year, lv,
                                pub, calc, d)
                    ok_all = False
        # (c) rules on all country-years
        allc = a[a.year >= 2000]
        for lv in LEVELS:
            d = (allc[lv] - allc[f"{lv}_calc"]).abs()
            rules.append({"edition": ed, "level": lv, "n_compared": int(d.notna().sum()),
                          "max_abs_diff": d.max(), "n_over_tol": int((d > tol).sum())})
        bad = allc[(allc.SUMMARY - allc.SUMMARY_calc).abs() > tol]
        log.info("edition %s: %d country-years (2000+) where the published summary differs from the mean of "
                 "the five published-rule areas by >%.2f (none for TZA in window); examples: %s", ed, len(bad), tol,
                 ", ".join(f"{x.iso3} {x.year}" for x in bad.head(8).itertuples()))
        g = (allc.AREA2 - C.gender_adjust(allc.AREA2_UNADJ, allc["2_GDI"])).abs()
        log.info("edition %s: gender adjustment AREA2 = AREA2_UNADJ*(1+GDI)/2 max abs error %.2e over %d obs",
                 ed, g.max(), g.notna().sum())
    rp = pd.DataFrame(repro)
    for ed in ("2025", "2026"):
        s = rp[rp.edition == ed]
        log.info("edition %s TZA reproduction: %d checks, %d pass, max diff %.2e", ed, len(s), s["pass"].sum(),
                 s.abs_diff.max())
    C.write_sheet(cfg, "V1_anchor", pd.DataFrame(anchors), book=book)
    C.write_sheet(cfg, "V1_tza_reproduction", rp, book=book)
    C.write_sheet(cfg, "V1_rules", pd.DataFrame(rules), book=book,
                  note="Aggregation rules on all rated country-years 2000+; summary exceptions are other countries "
                       "whose published summary does not equal the mean of five areas (see log).")
    log.info("STEP 1 %s", "PASSED" if ok_all else "FAILED - see warnings")
    if not ok_all:
        sys.exit(1)


if __name__ == "__main__":
    main()
