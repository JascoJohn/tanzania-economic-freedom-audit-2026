# -*- coding: utf-8 -*-
"""
size_of_government_lit_analysis.py

Size of Government Pillar — Corpus Content-Analysis Pipeline
Tanzania Economic Freedom Audit 2026 · Liberty Spark Team, Ardhi University

WHAT THIS DOES
---------------
Reads every PDF/DOCX in your corpus folder, scans it against a set of
Size-of-Government themes (matching the Working Group tool's 12 sections),
pulls out numeric figures (TZS amounts, %, years) with surrounding context,
and writes four structured CSV/Markdown outputs you can hand back for
synthesis:

    1. document_summaries.md      - one-paragraph profile of each document
    2. theme_document_matrix.csv  - documents x themes hit-count matrix
    3. evidence_bank.csv          - best-matching text snippets per theme, with page refs
    4. figures_extracted.csv      - every TZS/%%/year figure found, with context

This is an extraction/triage pass, not a substitute for reading the
documents — it is designed to point you at the right pages fast and give
you a citation-ready evidence bank, the same way the Legal System and
Business Environment pillar pipelines did.

HOW TO RUN
----------
1. Install dependencies (one-time):
       pip install pdfplumber python-docx pandas

2. Edit the CONFIG block below:
   - CORPUS_DIR: folder containing your downloaded source documents
   - OUTPUT_DIR: where the CSV/MD outputs should be written

3. Run:
       python size_of_government_lit_analysis.py

4. Check OUTPUT_DIR for the four output files, review them, then send
   them back for synthesis with the Fraser Institute quantitative analysis.

NOTES
-----
- Unreadable/corrupted/password-protected files are logged and skipped,
  never silently guessed at.
- Keyword themes and figure-extraction regexes are tuned to Tanzanian
  fiscal-document vocabulary; edit THEMES below if you want to broaden or
  narrow what counts as a "hit."
- This script does not send any data anywhere — it runs entirely locally.
"""

import os
import re
import csv
from pathlib import Path
from collections import defaultdict

import pdfplumber
from docx import Document as DocxDocument

# ============================== CONFIG ==============================

# --- Package-relative paths from config/config_efw2026.yaml
import os as _os
import yaml as _yaml
_PKG = _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", ".."))
with open(_os.path.join(_PKG, "config", "config_efw2026.yaml"), encoding="utf-8") as _f:
    _CFG = _yaml.safe_load(_f)


def _p(key):
    v = _CFG["paths"][key]
    return v if _os.path.isabs(v) else _os.path.normpath(_os.path.join(_PKG, v))
# --- end path fix
CORPUS_DIR = _p("corpus_pillar_01")
OUTPUT_DIR = _os.path.join(_p("literature_out"), "pillar_01_size_of_government")

# How many best snippets to keep per (document, theme) pair in the evidence bank
SNIPPETS_PER_THEME = 3
SNIPPET_CONTEXT_CHARS = 260  # characters of context captured around each keyword hit

# ============================== THEMES ==============================
# Matches the 12 sections of the Stakeholder Working Group tool.
# Add/remove keywords freely - matching is case-insensitive substring search.

THEMES = {
    "1_policy_framing": [
        "size of government", "economic freedom", "government footprint",
        "fiscal footprint", "policy question",
    ],
    "2_efw_methodology": [
        "fraser institute", "economic freedom of the world", "efw index",
        "top marginal tax rate", "government consumption", "transfers and subsidies",
    ],
    "3_budget_scale": [
        "government budget", "total expenditure", "domestic revenue",
        "budget speech", "approved budget", "gdp", "central government expenditure",
    ],
    "4_expenditure_value": [
        "capital expenditure", "development budget", "recurrent expenditure",
        "infrastructure", "sgr", "standard gauge railway", "julius nyerere hydropower",
        "cost-benefit", "public investment",
    ],
    "5_public_employment": [
        "wage bill", "compensation of employees", "wages and salaries",
        "pension", "public servant", "civil servant", "staffing",
    ],
    "6_soe_parastatal": [
        "tanesco", "air tanzania", "tanzania railway corporation", "parastatal",
        "state-owned enterprise", "public authorit", "return on equity", "roe",
        "dividend", "treasury registrar", "on-lent loan", "public corporation",
        "state ownership", "government shareholding",
    ],
    "7_taxation": [
        "tax revenue", "tax-to-gdp", "paye", "corporate tax", "value added tax",
        "vat", "tax administration", "tax base", "medium-term revenue strategy", "mtrs",
    ],
    "8_procurement": [
        "procurement", "nest", "e-procurement", "ppra", "public procurement",
    ],
    "9_fiscal_sustainability": [
        "public debt", "fiscal deficit", "debt sustainability", "debt-to-gdp",
        "borrowing", "concessional", "debt service", "extended credit facility",
        "resilience and sustainability facility",
    ],
    "10_growth_econometrics": [
        "armey curve", "bars curve", "cointegration", "ardl", "granger causality",
        "government size", "economic growth", "crowding out", "crowding in",
        "threshold", "government expenditure and economic growth",
    ],
    "11_audit_findings": [
        "cag", "auditor general", "audit opinion", "qualified opinion",
        "material finding", "non-compliance", "internal control",
    ],
    "12_reform_recommendations": [
        "recommend", "reform option", "should be strengthened", "requires improvement",
        "going forward", "policy recommendation",
    ],
}

# Figure-extraction regexes: (label, compiled pattern)
FIGURE_PATTERNS = [
    ("TZS_amount", re.compile(r"TZS\s?[\d,]+(?:\.\d+)?\s?(?:trillion|billion|million)", re.IGNORECASE)),
    ("percentage", re.compile(r"\b\d{1,3}(?:\.\d+)?\s?%")),
    ("fiscal_year", re.compile(r"\b20\d{2}\s?/\s?\d{2}\b")),
    ("plain_year", re.compile(r"\b(19|20)\d{2}\b")),
]

# ============================== EXTRACTION ==============================

def extract_pdf_pages(path):
    """Returns (list of (page_number, text) tuples, error_message).
    On success: (pages, None). On failure: (None, error_message)."""
    pages = []
    try:
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                pages.append((i, text))
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
    if pages and all(not t.strip() for _, t in pages):
        return None, "opened successfully but no extractable text on any page (likely a scanned/image-only PDF - needs OCR)"
    return pages, None


def extract_docx_pages(path):
    """DOCX has no native page concept - treat whole document as 'page 1'."""
    try:
        doc = DocxDocument(path)
        text = "\n".join(p.text for p in doc.paragraphs)
        return [(1, text)], None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def find_theme_snippets(pages, keywords):
    """For a list of (page, text), find snippets around each keyword occurrence.
    Whitespace (including line-wraps) is normalized to single spaces before matching,
    so phrases split across a line break (e.g. "Return on\\nEquity") are still found."""
    snippets = []
    for page_num, raw_text in pages:
        text = re.sub(r"\s+", " ", raw_text)  # normalize all whitespace/newlines
        lower = text.lower()
        for kw in keywords:
            start = 0
            while True:
                idx = lower.find(kw, start)
                if idx == -1:
                    break
                ctx_start = max(0, idx - SNIPPET_CONTEXT_CHARS // 2)
                ctx_end = min(len(text), idx + len(kw) + SNIPPET_CONTEXT_CHARS // 2)
                snippet = text[ctx_start:ctx_end].strip()
                snippets.append((page_num, kw, snippet))
                start = idx + len(kw)
    return snippets


def find_figures(pages):
    """Extract numeric figures with surrounding context from all pages."""
    figures = []
    for page_num, text in pages:
        for label, pattern in FIGURE_PATTERNS:
            for m in pattern.finditer(text):
                ctx_start = max(0, m.start() - 80)
                ctx_end = min(len(text), m.end() + 80)
                context = text[ctx_start:ctx_end].replace("\n", " ").strip()
                figures.append((page_num, label, m.group(0), context))
    return figures


def process_document(path):
    """Returns (result_dict, error_message). On success: (dict, None). On failure: (None, reason)."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        pages, err = extract_pdf_pages(path)
    elif ext == ".docx":
        pages, err = extract_docx_pages(path)
    else:
        return None, "unsupported file format"

    if pages is None:
        return None, err

    full_text = "\n".join(t for _, t in pages)
    word_count = len(full_text.split())
    page_count = len(pages)

    theme_hits = {}
    theme_snippets = {}
    for theme, keywords in THEMES.items():
        snippets = find_theme_snippets(pages, keywords)
        theme_hits[theme] = len(snippets)
        # keep top N snippets (longest = usually most informative) per theme
        snippets.sort(key=lambda s: len(s[2]), reverse=True)
        theme_snippets[theme] = snippets[:SNIPPETS_PER_THEME]

    figures = find_figures(pages)

    return {
        "filename": path.name,
        "path": str(path),
        "page_count": page_count,
        "word_count": word_count,
        "theme_hits": theme_hits,
        "theme_snippets": theme_snippets,
        "figures": figures,
    }, None


# ============================== OUTPUT WRITERS ==============================

def write_document_summaries(results, out_path):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# Size of Government — Document Summaries\n\n")
        f.write(f"Corpus scanned: `{CORPUS_DIR}`\n\n")
        f.write(f"Documents processed: {len(results)}\n\n---\n\n")
        for r in results:
            f.write(f"## {r['filename']}\n\n")
            f.write(f"- Pages: {r['page_count']} | Words: {r['word_count']:,}\n")
            top_themes = sorted(r["theme_hits"].items(), key=lambda x: x[1], reverse=True)
            top_themes = [t for t in top_themes if t[1] > 0][:5]
            if top_themes:
                theme_str = ", ".join(f"{t[0]} ({t[1]})" for t in top_themes)
                f.write(f"- Top themes: {theme_str}\n")
            else:
                f.write("- Top themes: none matched — review manually\n")
            f.write(f"- Numeric figures found: {len(r['figures'])}\n\n")
        print(f"Wrote {out_path}")


def write_theme_matrix(results, out_path):
    theme_names = list(THEMES.keys())
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["filename"] + theme_names + ["total_hits"])
        for r in results:
            row = [r["filename"]] + [r["theme_hits"][t] for t in theme_names]
            row.append(sum(r["theme_hits"].values()))
            w.writerow(row)
    print(f"Wrote {out_path}")


def write_evidence_bank(results, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["filename", "theme", "page", "matched_keyword", "snippet"])
        for r in results:
            for theme, snippets in r["theme_snippets"].items():
                for page_num, kw, snippet in snippets:
                    w.writerow([r["filename"], theme, page_num, kw, snippet])
    print(f"Wrote {out_path}")


def write_figures(results, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["filename", "page", "figure_type", "value", "context"])
        for r in results:
            for page_num, label, value, context in r["figures"]:
                w.writerow([r["filename"], page_num, label, value, context])
    print(f"Wrote {out_path}")


# ============================== MAIN ==============================

def main():
    corpus_path = Path(CORPUS_DIR)
    out_path = Path(OUTPUT_DIR)
    out_path.mkdir(parents=True, exist_ok=True)

    log_lines = []
    def log(msg):
        print(msg)
        log_lines.append(msg)

    if not corpus_path.exists():
        log(f"ERROR: CORPUS_DIR does not exist: {CORPUS_DIR}")
        log("Edit the CONFIG block at the top of this script and rerun.")
        return

    # Recursive scan - picks up files in subfolders too, not just the top level
    files = sorted([p for p in corpus_path.rglob("*") if p.suffix.lower() in (".pdf", ".docx")])
    log(f"Found {len(files)} PDF/DOCX files in {CORPUS_DIR} (including subfolders)\n")
    for p in files:
        log(f"  - {p.relative_to(corpus_path)}")
    log("")

    results = []
    skipped = []
    for i, path in enumerate(files, start=1):
        log(f"[{i}/{len(files)}] Processing {path.name} ...")
        r, err = process_document(path)
        if r is not None:
            results.append(r)
        else:
            skipped.append((str(path.relative_to(corpus_path)), err))

    log(f"\nSuccessfully processed {len(results)} of {len(files)} files.")
    if skipped:
        log(f"SKIPPED ({len(skipped)}) - could not be read:")
        for fname, reason in skipped:
            log(f"  - {fname}")
            log(f"      reason: {reason}")
    log("")

    write_document_summaries(results, out_path / "document_summaries.md")
    write_theme_matrix(results, out_path / "theme_document_matrix.csv")
    write_evidence_bank(results, out_path / "evidence_bank.csv")
    write_figures(results, out_path / "figures_extracted.csv")

    with open(out_path / "processing_log.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines))
    print(f"Wrote {out_path / 'processing_log.txt'}")

    print("\nDone. Review the files in", OUTPUT_DIR)
    print("Then send them back for synthesis with the Fraser Institute quantitative analysis.")


if __name__ == "__main__":
    main()