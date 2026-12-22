"""
efw_benchmark.py  (v2 — CSV support + folder auto-scan)
------------------------------------------------------
Purpose-built companion to legal_lit_analysis.py for your EFW indicator
data. Handles BOTH .csv and .xlsx (auto-detected by file extension) —
if your files are one-year-per-CSV (economicdata2013-2013.csv ...
economicdata2023-2023.csv) plus one master .xlsx, this script reads all
of them and stitches them into one panel automatically.

These are STRUCTURED INDICATOR DATA, not prose — sentence-level keyword
coding (what legal_lit_analysis.py does) is the wrong method for them.
This script does the right kind of extraction instead: it pulls
Tanzania's and your comparator countries' Area 2 (Legal System &
Property Rights) scores, sub-components, and rank, across whatever years
are in your file(s), into three clean CSV tables you can drop straight into:
  - Section 6 (Trend Analysis 2015-2026)   -> efw_trend_tanzania.csv
  - Section 7 (Comparative Benchmarking)   -> efw_comparator_benchmark.csv
  - Section 7 headline table               -> efw_comparator_latest_snapshot.csv

WHY A SEPARATE SCRIPT (worth stating in your methodology section):
Qualitative content coding and quantitative indicator extraction are
different analytical operations requiring different tools. Keeping them
in separate scripts, with separate outputs, makes the audit trail
cleaner: anyone reviewing your methodology can see exactly which numbers
came from a keyword-coded evidence bank versus a direct spreadsheet
pull — no ambiguity about what technique produced what figure.

INSTALL:
    pip install openpyxl pandas

HOW TO RUN — explicit files:
    python efw_benchmark.py --xlsx "economicdata2022-2022.csv" --xlsx "efotw-2025-master-index-data-for-researchers-iso.xlsx" --countries "Tanzania,Kenya,Rwanda,Uganda,Mauritius,Botswana" --output "analysis_output"

HOW TO RUN — auto-discover an entire folder of yearly files (RECOMMENDED
for yearly CSVs plus a master file):
    python efw_benchmark.py --dir "<corpus folder>" --countries "Tanzania,Kenya,Rwanda,Uganda,Mauritius,Botswana" --output "<output folder>"

    --dir scans the folder for any .csv/.xlsx whose filename contains
    "economicdata", "efotw", or "efw" (case-insensitive) and reads all
    of them. You can also mix --dir with explicit --xlsx entries.

WHAT IT ASSUMES ABOUT YOUR FILE LAYOUT:
This script was written against the header layout confirmed from your
uploaded 2022 EFW sample: a merged-cell "Area" header row, a sub-code row
(1A, 1B... 2A, 2B...), and the REAL column header row directly below
containing plain-English column names like "Countries", "Year",
"Judicial independence", "Legal System & Property Rights", etc. It
auto-detects the real header row by searching for the row containing the
literal cell "Countries" — if your master-2025 file has a different
layout, the script will print an error telling you which row it searched
and you can adjust HEADER_SEARCH_LIMIT below.
"""

import argparse
import os
import sys

try:
    import pandas as pd
except ImportError:
    pd = None

HEADER_SEARCH_LIMIT = 10  # how many top rows to scan looking for the real header

# Column names we care about for this pillar (Area 2 = Legal System & Property Rights).
# Matched case-insensitively, substring match, against whatever header text is present —
# EFW column naming has varied slightly release to release.
WANTED_COLUMNS = {
    "country": ["countries", "country"],
    "year": ["year"],
    "area2_score": ["legal system & property rights", "legal system and property rights"],
    "area2_rank": ["area 2 rank"],
    "judicial_independence": ["judicial independence"],
    "impartial_courts": ["impartial courts"],
    "protection_of_property_rights": ["protection of property rights"],
    "integrity_of_legal_system": ["integrity of the legal system"],
    "legal_enforcement_of_contracts": ["legal enforcement of contracts"],
    "regulatory_restrictions_real_property": ["regulatory restrictions on the sale of real property"],
    "reliability_of_police": ["reliability of police"],
    "military_interference": ["military interference in rule of law"],
    "overall_efw_score": ["economic freedom summary index"],
    "overall_rank": ["rank"],
}


def find_header_row(raw_df):
    for i in range(min(HEADER_SEARCH_LIMIT, len(raw_df))):
        row_vals = [str(v).strip().lower() for v in raw_df.iloc[i].tolist()]
        if "countries" in row_vals or "country" in row_vals:
            return i
    return None


def map_columns(header_row_values):
    """Map real EFW column headers -> our canonical short names."""
    colmap = {}
    for idx, raw_name in enumerate(header_row_values):
        name = str(raw_name).strip().lower()
        if not name or name == "nan":
            continue
        for canonical, aliases in WANTED_COLUMNS.items():
            if canonical in colmap.values():
                continue
            for alias in aliases:
                if alias == name:  # exact match preferred
                    colmap[idx] = canonical
                    break
    return colmap


def load_one_xlsx(path):
    if pd is None:
        print("pandas not installed. Run: pip install pandas openpyxl")
        sys.exit(1)
    print(f"Reading {path} ...")
    is_csv = path.lower().endswith(".csv")
    try:
        if is_csv:
            raw = pd.read_csv(path, header=None, encoding="utf-8", on_bad_lines="skip")
        else:
            raw = pd.read_excel(path, header=None, sheet_name=0)
    except Exception as e:
        print(f"  [!] Failed to read {path}: {e}")
        return None
    header_row_idx = find_header_row(raw)
    if header_row_idx is None:
        print(f"  [!] Could not find a header row containing 'Countries' in the first "
              f"{HEADER_SEARCH_LIMIT} rows of {path}.")
        print(f"      Open the file and check which row has your column names, then adjust")
        print(f"      HEADER_SEARCH_LIMIT at the top of this script if needed.")
        return None

    header_vals = raw.iloc[header_row_idx].tolist()
    colmap = map_columns(header_vals)
    if "country" not in colmap.values() or "year" not in colmap.values():
        print(f"  [!] Found a header row but could not identify Country/Year columns in {path}.")
        return None

    data = raw.iloc[header_row_idx + 1:].reset_index(drop=True)
    out = pd.DataFrame()
    for idx, canonical in colmap.items():
        out[canonical] = data.iloc[:, idx]

    out = out.dropna(subset=["country", "year"])
    out["year"] = pd.to_numeric(out["year"], errors="coerce")
    out = out.dropna(subset=["year"])
    out["year"] = out["year"].astype(int)
    print(f"  [ok] parsed {len(out)} country-year rows, columns found: {sorted(set(colmap.values()))}")
    return out


def run(xlsx_paths, countries, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    frames = []
    for p in xlsx_paths:
        df = load_one_xlsx(p)
        if df is not None:
            frames.append(df)
    if not frames:
        print("No usable data extracted from any input file.")
        sys.exit(1)

    combined = pd.concat(frames, ignore_index=True)
    # Coalesce duplicate (country, year) rows: some sources (e.g. a long-run
    # rank-only master index) may cover the same year as a fuller yearly
    # panel file but with most columns blank. groupby(...).first() takes the
    # first NON-NULL value per column across all matching rows, so a fuller
    # row's detail is preserved even if a sparser row for the same
    # country-year also exists elsewhere in the input. This replaces a
    # naive drop_duplicates(keep='last'), which silently overwrote detailed
    # yearly rows with blank ones when a master file was read after them.
    combined = combined.groupby(["country", "year"], as_index=False).first()

    countries_clean = [c.strip() for c in countries]
    subset = combined[combined["country"].astype(str).str.strip().isin(countries_clean)].copy()
    if subset.empty:
        print(f"[!] None of {countries_clean} matched the 'country' column values found in your file(s).")
        print(f"    Sample of country names actually found: {sorted(combined['country'].astype(str).unique())[:20]}")
        sys.exit(1)

    subset = subset.sort_values(["country", "year"])

    # ---- Output 1: full trend table (all comparator countries, all years) ----
    trend_path = os.path.join(output_dir, "efw_comparator_benchmark.csv")
    subset.to_csv(trend_path, index=False)
    print(f"\nWrote {trend_path}  ({len(subset)} rows, countries: {sorted(subset['country'].unique())})")

    # ---- Output 2: Tanzania-only trend across years (for Section 6) ----
    tz = subset[subset["country"].astype(str).str.strip() == "Tanzania"].copy()
    if not tz.empty:
        tz_path = os.path.join(output_dir, "efw_trend_tanzania.csv")
        tz.to_csv(tz_path, index=False)
        print(f"Wrote {tz_path}  ({len(tz)} year(s) of Tanzania data)")
    else:
        print("[!] No 'Tanzania' rows found — check the country name spelling in your source file "
              "(e.g. some EFW releases may use 'United Republic of Tanzania').")

    # ---- Output 3: latest-year-only snapshot per country (for Section 7 headline table) ----
    latest = subset.sort_values("year").groupby("country", as_index=False).tail(1)
    latest_path = os.path.join(output_dir, "efw_comparator_latest_snapshot.csv")
    latest.to_csv(latest_path, index=False)
    print(f"Wrote {latest_path}  (one row per country, most recent year available)")

    print("\nDone. These three CSVs are the quantitative counterpart to your MASTER_REPORT.md —")
    print("use efw_comparator_latest_snapshot.csv for the Section 7 table, and")
    print("efw_trend_tanzania.csv for the Section 6 multi-year trend line.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract Area 2 (Legal System & Property Rights) benchmark data from EFW spreadsheets.")
    parser.add_argument("--xlsx", action="append", default=[], help="Path to an EFW .xlsx or .csv file (repeatable)")
    parser.add_argument("--dir", default=None, help="Folder to auto-scan for EFW data files (matches filenames containing 'economicdata' or 'efotw', .csv/.xlsx only) — saves typing --xlsx many times for yearly panel files")
    parser.add_argument("--countries", required=True, help="Comma-separated country names, e.g. 'Tanzania,Kenya,Rwanda,Uganda,Mauritius,Botswana'")
    parser.add_argument("--output", default="./analysis_output", help="Folder to write CSVs into")
    args = parser.parse_args()

    paths = list(args.xlsx)
    if args.dir:
        for fname in sorted(os.listdir(args.dir)):
            lower = fname.lower()
            if not lower.endswith((".csv", ".xlsx")):
                continue
            if "economicdata" in lower or "efotw" in lower or "efw" in lower:
                full = os.path.join(args.dir, fname)
                if full not in paths:
                    paths.append(full)
        print(f"Auto-discovered {len(paths)} data file(s) in {args.dir}:")
        for p in paths:
            print(f"  - {os.path.basename(p)}")
        print()

    if not paths:
        print("ERROR: no input files. Pass --xlsx (repeatable) and/or --dir.")
        sys.exit(1)

    run(paths, args.countries.split(","), args.output)