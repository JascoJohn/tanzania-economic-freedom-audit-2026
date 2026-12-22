"""Run the reproducible analyses of the Tanzania Economic Freedom Audit 2026 and compare with the archived outputs.

Steps:
  1. EFW 2026 extension, steps 01-09    code/03_efw_analysis/                 -> build/efw2026/
  2. report figure/appendix builders    code/03_efw_analysis/report_builders/ -> build/report/
  3. Component 1C reconciliation table  code/05_data_reconciliation/          -> build/1C/
  4. Comparison with outputs/ (tests/compare_outputs.py, tolerance from config validation.tolerance)

Optional, --with-external: the literature pipelines, which need a corpus that is not distributed (EXCLUDED.md).
Set the config paths corpus_pillar_* to your own copy.
  5. Literature pillars 01, 02, 05      code/01_literature_review/            -> build/literature/

Public mode, --public: runs every step whose inputs a public user can obtain, i.e. the Fraser EFW 2025 and 2026
master files (data/raw/fraser_efw/, see README) and the World Bank WDI/WGI series (downloaded from the World Bank API
when no cache is present). It skips the gates G1-G3 and every check or step that needs an input that is not
distributed (the 2025-edition reference file, the frozen 2025-edition panel, the raw NBS files, the literature corpus)
and prints why. The comparison with outputs/ is then informational. The default run (no --public) keeps all gates.

Usage:   .venv\\Scripts\\python run_all.py [--with-external | --public] [--only efw|report|1c|lit|compare]
The WDI data are NOT downloaded again: the cached download of 24 Oct 2026 (data/raw/wdi/) is seeded into
build/efw2026 so the run matches the archived one (config impact.use_cached_wdi: true).
"""
import argparse
import datetime as dt
import os
import shutil
import subprocess
import sys
import time

import yaml

PKG = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(PKG, "config", "config_efw2026.yaml")
EFW = os.path.join(PKG, "code", "03_efw_analysis")
STEPS = ["01_load_validate_efw2026.py", "02_vintage_efw2026.py", "03_ch2_tables_efw2026.py",
         "04_decomposition_efw2026.py", "05_comparators_efw2026.py", "06_sensitivity_efw2026.py",
         "06b_gap_test_component_efw2026.py", "07_impact_model_efw2026.py", "09_figures_v2_efw2026.py"]
COUNTRIES = "Tanzania,Kenya,Rwanda,Uganda,Mauritius,Botswana"   # comparator set in the original pillar 02 commands


def p(rel):
    return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(PKG, rel))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-external", action="store_true")
    ap.add_argument("--public", action="store_true", help="public mode: skip gates and inputs that are not distributed")
    ap.add_argument("--only", default=None)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(CFG_PATH, encoding="utf-8"))
    P = cfg["paths"]
    public = a.public or bool(cfg.get("public_mode"))
    if public and a.with_external:
        sys.exit("--public and --with-external exclude each other")
    env = dict(os.environ, PYTHONUTF8="1")   # UTF-8 console logging
    if public:
        env["TEFA_PUBLIC_MODE"] = "1"
        missing = [P[k] for k in ("efw_2026", "efw_2025") if not os.path.exists(p(P[k]))]
        if missing:
            sys.exit("PUBLIC MODE: the Fraser EFW master files are needed (see README, 'Reproducing the analysis'): "
                     + "; ".join(missing))
        print("PUBLIC MODE: gates G1-G3 and every check that needs an input that is not distributed are skipped (see below).")
    os.makedirs(p("build"), exist_ok=True)
    logf = open(p("build/run_all.log"), "a", encoding="utf-8")
    results = []

    def run(label, args, cwd=PKG):
        t0 = time.time()
        r = subprocess.run([sys.executable] + args, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        dtm = time.time() - t0
        results.append((label, r.returncode, dtm))
        logf.write(f"\n===== {dt.datetime.now().isoformat(timespec='seconds')} {label} rc={r.returncode} {dtm:.1f}s\n")
        logf.write(r.stdout[-20000:] + "\n--- stderr ---\n" + r.stderr[-20000:] + "\n")
        logf.flush()
        print(f"{'OK ' if r.returncode == 0 else 'FAIL'} {label:55s} {dtm:6.1f}s")
        return r.returncode

    def skip(label, why):
        print(f"SKIP {label:55s} {why}")
        logf.write(f"\n===== {dt.datetime.now().isoformat(timespec='seconds')} {label} SKIPPED (public mode): {why}\n")

    want = lambda k: a.only in (None, k)
    if want("efw"):
        run_dir = p(P["run_dir"])
        for sub in ("tables", "figures", "logs"):
            os.makedirs(os.path.join(run_dir, sub), exist_ok=True)
        if os.path.exists(p(P["wdi_cache"])):
            shutil.copy2(p(P["wdi_cache"]), os.path.join(run_dir, "tables", "wdi_raw_efw2026.csv"))
            shutil.copy2(p(P["wdi_cache_meta"]), os.path.join(run_dir, "logs", "wdi_download_meta_efw2026.json"))
        elif public:
            for f in (os.path.join(run_dir, "tables", "wdi_raw_efw2026.csv"),
                      os.path.join(run_dir, "logs", "wdi_download_meta_efw2026.json")):
                if os.path.exists(f):
                    os.remove(f)          # no stale cache: step 07 downloads WDI/WGI from the World Bank API
            print("PUBLIC MODE: no WDI cache in data/raw/wdi/; step 07 downloads WDI/WGI from the World Bank API.")
        else:
            sys.exit("WDI cache not found: " + P["wdi_cache"] + " (use --public to download from the World Bank API)")
        for s in STEPS:
            if run(f"efw2026/{s}", [os.path.join(EFW, s)]) != 0:
                print("stopping the EFW sequence: later steps depend on this one")
                break
    if want("report"):
        for s in ("make_figs_report.py", "data_report_appendices.py"):
            run(f"report/{s}", [os.path.join(EFW, "report_builders", s)])
    if want("1c"):
        if public:
            skip("1C/build_1C_table.py", "reads the NBS source extracts in data/raw/nbs_1c/ (not distributed); the built "
                 "table is published in data/processed/1C/")
        else:
            run("1C/build_1C_table.py", [p("code/05_data_reconciliation/build_1C_table.py")])
    if public:
        skip("lit/*", "the literature corpus is not distributed")
    if a.with_external and want("lit"):
        L = p("code/01_literature_review")
        out = p(P["literature_out"])
        run("lit/pillar_01 size_of_government_lit_analysis.py",
            [os.path.join(L, "pillar_01_size_of_government", "size_of_government_lit_analysis.py")])
        o2 = os.path.join(out, "pillar_02_legal_system")
        run("lit/pillar_02 legal_lit_analysis.py", [os.path.join(L, "pillar_02_legal_system", "legal_lit_analysis.py"),
                                                    "--input", p(P["corpus_pillar_02"]), "--output", o2])
        run("lit/pillar_02 efw_benchmark.py", [os.path.join(L, "pillar_02_legal_system", "efw_benchmark.py"),
                                               "--dir", p(P["efw_annual_dir"]),
                                               "--xlsx", p(P["efw_2025"]), "--countries", COUNTRIES, "--output", o2])
        run("lit/pillar_02 fct_case_outcomes.py", [os.path.join(L, "pillar_02_legal_system", "fct_case_outcomes.py"),
                                                   "--pdf", os.path.join(p(P["corpus_pillar_02"]),
                                                                         "sw-1722335018-FCT Digest - 2007 - 2020.pdf"),
                                                   "--output", o2])
        run("lit/pillar_02 extract_country_profile.py",
            [os.path.join(L, "pillar_02_legal_system", "extract_country_profile.py"),
             "--pdf", os.path.join(p(P["corpus_pillar_02"]), "CountryProfiles_2025_WJP_RuleofLawIndex.pdf"),
             "--country", "Tanzania", "--output", os.path.join(o2, "Tanzania_WJP_CountryProfile.txt")])
        run("lit/pillar_05 business_env_lit_analysis.py",
            [os.path.join(L, "pillar_05_regulation", "business_env_lit_analysis.py")])
    if want("compare"):
        run("tests/compare_outputs.py", [p("tests/compare_outputs.py")])
    logf.close()
    failed = [r for r in results if r[1] != 0 and not (public and r[0].startswith("tests/"))]
    if public:
        print("PUBLIC MODE: the comparison with outputs/ is informational: sheets built from skipped checks are "
              "absent, and a fresh WDI/WGI download can move the impact-model coefficients (see build/compare_summary.md).")
    print(f"\n{len(results) - len(failed)}/{len(results)} steps succeeded. Log: build/run_all.log")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
