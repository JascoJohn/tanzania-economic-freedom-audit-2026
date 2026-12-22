"""
Step 3 - Chapter 2 tables.

Validation gate: build every Chapter 2 EFW table on the
2025 edition with the 2025-edition reference layout (years, old six comparators) and compare cell by cell
with 2025-edition reference (tolerance from config). Mismatches are logged and classified; the script stops
only if a mismatch cannot be explained. Then the tables are rebuilt on the 2026 edition
(window 2014-2024; component tables on the config year list plus change 2014-2024).

Outputs: tables/validation_efw2026.xlsx  sheet V3_gate_ch2 (every compared cell; authors' run only, not distributed)
         tables/report_tables_efw2026.xlsx sheets T2.1, T2.2, T2.6, T2.8, T2.10, T2.12, T2.14
         logs/03_ch2_tables_efw2026.log
"""
import re
import sys

import numpy as np
import pandas as pd

import ch2_build_efw2026 as B
import reference_parse_efw2026 as P
import efw_common_efw2026 as C


def compare(tab, ref_rows, tol, ncols=None):
    """Positional cell comparison of a built table with the 2025-edition reference rows."""
    out = []
    drows = ref_rows[1:]
    if len(drows) != len(tab.rows):
        out.append({"table": tab.name, "row": "(shape)", "column": "", "reference": len(drows), "built": len(tab.rows),
                    "status": "SHAPE"})
        return out
    for i, (r, dr) in enumerate(zip(tab.rows, drows)):
        for j, (c, dtext) in enumerate(zip(r, dr)):
            if j == 0 or (ncols and j >= ncols):
                continue
            dp = P.parse_cell(dtext)
            status, detail = "OK", ""
            if not dp:
                status = "TEXT" if dtext.strip() not in ("..", "—") else "OK"
            else:
                for key in ("value", "rank", "rank_from", "rank_to", "places"):
                    if key in dp:
                        mine = getattr(c, key)
                        if mine is None or pd.isna(mine):
                            status, detail = "MISSING", key
                            break
                        lim = 0.0 if key == "value" else 0   # exact to the printed 2 dp (tolerance logged)
                        if key == "value":
                            dif = abs(round(mine, 2) - dp[key])
                        else:
                            dif = abs(mine - dp[key])
                        if dif > lim + 1e-9:
                            alts = [(lab, x) for lab, x in (c.alt or []) if abs(round(x, 2) - dp[key]) < 1e-9]
                            if key == "value" and alts and dif <= tol + 1e-9:
                                status = "EXPLAINED"
                                detail = (f"rounding convention: built {round(mine, 2)} (difference/mean of displayed "
                                          f"values); 2025-edition reference = {dp[key]} reproduced by '{alts[0][0]}'")
                            else:
                                status, detail = "MISMATCH", f"{key}: built {mine} vs reference {dp[key]}"
                            break
            out.append({"table": tab.name, "row": r[0].text, "column": tab.header[j], "reference": dtext,
                        "built": c.text, "status": status, "detail": detail})
    return out


def build_set(cfg, ed, years_map, comps, of_n, log):
    df = C.load_edition(cfg, ed)
    d = B.Data(cfg, df)
    w = cfg["window"][ed]
    y0, y1 = w["start"], w["end"]
    tabs = {"T2.1": B.t21(d, "TZA", y0, y1, of_n), "T2.2": B.t22(d, "TZA", y0, y1)}
    for name in B.COMPONENT_TABLES:
        yrs = years_map[name] if isinstance(years_map, dict) else years_map
        tabs[name] = B.component_table(d, name, "TZA", yrs, of_n, f"{y0}–{y1}")
    if comps:
        peers = cfg["comparators"]["old_six"]
        eac, cont = peers["EAC peers"], peers["Continental benchmarks"]
        countries = ["TZA"] + eac + cont
        ssa_row = [("Sub-Saharan Africa average", d.ssa_avg)]
        tabs["T2.3"] = B.t23(d, countries, y1, ssa_row)
        tabs["T2.4"] = B.t24_old(d, "TZA", y1, [("EAC", eac), ("Continental", cont)])
        for name, (title, spec, ssa_kinds) in B.INDICATOR_SPECS.items():
            avg = [("Sub-Saharan Africa average", d.ssa_avg, ssa_kinds)] if ssa_kinds else []
            tabs[name] = B.indicator_table(d, name, title, countries, y1, y0, spec(y1, y0), avg)
    return d, tabs


def gate_ch2(cfg, ref, docx_path, tol, of_n, log):
    """Gate: the 2025 edition rebuilt in 2025-edition reference layout must reproduce 2025-edition reference (2025-edition reference file needed)."""
    # ---------------- gate on the 2025 edition ----------------
    _, gate_tabs = build_set(cfg, "2025", cfg["component_table_years"]["2025"], True, of_n, log)
    rows = []
    for name, tab in gate_tabs.items():
        num = name[1:]
        ncols = 5 if name == "T2.9" else None          # 2.9 col 6 is the WJP index (not EFW)
        res = compare(tab, ref[num], tol, ncols)
        rows += res
        bad = [r for r in res if r["status"] not in ("OK", "EXPLAINED")]
        for r in res:
            if r["status"] == "EXPLAINED":
                log.info("gate %s | %s | %s | %s", name, r["row"], r["column"], r["detail"])
        log.info("gate %s: %d cells compared, %d not OK", name, len(res), len(bad))
        for b in bad:
            log.warning("gate %s | %s | %s | reference '%s' built '%s' | %s %s", name, b["row"], b["column"],
                        b["reference"], b["built"], b["status"], b.get("detail", ""))
    g = pd.DataFrame(rows)
    # classification of mismatches (explanations recorded in config-free code comments + log)
    g["explained"] = g.status.isin(["OK", "EXPLAINED"])
    g["explanation"] = np.where(g.status.eq("EXPLAINED"), g.detail, "")
    # Rule: 2025-edition reference '0.00' printed for a change whose unrounded value rounds to ±0.00 is equal (handled by tol).
    # Any remaining mismatch is unexplained unless listed below after inspection.
    EXPLAINED = []  # none needed: the first gate run reproduced every 2025-edition reference cell (log, 24-10-2026)
    for i, r in g[~g.explained].iterrows():
        for (tb, row, col, why) in EXPLAINED:
            if r.table == tb and r.row == row and r.column == col:
                g.loc[i, ["explained", "explanation"]] = [True, why]
    C.write_sheet(cfg, "V3_gate_ch2", g, book="tables/validation_efw2026.xlsx",
                  note=f"Gate: 2025 edition rebuilt in 2025-edition reference layout vs {docx_path} (tolerance {tol})")
    n_bad = (~g.explained).sum()
    log.info("GATE: %d cells, %d OK, %d explained mismatches, %d unexplained", len(g), g.status.eq("OK").sum(),
             (g.explained & ~g.status.eq("OK")).sum(), n_bad)
    if n_bad:
        log.error("GATE FAILED: unexplained mismatches - stopping before the 2026 run")
        sys.exit(1)


def main():
    cfg = C.load_config()
    log = C.get_logger("03_ch2_tables_efw2026")
    tol = cfg["validation"]["tolerance"]
    of_n = cfg["validation"]["n_rated_label"]
    docx_path = cfg["paths"]["report_docx"]
    PUB = C.is_public(cfg)
    ref = {} if PUB else P.tables_by_number(docx_path)
    if PUB:
        log.info("PUBLIC MODE: the Chapter 2 gate (2025 edition vs 2025-edition reference) is skipped: "
                 "it compares with the 2025-edition reference file, which is not distributed. The authors' gate result "
                 "(709 cells: 704 exact, 5 explained) is in docs/methodology/methods_log_efw2026.md.")
    else:
        gate_ch2(cfg, ref, docx_path, tol, of_n, log)

    # ---------------- 2026 edition ----------------
    _, tabs = build_set(cfg, "2026", cfg["component_table_years"]["2026"], False, of_n, log)
    for name, tab in tabs.items():
        C.write_sheet(cfg, name, tab.frame(), note=f"Table {name[1:]}: {tab.title}. {tab.note}".strip())
        log.info("wrote %s (%d rows)", name, len(tab.rows))
    log.info("STEP 3 complete")


if __name__ == "__main__":
    main()
