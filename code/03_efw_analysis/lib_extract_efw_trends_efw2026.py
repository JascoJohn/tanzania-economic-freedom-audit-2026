"""
Extract Economic Freedom of the World (EFW 2025) data for Tanzania and comparators,
plus a variable-availability audit.

Usage:
    python extract_efw_trends.py --input <path/to/efotw-2025-master-index-data-for-researchers-iso.xlsx>
                                 [--outdir <dir>]

Outputs (in --outdir, default = this script's folder):
    efw_trend_extract.csv   long format, one row per observation
    efw_variable_audit.csv  one row per variable per source_type

Rules: no imputation, no interpolation, no rounding. The xlsx is opened read-only.
"""
import argparse
import os
import re
import sys

import numpy as np
import pandas as pd

COUNTRIES = ["TZA", "KEN", "UGA", "RWA", "MUS", "BWA", "NAM", "SGP", "GEO", "EST"]
YEARS = list(range(2014, 2024))
SSA_LABEL = "Sub-Saharan Africa"
TOL = 0.02

# Published EFW 2025 values for Tanzania, 2023 (validation check 1)
TZA_2023_PUBLISHED = {
    "SUMMARY": (6.27, 102), "AREA1": (5.87, 125), "AREA2": (5.22, 82),
    "AREA3": (7.92, 80), "AREA4": (5.76, 137), "AREA5": (6.60, 67),
}

ROMAN = r"(?:vii|vi|iv|v|iii|ii|i)"
CODE_RE = re.compile(rf"^([1-5])([A-H])({ROMAN})?(?=\s|$)")
# Typo tolerant: a leading capital I / lower-case l in place of the digit 1 (e.g. "IE State ownership")
CODE_TYPO_RE = re.compile(rf"^([Il])([A-H])({ROMAN})?(?=\s|$)")


def norm(s):
    return re.sub(r"\s+", " ", str(s)).strip() if s is not None and not (isinstance(s, float) and np.isnan(s)) else ""


# --------------------------------------------------------------------------------------
# SHEET AND HEADER-ROW DETECTION
# --------------------------------------------------------------------------------------
def find_header_row(raw, max_scan=20):
    """Header row = first row (within the first max_scan) that contains both an ISO-code
    cell and a Year cell."""
    for i in range(min(max_scan, len(raw))):
        cells = {norm(v).lower() for v in raw.iloc[i].tolist()}
        if any(c in ("iso_code", "iso code", "iso3", "iso") for c in cells) and "year" in cells:
            return i
    return None


def detect_sheets(book):
    """Return (index_sheet_name, panel_sheet_name or None) based on sheet names AND header content."""
    index_name = panel_name = None
    for name, raw in book.items():
        h = find_header_row(raw)
        if h is None:
            continue
        hdr = [norm(v).lower() for v in raw.iloc[h].tolist()]
        has_summary_all = any("economic freedom all areas" in c for c in hdr)
        has_components = sum(bool(CODE_RE.match(norm(v))) for v in raw.iloc[h].tolist()) > 10
        if index_name is None and (has_summary_all or has_components) and "index" in name.lower():
            index_name = name
        elif panel_name is None and "panel" in name.lower() and "summary" in hdr:
            panel_name = name
    if index_name is None:  # fallback: content-only
        for name, raw in book.items():
            h = find_header_row(raw)
            if h is not None and any("economic freedom all areas" in norm(v).lower() for v in raw.iloc[h]):
                index_name = name
                break
    return index_name, panel_name


# --------------------------------------------------------------------------------------
# COLUMN CLASSIFICATION (index sheet)
# Each header is classified from its own text; the code rows above the header (component
# codes / subcomponent codes) are used as a cross-check and override typos in the header.
# --------------------------------------------------------------------------------------
def classify_index_columns(raw, hrow):
    header = raw.iloc[hrow].tolist()
    code_rows = [raw.iloc[r].tolist() for r in range(hrow)]
    cols, id_cols, skipped = [], {}, []
    current_area = None
    for j, h in enumerate(header):
        text = "" if h is None or (isinstance(h, float) and np.isnan(h)) else str(h)
        t = norm(text)
        tl = t.lower()
        note = ""
        if not t:
            continue
        if tl == "year":
            id_cols["year"] = j; continue
        if tl in ("iso_code", "iso code", "iso3"):
            id_cols["iso3"] = j; continue
        if tl in ("countries", "country"):
            id_cols["country"] = j; continue
        if "world bank region" in tl:
            id_cols["region"] = j; continue
        if tl == "economic freedom all areas" or tl.startswith("summary"):
            cols.append(dict(col=j, code="SUMMARY", level="summary", header=text, note="")); continue
        if tl == "efw rank":
            cols.append(dict(col=j, code="SUMMARY_RANK", level="rank", header=text, note="")); continue
        m = re.match(r"^area\s*([1-5])\b(.*)$", tl)
        if m:
            a = m.group(1); rest = m.group(2)
            current_area = a
            if "rank" in rest:
                cols.append(dict(col=j, code=f"AREA{a}_RANK", level="rank", header=text, note=""))
            elif a == "2" and "without gender" in rest:
                cols.append(dict(col=j, code="AREA2_UNADJ", level="area", header=text,
                                 note="Area 2 WITHOUT gender-disparity adjustment"))
            elif a == "2" and "with gender" in rest:
                cols.append(dict(col=j, code="AREA2", level="area", header=text,
                                 note="Area 2 WITH gender-disparity adjustment"))
            else:
                cols.append(dict(col=j, code=f"AREA{a}", level="area", header=text, note=""))
            continue
        if "gender disparity index" in tl:
            cols.append(dict(col=j, code="2_GDI", level="adjustment", header=text,
                             note="Gender Disparity Index (multiplier applied to Area 2; not a component)"))
            continue
        # component / subcomponent codes
        code_above = next((norm(r[j]) for r in reversed(code_rows) if norm(r[j]) and CODE_RE.match(norm(r[j]))), "")
        m = CODE_RE.match(t)
        if not m:
            mt = CODE_TYPO_RE.match(t)
            if mt:
                fixed = "1" + mt.group(2) + (mt.group(3) or "")
                note = f"Header code typo '{mt.group(1)}{mt.group(2)}{mt.group(3) or ''}' read as {fixed}"
                if code_above and code_above != fixed:
                    note += f" (code row says {code_above})"
                m = CODE_RE.match(fixed + " x")
        if m:
            code = m.group(1) + m.group(2) + (m.group(3) or "")
            if code_above and code_above != code and len(code_above) == len(code):
                note = (note + "; " if note else "") + f"header code {code} differs from code row {code_above}; code row used"
                code = code_above
            level = "subcomponent" if m.group(3) else "component"
            if re.search(r"\s{2,}", text):
                pass  # double spaces in headers are cosmetic, kept verbatim in source_column
            cols.append(dict(col=j, code=code, level=level, header=text, note=note))
            continue
        skipped.append(text)  # 'data' (raw input values), quartile, income class, etc.
    return cols, id_cols, skipped


def classify_panel_columns(raw, hrow):
    header = raw.iloc[hrow].tolist()
    cols, id_cols, skipped = [], {}, []
    for j, h in enumerate(header):
        text = "" if h is None or (isinstance(h, float) and np.isnan(h)) else str(h)
        tl = norm(text).lower()
        if not tl:
            continue
        if tl == "year": id_cols["year"] = j
        elif tl in ("iso_code", "iso code", "iso3"): id_cols["iso3"] = j
        elif tl in ("countries", "country"): id_cols["country"] = j
        elif "world bank region" in tl: id_cols["region"] = j
        elif tl == "summary":
            cols.append(dict(col=j, code="SUMMARY", level="summary", header=text, note=""))
        elif re.fullmatch(r"area\s*[1-5]", tl):
            cols.append(dict(col=j, code=f"AREA{tl[-1]}", level="area", header=text, note=""))
        else:
            skipped.append(text)
    return cols, id_cols, skipped


# --------------------------------------------------------------------------------------
# EXTRACTION
# --------------------------------------------------------------------------------------
def sheet_frame(raw, hrow, id_cols):
    body = raw.iloc[hrow + 1:].reset_index(drop=True)
    df = pd.DataFrame({
        "iso3": body[id_cols["iso3"]].map(norm),
        "country": body[id_cols["country"]].map(norm),
        "year": pd.to_numeric(body[id_cols["year"]], errors="coerce"),
    })
    if "region" in id_cols:
        df["region"] = body[id_cols["region"]].map(norm)
    return body, df


def to_num(series, bad):
    """Numeric conversion; blanks -> NaN. Non-blank, non-numeric strings are reported, not fixed."""
    s = series.copy()
    out = pd.to_numeric(s, errors="coerce")
    odd = s[out.isna() & s.notna() & (s.map(lambda v: norm(v) != ""))]
    if len(odd):
        bad.extend(odd.map(norm).unique().tolist())
    return out


def build_long(body, ids, cols, sheet, source_type, bad):
    frames = []
    for c in cols:
        v = to_num(body[c["col"]], bad)
        f = ids[["iso3", "country", "year"]].copy()
        f["value"] = v
        f["variable_code"] = c["code"]
        f["variable_name"] = norm(c["header"])
        f["level"] = c["level"]
        f["source_type"] = source_type
        f["source_sheet"] = sheet
        f["source_column"] = c["header"]
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


OUT_COLS = ["iso3", "country", "year", "source_type", "variable_code", "variable_name", "level",
            "value", "source_sheet", "source_column"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Path to EFW master xlsx")
    ap.add_argument("--outdir", default=os.path.dirname(os.path.abspath(__file__)))
    args = ap.parse_args()

    book = pd.read_excel(args.input, sheet_name=None, header=None)  # read-only
    print(f"Sheets in workbook: {list(book)}")
    index_sheet, panel_sheet = detect_sheets(book)
    if index_sheet is None:
        sys.exit("ERROR: could not detect main EFW index sheet")

    # ---- index sheet
    raw_i = book[index_sheet]
    h_i = find_header_row(raw_i)
    cols_i, id_i, skip_i = classify_index_columns(raw_i, h_i)
    body_i, ids_i = sheet_frame(raw_i, h_i, id_i)
    bad = []
    long_i_all = build_long(body_i, ids_i, cols_i, index_sheet, "index", bad)
    print(f"[index] sheet='{index_sheet}' header row={h_i + 1} (Excel, 1-based); code rows above: 1..{h_i}")
    print(f"[index] variable columns={len(cols_i)}; skipped non-score columns: "
          f"{len(skip_i)} ({', '.join(sorted(set(skip_i)))})")
    typo_notes = [f"{c['code']}: {c['note']}" for c in cols_i if "typo" in c["note"] or "differs" in c["note"]]
    if typo_notes:
        print("[index] header fixes: " + " | ".join(typo_notes))

    # ---- panel sheet
    long_p_all = None
    if panel_sheet:
        raw_p = book[panel_sheet]
        h_p = find_header_row(raw_p)
        cols_p, id_p, skip_p = classify_panel_columns(raw_p, h_p)
        body_p, ids_p = sheet_frame(raw_p, h_p, id_p)
        long_p_all = build_long(body_p, ids_p, cols_p, panel_sheet, "panel", bad)
        print(f"[panel] sheet='{panel_sheet}' header row={h_p + 1}; vars={[c['code'] for c in cols_p]}")
    else:
        print("[panel] no panel sheet found")
    if bad:
        print(f"WARNING non-numeric cell values set to missing: {sorted(set(bad))[:10]}")

    def window(df):
        return df[df.iso3.isin(COUNTRIES) & df.year.isin(YEARS)].copy()

    long_i = window(long_i_all)
    long_p = window(long_p_all) if long_p_all is not None else None

    # duplicates check
    for nm, d in [("index", long_i), ("panel", long_p)]:
        if d is not None:
            dup = d.duplicated(["iso3", "year", "variable_code"]).sum()
            if dup:
                print(f"WARNING {nm}: {dup} duplicate country-year-variable rows")

    # ---- regional averages (from index sheet region field)
    reg = None
    reg_counts = {}
    if "region" in id_i:
        avg_codes = ["SUMMARY", "AREA1", "AREA2", "AREA2_UNADJ", "AREA3", "AREA4", "AREA5"]
        base = long_i_all[long_i_all.variable_code.isin(avg_codes) & long_i_all.year.isin(YEARS)]
        base = base.merge(ids_i[["iso3", "year", "region"]].drop_duplicates(["iso3", "year"]), on=["iso3", "year"], how="left")
        base = base[base.value.notna()]
        parts = []
        for agg_iso, agg_name, sub in [("SSA", "Sub-Saharan Africa (unweighted average)", base[base.region == SSA_LABEL]),
                                       ("WLD", "World (unweighted average)", base)]:
            g = sub.groupby(["variable_code", "variable_name", "level", "source_column", "year"])
            a = g["value"].mean().reset_index()
            n = g["value"].count().reset_index().rename(columns={"value": "n"})
            reg_counts[agg_iso] = n
            a["iso3"] = agg_iso; a["country"] = agg_name
            parts.append(a)
        reg = pd.concat(parts, ignore_index=True)
        reg["source_type"] = "regional_avg"
        reg["source_sheet"] = index_sheet
        reg["variable_name"] = reg["variable_name"] + " [unweighted mean]"
    else:
        print("[regional] no region field found - regional averages skipped")

    extract = pd.concat([d for d in [long_i, long_p, reg] if d is not None], ignore_index=True)
    extract["year"] = extract["year"].astype(int)
    lvl_order = {"summary": 0, "area": 1, "adjustment": 2, "component": 3, "subcomponent": 4, "rank": 5}
    st_order = {"index": 0, "panel": 1, "regional_avg": 2}
    code_pos = {c["code"]: k for k, c in enumerate(cols_i)}
    extract = extract.sort_values(
        by=["source_type", "iso3", "year", "variable_code"],
        key=lambda s: s.map(st_order) if s.name == "source_type" else (s.map(code_pos) if s.name == "variable_code" else s),
    )
    os.makedirs(args.outdir, exist_ok=True)
    extract[OUT_COLS].to_csv(os.path.join(args.outdir, "efw_trend_extract.csv"), index=False)

    # ----------------------------------------------------------------------------------
    # AUDIT
    # ----------------------------------------------------------------------------------
    audit_rows = []
    col_meta = {("index", c["code"]): c for c in cols_i}

    def audit_block(d, source_type, n_basis=None):
        for code, g in d.groupby("variable_code", sort=False):
            meta = g.iloc[0]
            present = g[g.value.notna()]
            row = dict(variable_code=code, variable_name=meta.variable_name, level=meta.level,
                       source_type=source_type, source_sheet=meta.source_sheet, source_column=meta.source_column)
            notes = []
            cm = col_meta.get((source_type, code))
            if cm and cm["note"]:
                notes.append(cm["note"])
            if n_basis is not None:  # regional averages: n = SSA countries averaged
                nb = n_basis[n_basis.variable_code == code].set_index("year")["n"]
                for y in YEARS:
                    row[f"n_countries_{y}"] = int(nb.get(y, 0))
                notes.append("n_countries_YYYY = number of SSA countries averaged (global n in console)")
            else:
                for y in YEARS:
                    row[f"n_countries_{y}"] = present[present.year == y].iso3.nunique()
            tza_years = sorted(present[present.iso3 == ("SSA" if n_basis is not None else "TZA")].year.astype(int).unique())
            if n_basis is not None:
                tza_years = sorted(d[(d.iso3 == "SSA") & d.value.notna()].year.astype(int).unique())
                row["tza_years_available"] = "n/a (aggregate)"
            else:
                row["tza_years_available"] = ";".join(map(str, tza_years))
            yrs = sorted(present.year.astype(int).unique())
            row["first_year"] = yrs[0] if yrs else None
            row["last_year"] = yrs[-1] if yrs else None

            # frozen flag: majority of countries with 2022 & 2023 values have identical values
            p = present.pivot_table(index="iso3", columns="year", values="value", aggfunc="first")
            frozen_c = []
            n_both = 0
            if 2022 in p.columns and 2023 in p.columns:
                both = p[[2022, 2023]].dropna()
                n_both = len(both)
                frozen_c = both.index[both[2022] == both[2023]].tolist()
            frozen = n_both > 0 and len(frozen_c) > n_both / 2
            row["frozen_flag"] = bool(frozen)
            if frozen:
                # how far back the 2023 value is repeated (median over frozen countries) - separates
                # a recent carry-forward (e.g. discontinued survey) from a policy that simply never changes
                runs = []
                for iso in frozen_c:
                    r = p.loc[iso].dropna(); n = 1
                    for y in range(2022, YEARS[0] - 1, -1):
                        if y in r.index and r[y] == r[2023]: n += 1
                        else: break
                    runs.append(n)
                med = int(np.median(runs))
                notes.append(f"2023 value repeated for median {med} yrs (back to {2024 - med})"
                             + ("; full-window constant = likely stable policy/rule, not necessarily stale data" if med == len(YEARS) else ""))
            row["frozen_countries"] = ";".join(frozen_c)

            if n_basis is None:
                complete = all(row[f"n_countries_{y}"] == len(COUNTRIES) for y in YEARS)
                if yrs == [2023]:
                    status = "2023-only"
                elif not tza_years:
                    status = "tza-missing"
                elif complete and frozen:
                    status = "frozen-2023"
                elif complete:
                    status = "complete"
                else:
                    status = "incomplete"
            else:
                status = "complete" if all(d[(d.year == y) & d.value.notna()].iso3.nunique() == 2 for y in YEARS) else "incomplete"
                if status == "complete" and frozen:
                    status = "frozen-2023"
            row["status"] = status

            # notes
            if len(present) and (present.value == 0).all():
                notes.append("all-zero series")
            if g.level.iloc[0] not in ("rank",) and len(present) and ((present.value < 0) | (present.value > 10)).any():
                notes.append("values outside 0-10")
            if yrs and yrs[0] > YEARS[0]:
                notes.append(f"series starts {yrs[0]} within window")
            if n_basis is None and len(p):
                missing_c = sorted(set(COUNTRIES) - set(p.index))
                if missing_c:
                    notes.append("no data at all for " + ",".join(missing_c))
                gaps = []
                for iso, r in p.iterrows():
                    yy = sorted(int(c) for c in r.dropna().index)
                    if yy and (yy[-1] - yy[0] + 1) != len(yy):
                        gaps.append(iso)
                if gaps:
                    notes.append("internal year gaps for " + ",".join(gaps))
                # constant over whole window (possible carry-forward)
                const = [iso for iso, r in p.iterrows() if r.dropna().nunique() == 1 and r.dropna().size >= 5]
                if const and g.level.iloc[0] != "rank":
                    notes.append("constant across all available years for " + ",".join(const))
                # series break heuristic: a year where median |change| across countries > 3x overall median and > 0.5
                if p.shape[1] >= 4 and g.level.iloc[0] != "rank":
                    dif = p.diff(axis=1).abs()
                    med_y = dif.median(axis=0, skipna=True).dropna()
                    overall = np.nanmedian(dif.values) if np.isfinite(dif.values).any() else np.nan
                    brk = [int(y) for y, m in med_y.items() if m > 0.5 and np.isfinite(overall) and m > 3 * max(overall, 1e-9)]
                    if brk:
                        notes.append("possible series break (large cross-country jump) in " + ",".join(map(str, brk)))
            row["notes"] = "; ".join(notes)
            audit_rows.append(row)

    audit_block(long_i, "index")
    if long_p is not None:
        audit_block(long_p, "panel")
    if reg is not None:
        audit_block(reg, "regional_avg", n_basis=reg_counts["SSA"])
    audit = pd.DataFrame(audit_rows)
    audit_cols = (["variable_code", "variable_name", "level", "source_type", "source_sheet", "source_column"]
                  + [f"n_countries_{y}" for y in YEARS]
                  + ["tza_years_available", "first_year", "last_year", "frozen_flag", "frozen_countries", "status", "notes"])
    audit[audit_cols].to_csv(os.path.join(args.outdir, "efw_variable_audit.csv"), index=False)

    # ----------------------------------------------------------------------------------
    # VALIDATION + CONSOLE SUMMARY
    # ----------------------------------------------------------------------------------
    print("\n=== VARIABLES EXTRACTED (index sheet) by level ===")
    print(pd.Series([c["level"] for c in cols_i]).value_counts().to_string())
    if long_p is not None:
        print(f"panel: {long_p.variable_code.nunique()} variables ({', '.join(long_p.variable_code.unique())})")

    W = long_i.pivot_table(index=["iso3", "year"], columns="variable_code", values="value", aggfunc="first")

    # Which Area 2 feeds the Summary?
    print("\n=== AREA 2 VERSION FEEDING SUMMARY ===")
    areas_other = W[["AREA1", "AREA3", "AREA4", "AREA5"]]
    res = {}
    for v in ["AREA2", "AREA2_UNADJ"]:
        m = pd.concat([areas_other, W[v]], axis=1).mean(axis=1, skipna=True)
        res[v] = (W["SUMMARY"] - m).abs()
    for v, d in res.items():
        print(f"  Summary vs mean(A1,{v},A3-A5): max|diff|={d.max():.4f}, n>{TOL}: {(d > TOL).sum()}")
    feeds = min(res, key=lambda v: res[v].max())
    differ = (W["AREA2"] - W["AREA2_UNADJ"]).abs() > 1e-9
    print(f"  -> Summary is built from {feeds}. Adjusted != unadjusted in {differ.sum()}/{differ.size} "
          f"country-years ({', '.join(sorted(set(i for i, _ in W.index[differ])))})")

    print("\n=== CHECK 1: TZA 2023 vs published EFW 2025 ===")
    ok1 = True
    for code, (score, rank) in TZA_2023_PUBLISHED.items():
        s = W.loc[("TZA", 2023), code]
        r = W.loc[("TZA", 2023), f"{code}_RANK"]
        good = round(s, 2) == score and int(r) == rank
        ok1 &= good
        print(f"  {code:8s} score={s:.6f} (pub {score:.2f}) rank={int(r)} (pub {rank}) {'PASS' if good else 'FAIL'}")
    print(f"  CHECK 1: {'PASS' if ok1 else 'FAIL'}")

    print("\n=== CHECK 2: reconstruction (tol +/-0.02) ===")
    comp_codes = {a: [c["code"] for c in cols_i if c["level"] == "component" and c["code"][0] == a] for a in "12345"}
    fails = []
    gender_explained = []
    for a in "12345":
        comps = W[[c for c in comp_codes[a] if c in W.columns]]
        recon = comps.mean(axis=1, skipna=True)
        targets = ["AREA2_UNADJ", "AREA2"] if a == "2" else [f"AREA{a}"]
        for t in targets:
            diff = (W[t] - recon)
            bad_idx = diff[diff.abs() > TOL].index
            for idx in bad_idx:
                if t == "AREA2" and abs(W.loc[idx, "AREA2_UNADJ"] - recon.loc[idx]) <= TOL:
                    gdi = W.loc[idx, "2_GDI"] if "2_GDI" in W.columns else np.nan
                    gender_explained.append((idx, W.loc[idx, t], recon.loc[idx], gdi))
                else:
                    fails.append((t, idx, W.loc[idx, t], recon.loc[idx], comps.loc[idx].notna().sum()))
    sm = W[["AREA1", feeds, "AREA3", "AREA4", "AREA5"]].mean(axis=1, skipna=True)
    sd = (W["SUMMARY"] - sm)
    for idx in sd[sd.abs() > TOL].index:
        fails.append(("SUMMARY", idx, W.loc[idx, "SUMMARY"], sm.loc[idx], W.loc[idx, ["AREA1", feeds, "AREA3", "AREA4", "AREA5"]].notna().sum()))
    print(f"  country-years checked: {len(W)}; Areas 1-5 vs component means, Summary vs mean of 5 Areas ({feeds})")
    print(f"  AREA2_UNADJ vs mean(2A-2H): {'all within tol' if not any(f[0]=='AREA2_UNADJ' for f in fails) else 'see failures'}")
    if gender_explained:
        print(f"  AREA2 (gender-adjusted) deviates from component mean in {len(gender_explained)} country-years -- "
              f"EXPLAINED by gender adjustment (unadjusted matches):")
        ge = pd.DataFrame([(iso, y, gdi, v / W.loc[(iso, y), "AREA2_UNADJ"]) for (iso, y), v, r, gdi in gender_explained],
                          columns=["iso3", "year", "gdi", "ratio"])
        for iso, g in ge.groupby("iso3"):
            print(f"    {iso} {g.year.min()}-{g.year.max()} (n={len(g)}): GDI {', '.join(f'{x:.4f}' for x in g.gdi.unique())}"
                  f" -> adj/unadj {', '.join(f'{x:.4f}' for x in g.ratio.round(4).unique())}  [adj = unadj x (1+GDI)/2]")
    if fails:
        print(f"  UNEXPLAINED FAILURES: {len(fails)}")
        for t, (iso, y), v, r, n in fails:
            print(f"    {t} {iso} {y}: reported={v:.4f} reconstructed={r:.4f} (n inputs={n})")
    print(f"  CHECK 2: {'PASS' if not fails else 'FAIL'}"
          + (" (gender-adjustment deviations noted, not errors)" if gender_explained else ""))

    # supplementary: component vs mean of its subcomponents
    sub_fail = []
    for c in cols_i:
        if c["level"] != "component":
            continue
        subs = [s["code"] for s in cols_i if s["level"] == "subcomponent" and s["code"].startswith(c["code"])]
        if not subs:
            continue
        r = W[subs].mean(axis=1, skipna=True)
        d = (W[c["code"]] - r).abs()
        for idx in d[d > TOL].index:
            sub_fail.append(f"{c['code']} {idx[0]} {idx[1]} ({W.loc[idx, c['code']]:.3f} vs {r.loc[idx]:.3f})")
    print(f"  [supplementary] components vs mean of subcomponents: {len(sub_fail)} deviations > {TOL}"
          + (": " + "; ".join(sub_fail[:15]) + (" ..." if len(sub_fail) > 15 else "") if sub_fail else ""))

    if long_p is not None:
        Pw = long_p.pivot_table(index=["iso3", "year"], columns="variable_code", values="value", aggfunc="first")
        common = Pw.index.intersection(W.index)
        print("\n=== PANEL vs INDEX (same country-years) max|diff| ===")
        print("  " + ", ".join(f"{v}={(Pw.loc[common, v] - W.loc[common, v]).abs().max():.4f}" for v in Pw.columns)
              + f"  | panel AREA2 vs index AREA2_UNADJ={(Pw.loc[common, 'AREA2'] - W.loc[common, 'AREA2_UNADJ']).abs().max():.4f}")

    print("\n=== CHECK 3: row counts ===")
    print("  by source_type: " + ", ".join(f"{k}={v}" for k, v in extract.source_type.value_counts().items()))
    rc = extract.groupby(["iso3", "source_type"]).size().unstack(fill_value=0)
    print("  " + rc.to_string().replace("\n", "\n  "))
    nonmiss = extract.value.notna().sum()
    print(f"  total rows={len(extract)} (non-missing values={nonmiss}, missing kept as blank={len(extract) - nonmiss})")

    print("\n=== AUDIT: variables with status != complete ===")
    for st, g in audit[audit.status != "complete"].groupby("status"):
        for stype, gg in g.groupby("source_type"):
            print(f"  [{st}] ({stype}, {len(gg)}): " + ", ".join(gg.variable_code))
    fr = audit[audit.frozen_flag]
    print(f"  frozen_flag TRUE (any status): {', '.join(f'{r.variable_code}({r.source_type})' for r in fr.itertuples()) or 'none'}")

    print("\n=== PANEL / REGIONAL ===")
    print(f"  panel sheet: {'found: ' + panel_sheet if panel_sheet else 'not found'}")
    if reg is not None:
        nS = reg_counts["SSA"][reg_counts["SSA"].variable_code == "SUMMARY"].set_index("year")["n"]
        nW = reg_counts["WLD"][reg_counts["WLD"].variable_code == "SUMMARY"].set_index("year")["n"]
        print(f"  regional averages: computed from '{index_sheet}' World Bank Region field "
              f"(SSA = '{SSA_LABEL}'); n countries (Summary) SSA {nS.min()}-{nS.max()}, World {nW.min()}-{nW.max()}")
    print(f"\nWrote: {os.path.join(args.outdir, 'efw_trend_extract.csv')}\n       {os.path.join(args.outdir, 'efw_variable_audit.csv')}")


if __name__ == "__main__":
    main()
