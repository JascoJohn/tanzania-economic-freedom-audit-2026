"""
legal_lit_analysis.py  (v2 — expanded corpus wave)
----------------------------------------------------
NVivo-style qualitative content-analysis pipeline for the
"Legal System, Property Rights & Governance" literature review.

CHANGES FROM v1 (read this before re-running):

1. THEMES dictionary expanded with vocabulary drawn from two new sources
   added in this corpus wave: the Civil Procedure Code (Cap. 33, R.E. 2019)
   and the Fair Competition Tribunal Case Digest 2007-2020. New keywords
   are marked "# NEW v2" inline so you can see exactly what changed and
   why, for your methodology write-up.

2. Added a .pptx reader (python-pptx) so the "ECONOMIC FREEDOM TANZANIA
   (AUDIT) REPORT - 2024" slide deck can be read directly by this same
   pipeline, alongside your PDFs and DOCX files.

3. Structured spreadsheet data (the EFW 2013-2023 / master-2025 .xlsx
   files) is DELIBERATELY NOT read by this script. Sentence-level keyword
   coding is the wrong tool for a numeric indicator panel — running it
   through this pipeline would produce meaningless "matches" on column
   headers. Use the separate efw_benchmark.py script for those files
   instead. This separation (qualitative coding vs. quantitative
   extraction, via two purpose-built tools) is a methodological point
   worth stating explicitly in your write-up, not a gap.

INSTALL (Windows, adds python-pptx to your existing setup):
    pip install pdfplumber python-docx python-pptx

HOW TO RUN — same as before:
    python legal_lit_analysis.py --input "<corpus folder>" --output "<output folder>"

IMPORTANT — before you run this on the expanded corpus:
    Make sure any multi-country WJP profile PDFs have ALREADY been run
    through extract_country_profile.py first, and that the ORIGINAL
    multi-country PDFs are moved OUT of the corpus folder (only the
    isolated per-country .txt files should remain in corpus/). Same rule
    as before, now applied to every new comparator country profile too.
"""

import argparse
import os
import re
import sys
from collections import defaultdict, Counter

try:
    import pdfplumber
except ImportError:
    pdfplumber = None

try:
    import docx as docx_lib  # python-docx
except ImportError:
    docx_lib = None

try:
    from pptx import Presentation  # python-pptx
except ImportError:
    Presentation = None

# ---------------------------------------------------------------------------
# THEME / CODING FRAMEWORK  (v2 — expanded)
# ---------------------------------------------------------------------------
THEMES = {
    "Judicial Independence": [
        "judicial independence", "independence of the judiciary", "judicial service commission",
        "removed from office", "tenure of office of judges", "appointment of judges",
        "discipline of judges", "impartial courts", "impartiality",
        "quasi-judicial",              # NEW v2 — FCT digest: regulators framed as quasi-judicial bodies
        "functus officio",             # NEW v2 — FCT digest: tribunal exhausting its jurisdiction
    ],
    "Court Efficiency & Access to Justice": [
        "court efficiency", "case backlog", "dispute resolution", "delay dispensation of justice",
        "access to justice", "civil justice", "criminal justice", "magistrate", "tribunal",
        "preliminary objection",       # NEW v2 — CPC / FCT digest: procedural gatekeeping is a recurring pattern
        "notice of appeal",            # NEW v2
        "extension of time",           # NEW v2 — repeated procedural-delay ground across FCT cases
        "struck out",                  # NEW v2 — outcome marker for incompetent/defective filings
        "locus standi",                # NEW v2
        "sub judice", "res judicata",  # NEW v2
        "cause of action",             # NEW v2 — CPC vocabulary
        "pleadings", "plaint", "written statement of defence",  # NEW v2 — CPC procedural vocabulary
        "interlocutory",               # NEW v2
    ],
    "Property Rights & Land Tenure": [
        "right of occupancy", "customary right", "property rights", "security of tenure",
        "land registration", "certificate of occupancy", "village land", "land administration",
        "registration of title", "real property", "collateral", "land use plan"
    ],
    "Contract Enforcement": [
        "contract enforcement", "breach of contract", "enforceability", "law of contract",
        "implied undertaking", "warranties", "liability for loss or damage",
        "general damages", "special damages",   # NEW v2 — FCT digest: damages doctrine heavily evidenced
        "quantum of damages",                   # NEW v2
        "privity of contract",                  # NEW v2
        "specific performance",                 # NEW v2 — CPC/contract remedy vocabulary
        "execution of decree", "decree",        # NEW v2 — CPC enforcement-of-judgment vocabulary
    ],
    "Business Registration & Regulatory Predictability": [
        "business registration", "incorporation", "certificate of incorporation", "brela",
        "beneficial ownership", "regulatory predictability", "licensing", "companies act",
        "director disclosure"
    ],
    "Rule of Law & Anti-Corruption": [
        "rule of law", "absence of corruption", "corrupt practices", "integrity of the legal system",
        "ethics of public leaders", "public leaders ethics", "constraints on government powers",
        "accountability", "good governance", "human rights",
        "natural justice",             # NEW v2 — dominant recurring FCT digest ground (right to be heard)
        "right to be heard",           # NEW v2
        "due process",                 # NEW v2
        "conflict of interest",        # NEW v2 — FCT digest: committee member bias findings
    ],
    "Market Competition & Consumer Protection": [
        "fair competition", "anti-competitive", "monopoly", "concentration of economic power",
        "consumer protection", "market efficiency",
        "merger", "notification of merger",       # NEW v2 — FCT digest: multiple merger-control cases
        "dominant position", "market share",       # NEW v2
        "counterfeit",                              # NEW v2 — FCT digest: merchandise marks / counterfeit line of cases
        "compliance order",                         # NEW v2 — recurring regulator enforcement instrument
        "regulatory authority", "regulator",        # NEW v2
        "tariff",                                    # NEW v2 — EWURA/SUMATRA/TCRA tariff-setting cases
    ],
    "Institutional & Legal Reform Gaps": [
        "reform", "gap", "implementation progress", "amendment", "overhaul", "centralization",
        "over-centralisation", "inconsistent", "tension between",
        "procedural irregularity",     # NEW v2 — FCT digest: recurring basis for quashing regulator decisions
        "ultra vires",                  # NEW v2
    ],
}

SENT_SPLIT_RE = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9])')


# ---------------------------------------------------------------------------
# FILE READERS
# ---------------------------------------------------------------------------
def extract_text_from_pdf(path):
    if pdfplumber is None:
        print(f"  [!] pdfplumber not installed, skipping PDF: {path}")
        return ""
    text_parts = []
    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                text_parts.append(t)
    except Exception as e:
        print(f"  [!] Failed to read {path}: {e}")
    return "\n".join(text_parts)


def extract_text_from_docx(path):
    if docx_lib is None:
        print(f"  [!] python-docx not installed, skipping DOCX: {path}")
        return ""
    try:
        d = docx_lib.Document(path)
        parts = [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                for cell in row.cells:
                    parts.append(cell.text)
        return "\n".join(parts)
    except Exception as e:
        print(f"  [!] Failed to read {path}: {e}")
        return ""


def extract_text_from_pptx(path):
    """NEW v2. Reads slide text boxes + speaker notes from a .pptx file."""
    if Presentation is None:
        print(f"  [!] python-pptx not installed, skipping PPTX: {path}")
        return ""
    parts = []
    try:
        prs = Presentation(path)
        for i, slide in enumerate(prs.slides, start=1):
            parts.append(f"[Slide {i}]")
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        text = "".join(run.text for run in para.runs)
                        if text.strip():
                            parts.append(text)
                if shape.has_table:
                    for row in shape.table.rows:
                        for cell in row.cells:
                            if cell.text.strip():
                                parts.append(cell.text)
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text
                if notes.strip():
                    parts.append(f"[Notes] {notes}")
    except Exception as e:
        print(f"  [!] Failed to read {path}: {e}")
    return "\n".join(parts)


def load_corpus(input_dir):
    docs = {}
    if not os.path.isdir(input_dir):
        print(f"ERROR: input folder not found: {input_dir}")
        sys.exit(1)
    skipped_xlsx = []
    for fname in sorted(os.listdir(input_dir)):
        fpath = os.path.join(input_dir, fname)
        if not os.path.isfile(fpath):
            continue
        lower = fname.lower()
        if lower.endswith(".pdf"):
            text = extract_text_from_pdf(fpath)
        elif lower.endswith(".docx"):
            text = extract_text_from_docx(fpath)
        elif lower.endswith(".pptx"):
            text = extract_text_from_pptx(fpath)
        elif lower.endswith(".txt"):
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        elif lower.endswith((".xlsx", ".xls", ".csv")):
            skipped_xlsx.append(fname)
            continue
        else:
            continue
        if text.strip():
            docs[fname] = text
            print(f"  [ok] loaded {fname} ({len(text):,} characters)")
        else:
            print(f"  [!] {fname} produced no extractable text (scanned image PDF? try OCR).")
    if skipped_xlsx:
        print(f"\n  [i] Skipped {len(skipped_xlsx)} spreadsheet file(s) — these are quantitative")
        print(f"      indicator panels, not prose, and are NOT meant for keyword coding:")
        for f in skipped_xlsx:
            print(f"        - {f}")
        print(f"      Run efw_benchmark.py on these instead.\n")
    return docs


# ---------------------------------------------------------------------------
# CODING
# ---------------------------------------------------------------------------
def split_sentences(text):
    text = re.sub(r'\s+', ' ', text).strip()
    sentences = SENT_SPLIT_RE.split(text)
    return [s.strip() for s in sentences if len(s.strip()) > 25]


def code_document(text):
    """Return dict: theme -> list of matching sentences for this document."""
    sentences = split_sentences(text)
    hits = defaultdict(list)
    for sent in sentences:
        low = sent.lower()
        for theme, keywords in THEMES.items():
            for kw in keywords:
                if kw in low:
                    hits[theme].append(sent)
                    break
    return hits


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def run(input_dir, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    print(f"Reading corpus from: {input_dir}\n")
    docs = load_corpus(input_dir)
    if not docs:
        print(f"\nNo readable .pdf / .docx / .pptx / .txt files found in {input_dir}")
        sys.exit(1)

    print(f"\nLoaded {len(docs)} document(s).\n")

    all_hits = {}
    theme_matrix = defaultdict(Counter)

    for doc_name, text in docs.items():
        hits = code_document(text)
        all_hits[doc_name] = hits
        for theme, sents in hits.items():
            theme_matrix[theme][doc_name] = len(sents)

    # ---- Output 1: theme_document_matrix.csv ----
    matrix_path = os.path.join(output_dir, "theme_document_matrix.csv")
    with open(matrix_path, "w", encoding="utf-8") as f:
        doc_names = sorted(docs.keys())
        f.write("Theme," + ",".join(f'"{d}"' for d in doc_names) + ",Total\n")
        for theme in THEMES:
            row = [str(theme_matrix[theme][d]) for d in doc_names]
            total = sum(theme_matrix[theme][d] for d in doc_names)
            f.write(f'"{theme}",' + ",".join(row) + f",{total}\n")
    print(f"Wrote {matrix_path}")

    # ---- Output 2: MASTER_REPORT.md (by theme) ----
    report_path = os.path.join(output_dir, "MASTER_REPORT.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Legal System, Property Rights & Governance — Evidence Extraction Report (v2)\n\n")
        f.write("*Auto-generated. Every bullet is a direct extraction from your source documents, ")
        f.write("organized by theme. Paraphrase and cite properly before using in your chapter.*\n\n")
        f.write("## Coverage Summary\n\n")
        f.write("| Theme | Documents with evidence | Total matching passages |\n")
        f.write("|---|---|---|\n")
        for theme in THEMES:
            docs_with_hits = [d for d in docs if theme_matrix[theme][d] > 0]
            total = sum(theme_matrix[theme][d] for d in docs)
            f.write(f"| {theme} | {len(docs_with_hits)}/{len(docs)} | {total} |\n")
        f.write("\n---\n\n")

        for theme in THEMES:
            f.write(f"## {theme}\n\n")
            any_hits = False
            for doc_name in sorted(docs.keys()):
                sents = all_hits[doc_name].get(theme, [])
                if not sents:
                    continue
                any_hits = True
                f.write(f"**Source: {doc_name}**\n\n")
                for s in sents[:6]:
                    f.write(f"- {s}\n")
                f.write("\n")
            if not any_hits:
                f.write("*No keyword matches in the current corpus for this theme. Consider widening "
                         "the keyword list in THEMES, or sourcing an additional document.*\n\n")
            f.write("\n")
    print(f"Wrote {report_path}")

    # ---- Output 3: document_summaries.md (by document) ----
    summary_path = os.path.join(output_dir, "document_summaries.md")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("# Per-Document Summaries — draft starter for the 'Why Relevant?' column\n\n")
        f.write("*For each document: its top themes by evidence volume, and its 3 strongest matching ")
        f.write("passages. Rewrite in your own words for the matrix — do not paste verbatim.*\n\n")
        for doc_name in sorted(docs.keys()):
            hits = all_hits[doc_name]
            theme_counts = {t: len(s) for t, s in hits.items() if s}
            f.write(f"## {doc_name}\n\n")
            if not theme_counts:
                f.write("*No theme matches found — check this document was extracted correctly ")
                f.write("(scanned/image-only PDFs return no text; may need OCR), or that it genuinely ")
                f.write("sits outside the current theme framework.*\n\n")
                continue
            ranked = sorted(theme_counts.items(), key=lambda x: -x[1])
            top_themes = ranked[:3]
            f.write("**Dominant themes:** " + ", ".join(f"{t} ({c})" for t, c in top_themes) + "\n\n")
            f.write("**Strongest passages:**\n\n")
            best_theme = top_themes[0][0]
            for s in hits[best_theme][:3]:
                f.write(f"- {s}\n")
            f.write("\n")
    print(f"Wrote {summary_path}")

    print("\nDone. Suggested reading order:")
    print("  1. theme_document_matrix.csv   -> see coverage gaps at a glance")
    print("  2. document_summaries.md       -> draft your matrix 'Why Relevant?' column, doc by doc")
    print("  3. MASTER_REPORT.md            -> deep evidence bank when writing the chapter narrative")
    print("  4. Run efw_benchmark.py separately for the .xlsx comparator data")
    print("  5. Run fct_case_outcomes.py separately for structured FCT case-outcome statistics")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Theme-based literature extraction for legal/governance review.")
    parser.add_argument("--input", default="./corpus", help="Folder containing your .pdf/.docx/.pptx/.txt source documents")
    parser.add_argument("--output", default="./analysis_output", help="Folder to write reports into")
    args = parser.parse_args()
    run(args.input, args.output)
