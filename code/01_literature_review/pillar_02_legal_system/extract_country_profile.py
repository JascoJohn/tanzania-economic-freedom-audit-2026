"""
extract_country_profile.py  (v2 — batch mode added)
------------------------------------------------------
Fixes the "multi-country compendium" problem: some sources (like the WJP
Country Profiles PDF) contain one page per country for 100+ countries.
Running the main pipeline on the whole file mixes other countries' data
into your analysis. This script isolates just the target country's page(s)
and saves them as a clean .txt file you can drop into your corpus folder
in place of the original PDF.

CHANGES FROM v1:
  Added --countries (plural, comma-separated) so you can run this ONCE
  per multi-country PDF and extract all your comparator countries in one
  pass, instead of re-running the script once per country by hand. Each
  country gets its own output .txt file, named automatically.

HOW TO USE — single country (same as before):
    python extract_country_profile.py --pdf "WJP_RuleOfLawIndex_2025.pdf" --country Tanzania --output "corpus\\Tanzania_WJP_CountryProfile.txt"

HOW TO USE — batch mode (NEW, recommended for your comparator set):
    python extract_country_profile.py --pdf "WJP_RuleOfLawIndex_2025.pdf" --countries "Tanzania,Kenya,Rwanda,Uganda,Mauritius,Botswana" --outdir "<corpus folder>"

    This writes one file per country into --outdir, e.g.:
        Tanzania_WJP_CountryProfile.txt
        Kenya_WJP_CountryProfile.txt
        Rwanda_WJP_CountryProfile.txt
        ...

    NOTE: if you downloaded SEPARATE single-country WJP profile PDFs
    (one PDF per country, which is what "downloaded the WJP Rule of Law
    Index country profile for each country suggested" usually means),
    you do NOT need this script at all for those files — a single-country
    PDF has no compendium-contamination risk. Just drop those PDFs
    straight into corpus/ and let legal_lit_analysis.py read them
    directly. Only use this script if a SINGLE PDF contains MULTIPLE
    countries' profiles bundled together (e.g. a 100+ page WJP compendium,
    or a Fraser Institute all-countries appendix PDF).

AFTER RUNNING (either mode):
  1. Open each new .txt file and eyeball it — confirm it's actually that
     country's profile and not just a page that mentions the country in
     passing (e.g. in a comparison table).
  2. If you used this script, move/delete the original multi-country PDF
     OUT of your corpus folder so the main pipeline doesn't double-count it.
  3. Leave the new .txt file(s) IN your corpus folder.
  4. Re-run legal_lit_analysis.py as usual.
"""

import argparse
import os
import re
import sys

try:
    import pdfplumber
except ImportError:
    pdfplumber = None


def extract_one(pdf_path, country, output_path, pdf_obj=None):
    pattern = re.compile(r'\b' + re.escape(country) + r'\b')
    matched_pages = []

    close_after = False
    if pdf_obj is None:
        pdf_obj = pdfplumber.open(pdf_path)
        close_after = True

    total_pages = len(pdf_obj.pages)
    print(f"  Scanning {total_pages} pages for '{country}'...")
    for i, page in enumerate(pdf_obj.pages):
        text = page.extract_text() or ""
        if pattern.search(text):
            matched_pages.append((i + 1, text))

    if close_after:
        pdf_obj.close()

    if not matched_pages:
        print(f"  [!] No pages found mentioning '{country}'. Check spelling, or the PDF "
              f"may store country names as images rather than text (would need OCR).")
        return False

    print(f"  Found {len(matched_pages)} matching page(s): {[p for p, _ in matched_pages]}")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"SOURCE: {pdf_path}\n")
        f.write(f"Extracted pages mentioning '{country}': {[p for p, _ in matched_pages]}\n\n")
        for page_num, text in matched_pages:
            f.write(f"--- PAGE {page_num} ---\n{text}\n\n")

    print(f"  Wrote {output_path}")
    return True


def run_single(pdf_path, country, output_path):
    if pdfplumber is None:
        print("pdfplumber not installed. Run: pip install pdfplumber")
        sys.exit(1)
    ok = extract_one(pdf_path, country, output_path)
    if ok:
        print("\nNEXT STEPS:")
        print("  1. Open the .txt file and eyeball it.")
        print("  2. Move the original multi-country PDF OUT of your corpus folder.")
        print("  3. Leave the new .txt file IN your corpus folder.")
        print("  4. Re-run legal_lit_analysis.py as usual.")
    else:
        sys.exit(1)


def run_batch(pdf_path, countries, outdir):
    if pdfplumber is None:
        print("pdfplumber not installed. Run: pip install pdfplumber")
        sys.exit(1)
    os.makedirs(outdir, exist_ok=True)
    results = {}
    with pdfplumber.open(pdf_path) as pdf:
        for country in countries:
            country = country.strip()
            if not country:
                continue
            print(f"\n[{country}]")
            safe_name = re.sub(r'[^A-Za-z0-9_-]', '_', country)
            out_path = os.path.join(outdir, f"{safe_name}_WJP_CountryProfile.txt")
            ok = extract_one(pdf_path, country, out_path, pdf_obj=pdf)
            results[country] = ok

    print("\n=== BATCH SUMMARY ===")
    for c, ok in results.items():
        print(f"  {'[ok]' if ok else '[FAILED]'} {c}")
    failed = [c for c, ok in results.items() if not ok]
    if failed:
        print(f"\n  [!] {len(failed)} countries not found — check spelling or inspect the PDF manually: {failed}")

    print("\nNEXT STEPS:")
    print("  1. Open each new .txt file and eyeball it.")
    print("  2. Move the original multi-country PDF OUT of your corpus folder.")
    print(f"  3. Leave the new .txt files (in {outdir}) IN your corpus folder.")
    print("  4. Re-run legal_lit_analysis.py as usual.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract one or more countries' page(s) from a multi-country PDF.")
    parser.add_argument("--pdf", required=True, help="Path to the multi-country PDF")
    parser.add_argument("--country", default=None, help="Single country name to isolate (use with --output)")
    parser.add_argument("--output", default=None, help="Output .txt path (single-country mode)")
    parser.add_argument("--countries", default=None, help="Comma-separated country names (batch mode)")
    parser.add_argument("--outdir", default=None, help="Output folder for batch mode (one file per country)")
    args = parser.parse_args()

    if args.countries:
        if not args.outdir:
            print("ERROR: --countries requires --outdir")
            sys.exit(1)
        run_batch(args.pdf, args.countries.split(","), args.outdir)
    else:
        country = args.country or "Tanzania"
        if not args.output:
            print("ERROR: single-country mode requires --output")
            sys.exit(1)
        run_single(args.pdf, country, args.output)
