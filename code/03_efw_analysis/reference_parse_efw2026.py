"""
Read-only parser for the 2025-edition reference report (.docx): tables by caption, paragraphs with location.
Never writes to the .docx.
"""
import re

import docx
from docx.table import Table
from docx.text.paragraph import Paragraph

NUM = r"[−\-+]?\d+(?:\.\d+)?"


def iter_blocks(path):
    """Yield ('p', index, style, text, heading_path) and ('t', index, caption, rows, heading_path)."""
    d = docx.Document(path)
    cap, heads, pi, ti = None, {}, -1, -1
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(el, d)
            pi += 1
            t = p.text.strip()
            st = p.style.name if p.style is not None else ""
            if st.startswith("Heading") and t:
                lvl = int(st.split()[-1]) if st.split()[-1].isdigit() else 1
                heads = {k: v for k, v in heads.items() if k < lvl}
                heads[lvl] = t.replace("\t", " ")
            if re.match(r"^(Table|Box) \d", t) and "\t" not in t:
                cap = t
            if t:
                yield ("p", pi, st, t, " > ".join(heads[k] for k in sorted(heads)))
        elif tag == "tbl":
            ti += 1
            tb = Table(el, d)
            rows = [[c.text.strip() for c in r.cells] for r in tb.rows]
            yield ("t", ti, cap, rows, " > ".join(heads[k] for k in sorted(heads)))
            cap = None


def tables_by_number(path):
    """{'2.1': rows, ...} keyed by table number in the caption; plus 'Box 2.1'."""
    out = {}
    for b in iter_blocks(path):
        if b[0] == "t" and b[2]:
            m = re.match(r"^(Table|Box) (\d+\.\d+)", b[2])
            if m:
                out[(m.group(2) if m.group(1) == "Table" else "Box " + m.group(2))] = b[3]
    return out


def to_float(s):
    s = s.replace("−", "-").replace("–", "-").strip()
    try:
        return float(s)
    except ValueError:
        return None


def parse_cell(s):
    """Return dict with any of: value, rank, rank_from, rank_to, places."""
    s = s.strip()
    out = {}
    m = re.fullmatch(rf"({NUM})\s*\((\d+)\)", s)
    if m:
        return {"value": to_float(m.group(1)), "rank": int(m.group(2))}
    m = re.fullmatch(r"(\d+)\s*→\s*(\d+)", s)
    if m:
        return {"rank_from": int(m.group(1)), "rank_to": int(m.group(2))}
    m = re.fullmatch(rf"({NUM})\s+places", s)
    if m:
        return {"places": to_float(m.group(1))}
    v = to_float(s)
    if v is not None:
        out["value"] = v
    return out
