"""
business_env_lit_analysis.py
-----------------------------
NVivo-style qualitative content-analysis pipeline for the
"Regulation and Business Environment" literature review
(Business Licensing, BRELA, Doing Business/B-READY, Regulatory Impact
Assessment, Tax Administration/TRA, OSHA, TBS, FCC).

Same engine as legal_lit_analysis.py — only the THEMES framework below
has been changed to match this pillar's scope.

The default folders come from config/config_efw2026.yaml (corpus_pillar_05, literature_out):

    python business_env_lit_analysis.py

WHAT IT DOES
1. Reads every .pdf / .docx / .txt file in a corpus folder.
2. Splits each document into sentences.
3. Codes each sentence against a framework of themes (aligned to EFW Area 2
   sub-components + WJP Rule of Law factors), using keyword matching.
4. Produces THREE outputs in your output folder:

   a) theme_document_matrix.csv
      Rows = themes, columns = your documents, cell = number of matching
      passages. Use this to see at a glance which documents are richest for
      which theme (and which themes are thin and need another source).

   b) MASTER_REPORT.md
      Every matching sentence, organized BY THEME (not by document), with
      the source document named above each block. This is your evidence
      bank — read it, paraphrase it, cite it properly. Do not submit it
      as-is; it is extraction, not finished prose.

   c) document_summaries.md
      One block per document: its top 2-3 themes by hit count, plus its
      3 strongest matching sentences. This is a starting point for
      the "Why Relevant?" column of your Literature Extraction Matrix —
      read the block, rewrite it in your own words, paste into the matrix.

HOW TO RUN
    python business_env_lit_analysis.py --input <corpus folder> --output <output folder>

EXTENDING THE THEME FRAMEWORK
Edit the THEMES dictionary below to add/remove keywords as you read. This is
a starting coding scheme, not a finished one.
"""

import argparse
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

# ---------------------------------------------------------------------------
# THEME / CODING FRAMEWORK
# ---------------------------------------------------------------------------
THEMES = {
    "Business Licensing & Registration": [
        "business license", "business licence", "certificate of incorporation", "brela",
        "certificate of registration", "business registration", "class a", "class b",
        "registration centre", "licensing officer"
    ],
    "Regulatory Burden & Compliance Cost": [
        "regulatory burden", "compliance cost", "senior management time", "fees and charges",
        "duplication", "uncoordinated regulations", "inspection", "difficult to deal with",
        "redundant processes"
    ],
    "Ease of Doing Business Benchmarking": [
        "doing business", "business ready", "b-ready", "ranking", "economy profile",
        "regulatory framework", "public services", "operational efficiency"
    ],
    "Regulatory Impact Assessment & Reform": [
        "regulatory impact assessment", "blueprint", "reform", "mkumbi", "impact assessment",
        "risk-based", "monitoring and evaluation", "reform implementation"
    ],
    "Tax Administration & Compliance": [
        "tax administration", "taxpayer", "commissioner general", "tax compliance",
        "voluntary compliance", "revenue collection", "objections and appeals", "tin",
        "taxpayer identification"
    ],
    "Standards, Safety & Quality Compliance": [
        "standards mark", "conformity", "pre-shipment verification", "occupational safety",
        "occupational health", "workplace registration", "inspection and enforcement",
        "certification scheme"
    ],
    "Market Competition & Merger Control": [
        "merger", "acquisition", "dominant position", "anti-competitive", "fair competition commission",
        "notification threshold", "leniency", "cartel"
    ],
    "SME Environment & Private Sector Development": [
        "sme", "small and medium enterprise", "private sector", "informal sector", "formalization",
        "access to finance", "job creation", "private sector foundation"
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


def load_corpus(input_dir):
    docs = {}
    if not os.path.isdir(input_dir):
        print(f"ERROR: input folder not found: {input_dir}")
        sys.exit(1)
    for fname in sorted(os.listdir(input_dir)):
        fpath = os.path.join(input_dir, fname)
        if not os.path.isfile(fpath):
            continue
        lower = fname.lower()
        if lower.endswith(".pdf"):
            text = extract_text_from_pdf(fpath)
        elif lower.endswith(".docx"):
            text = extract_text_from_docx(fpath)
        elif lower.endswith(".txt"):
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        else:
            continue
        if text.strip():
            docs[fname] = text
            print(f"  [ok] loaded {fname} ({len(text):,} characters)")
        else:
            print(f"  [!] {fname} produced no extractable text (scanned image PDF? try OCR).")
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
        print(f"\nNo readable .pdf / .docx / .txt files found in {input_dir}")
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
        f.write("# Legal System, Property Rights & Governance — Evidence Extraction Report\n\n")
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

    # ---- Output 3: document_summaries.md (by document — matrix "Why Relevant?" draft) ----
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
            # Pull top passages from the single highest-ranked theme for focus
            best_theme = top_themes[0][0]
            for s in hits[best_theme][:3]:
                f.write(f"- {s}\n")
            f.write("\n")
    print(f"Wrote {summary_path}")

    print("\nDone. Suggested reading order:")
    print("  1. theme_document_matrix.csv   -> see coverage gaps at a glance")
    print("  2. document_summaries.md       -> draft your matrix 'Why Relevant?' column, doc by doc")
    print("  3. MASTER_REPORT.md            -> deep evidence bank when writing the chapter narrative")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Theme-based literature extraction for legal/governance review.")
    parser.add_argument("--input", default=_p("corpus_pillar_05"), help="Folder containing your .pdf/.docx/.txt source documents")
    parser.add_argument("--output", default=_os.path.join(_p("literature_out"), "pillar_05_regulation"), help="Folder to write reports into")
    args = parser.parse_args()
    run(args.input, args.output)
