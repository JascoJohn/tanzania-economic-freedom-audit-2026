"""Raw third-party data: sources, editions and checksums.

Raw third-party data is not redistributed. It is available only from its owners, on their terms, and results
are reported as aggregates only. This script records, for every file under data/raw/, the owner, edition,
source and the SHA-256 of the copy used in the analysis (data/raw_checksums.csv), and:

  python data/fetch_raw_data.py --verify          check local copies against the recorded SHA-256 (offline)
  python data/fetch_raw_data.py --instructions    print where to obtain each file and how to cite it
  python data/fetch_raw_data.py --fetch-wdi       re-download the WDI/WGI series via the World Bank API
                                                  (code/03_efw_analysis/lib_build_panel_efw2026.wdi_fetch); the
                                                  result will differ from the cached 24 Oct 2026 file if the
                                                  World Bank has revised the data — compare checksums

Fraser, NBS and IMF files must be downloaded manually from the owners (the exact file URLs were not recorded
at the time; the landing pages are given). After downloading, place the file at the recorded path and run
--verify: a matching SHA-256 confirms it is the edition used.
"""
import argparse
import csv
import hashlib
import os
import sys

PKG = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TABLE = os.path.join(PKG, "data", "raw_checksums.csv")

FRASER_CITATION = ("Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). Economic Freedom Dataset, published in "
                   "Economic Freedom of the World: 2026 Annual Report. Fraser Institute.")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def rows():
    return list(csv.DictReader(open(TABLE, encoding="utf-8")))


def verify():
    bad = 0
    for r in rows():
        p = os.path.join(PKG, r["path"])
        if not os.path.exists(p):
            print(f"MISSING   {r['path']}")
            bad += 1
            continue
        ok = sha(p) == r["sha256"]
        bad += not ok
        print(f"{'OK       ' if ok else 'MISMATCH '} {r['path']}")
    print(f"\n{len(rows()) - bad}/{len(rows())} files verified")
    return 1 if bad else 0


def instructions():
    for r in rows():
        print(f"{r['path']}\n  owner: {r['owner']}\n  edition: {r['edition']}\n  source: {r['source']}\n"
              f"  terms: {r['terms']}\n  cite: {r['citation']}\n  sha256: {r['sha256']}\n")


def fetch_wdi():
    sys.path.insert(0, os.path.join(PKG, "code", "03_efw_analysis"))
    print("Re-fetching WDI/WGI is done by step 07 when config impact.use_cached_wdi is false "
          "(lib_build_panel_efw2026.wdi_fetch, https://api.worldbank.org/v2). Set it to false in a copy of the "
          "config and run step 07; the downloaded file is written to <run_dir>/tables/wdi_raw_efw2026.csv.")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--verify", action="store_true")
    g.add_argument("--instructions", action="store_true")
    g.add_argument("--fetch-wdi", action="store_true")
    a = ap.parse_args()
    if a.verify:
        sys.exit(verify())
    if a.instructions:
        instructions()
    if a.fetch_wdi:
        sys.exit(fetch_wdi())
