"""Compare regenerated outputs (build/) with the archived authoritative outputs (outputs/, data/processed/).

Numbers: equal within config validation.tolerance (0.01, the tolerance the EFW 2026 run used for its own gates).
Text cells: exact match; text differences that only reflect file paths are counted separately ("path_text").
Figures: PNG compared pixel by pixel (Pillow); SVG compared after removing metadata, dates and generated ids.
Logs are not compared (their timestamps differ).

Writes build/compare_report.csv (one row per compared file) and build/compare_summary.md.
Exit code 1 if any numeric cell differs by more than the tolerance in a core output (efw2026, 1C).
"""
import csv
import os
import re
import sys

import numpy as np
import pandas as pd
import yaml

PKG = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CFG = yaml.safe_load(open(os.path.join(PKG, "config", "config_efw2026.yaml"), encoding="utf-8"))
TOL = float(CFG["validation"]["tolerance"])
PATHISH = re.compile(r"([A-Za-z]:[\\/]|/home/|/mnt/|\.\./|data/raw|build/|<project_root>|Liberty Spark|\.docx|\.csv|\.xlsx)")


def num(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return float(v)
    return None


def cmp_frames(a, b):
    """Return dict of counts and the largest numeric difference."""
    r = dict(cells=0, num_cells=0, num_over_tol=0, max_abs_diff=0.0, text_diff=0, path_text=0, shape_diff="")
    if a.shape != b.shape:
        r["shape_diff"] = f"{a.shape} vs {b.shape}"
    n0, n1 = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    for i in range(n0):
        for j in range(n1):
            x, y = a.iat[i, j], b.iat[i, j]
            r["cells"] += 1
            nx, ny = num(x), num(y)
            if nx is not None and ny is not None:
                r["num_cells"] += 1
                d = abs(nx - ny)
                r["max_abs_diff"] = max(r["max_abs_diff"], d)
                if d > TOL:
                    r["num_over_tol"] += 1
                continue
            sx = "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x)
            sy = "" if y is None or (isinstance(y, float) and np.isnan(y)) else str(y)
            if sx != sy:
                if nx is None and ny is None:
                    try:
                        if abs(float(sx) - float(sy)) <= TOL:
                            r["num_cells"] += 1
                            continue
                    except ValueError:
                        pass
                if PATHISH.search(sx) or PATHISH.search(sy):
                    r["path_text"] += 1
                else:
                    r["text_diff"] += 1
    return r


def cmp_xlsx(new, old):
    out = []
    xa, xb = pd.ExcelFile(new), pd.ExcelFile(old)
    for s in sorted(set(xa.sheet_names) | set(xb.sheet_names)):
        if s not in xa.sheet_names or s not in xb.sheet_names:
            out.append((s, dict(note="sheet missing in " + ("build" if s not in xa.sheet_names else "archive"))))
            continue
        a = pd.read_excel(new, sheet_name=s, header=None)
        b = pd.read_excel(old, sheet_name=s, header=None)
        b, withheld = blank_withheld(a, b, f"{os.path.basename(old)}!{s}")
        r = cmp_frames(a, b)
        if withheld:
            r["withheld_cells"] = withheld
        out.append((s, r))
    return out


def blank_withheld(a, b, key):
    """Blank, in the build, the cells of the withheld columns that the public copy leaves blank, and use the public
    copy's note in row 1, which says so. Returns the public frame without its closing source line (the build has none)
    and the number of cells left out of the comparison."""
    n = 0
    if key not in WITHHELD_COLS or "PUBLIC COPY" not in str(b.iat[0, 0]):
        return b, n
    while len(b) > len(a) and (b.iloc[-1].isna().all() or str(b.iat[-1, 0]).startswith("Source:")):
        b = b.iloc[:-1]
    if a.shape != b.shape:
        return b, n
    a.iat[0, 0] = b.iat[0, 0]
    for j in range(b.shape[1]):
        if str(b.iat[1, j]) in WITHHELD_COLS[key]:
            for i in range(2, b.shape[0]):
                if pd.isna(b.iat[i, j]) and not pd.isna(a.iat[i, j]):
                    a.iat[i, j] = None
                    n += 1
    return b, n


def cmp_csv(new, old):
    a = pd.read_csv(new, header=None, dtype=str, keep_default_na=False)
    b = pd.read_csv(old, header=None, dtype=str, keep_default_na=False)
    ha, hb = list(a.iloc[0]), list(b.iloc[0])
    if ha != hb and sorted(ha) == sorted(hb) and len(set(ha)) == len(ha):   # same columns, other order: align by name
        a = a[[ha.index(h) for h in hb]]
        a.columns = range(a.shape[1])
    conv = lambda f: f.apply(lambda col: col.map(lambda v: float(v) if re.fullmatch(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", v or "") else (v if v != "" else None)))
    return cmp_frames(conv(a), conv(b))


def cmp_png(new, old):
    from PIL import Image
    a, b = np.asarray(Image.open(new).convert("RGB"), dtype=int), np.asarray(Image.open(old).convert("RGB"), dtype=int)
    if a.shape != b.shape:
        return dict(note=f"image size {a.shape[:2]} vs {b.shape[:2]}")
    d = np.abs(a - b).max(axis=2)
    return dict(pixels=int(d.size), pixels_differing=int((d > 0).sum()), max_channel_diff=int(d.max()))


def norm_svg(t):
    t = re.sub(r"(?s)<metadata>.*?</metadata>", "", t)
    t = re.sub(r'id="[^"]+"', 'id=""', t)
    t = re.sub(r'url\(#[^)]+\)', "url(#)", t)
    t = re.sub(r'xlink:href="#[^"]+"', 'xlink:href="#"', t)
    return t


def cmp_text(new, old, svg=False):
    a, b = open(new, encoding="utf-8", errors="replace").read(), open(old, encoding="utf-8", errors="replace").read()
    if svg:
        a, b = norm_svg(a), norm_svg(b)
    if a == b:
        return dict(identical_text=True)
    import difflib
    al, bl = a.splitlines(), b.splitlines()
    sm = difflib.SequenceMatcher(None, al, bl, autojunk=False)
    return dict(identical_text=False, line_similarity=round(sm.ratio(), 4), lines_build=len(al), lines_archive=len(bl))


PAIRS = [  # (group, build dir, archived dir, core?)
    ("efw2026/tables", "build/efw2026/tables", "outputs/efw2026/tables", True),
    ("efw2026/figures", "build/efw2026/figures", "outputs/efw2026/figures", True),
    ("efw2026/root", "build/efw2026", "outputs/efw2026", True),
    ("1C", "build/1C", "data/processed/1C", True),
    ("literature/pillar_01", "build/literature/pillar_01_size_of_government", "outputs/literature/pillar_01_size_of_government", False),
    ("literature/pillar_02", "build/literature/pillar_02_legal_system", "outputs/literature/pillar_02_legal_system", False),
    ("literature/pillar_05", "build/literature/pillar_05_regulation", "outputs/literature/pillar_05_regulation", False),
]
# Left out of the public copy because they hold other countries' component ratings (EXCLUDED.md). A sheet or file listed
# here is reported as WITHHELD when it is absent from outputs/, and a listed column when it is blank there.
WITHHELD = {"validation_efw2026.xlsx!V3_gate_ch2", "validation_efw2026.xlsx!V2_vintage_all"}
# Figures from which a withheld leader value could be worked out.
DERIVED = ("contribution to shortfall", "component share of gap", "Tanzania area, recomputed", "area change",
           "summary, recomputed", "summary change")
WITHHELD_COLS = {"report_tables_efw2026.xlsx!S6_gap_candidates": ("leader value", "contribution to shortfall"),
                 "report_tables_efw2026.xlsx!S6_gap_test": ("leader value",) + DERIVED,
                 "validation_efw2026.xlsx!V6_gap_test_area_leader": ("set to leader value",) + DERIVED}
SKIP = {"wdi_raw_efw2026.csv"}   # seeded input


def main():
    rows = []
    for grp, bdir, odir, core in PAIRS:
        B, O = os.path.join(PKG, bdir), os.path.join(PKG, odir)
        if not os.path.isdir(B):
            rows.append(dict(group=grp, file="(all)", result="NOT RUN", detail="no build output", core=core))
            continue
        olist = {f for f in os.listdir(O) if os.path.isfile(os.path.join(O, f))}
        blist = {f for f in os.listdir(B) if os.path.isfile(os.path.join(B, f))}
        for f in sorted(olist | blist):
            if f in SKIP or f.endswith((".log", ".json")):
                continue
            nb, no = os.path.join(B, f), os.path.join(O, f)
            if f not in blist:
                rows.append(dict(group=grp, file=f, result="MISSING in build", detail="", core=core))
                continue
            if f not in olist:
                res = "WITHHELD from the public copy" if f in WITHHELD else "NEW (no archived counterpart)"
                rows.append(dict(group=grp, file=f, result=res, detail="", core=core))
                continue
            try:
                if f.endswith(".xlsx"):
                    for s, r in cmp_xlsx(nb, no):
                        res = ("MATCH" if r.get("num_over_tol", 0) == 0 and r.get("text_diff", 0) == 0
                               and not r.get("shape_diff") and "note" not in r else "DIFF")
                        if res == "MATCH" and r.get("path_text"):
                            res = "MATCH (path text only)"
                        if "archive" in str(r.get("note", "")) and f"{f}!{s}" in WITHHELD:
                            res = "WITHHELD from the public copy"
                        rows.append(dict(group=grp, file=f"{f}!{s}", result=res, detail=r, core=core))
                elif f.endswith(".csv"):
                    r = cmp_csv(nb, no)
                    res = "MATCH" if r["num_over_tol"] == 0 and r["text_diff"] == 0 and not r["shape_diff"] else "DIFF"
                    rows.append(dict(group=grp, file=f, result=res, detail=r, core=core))
                elif f.endswith(".png"):
                    r = cmp_png(nb, no)
                    res = "IDENTICAL" if r.get("pixels_differing") == 0 else "DIFF"
                    rows.append(dict(group=grp, file=f, result=res, detail=r, core=core))
                elif f.endswith((".svg", ".md", ".txt")):
                    r = cmp_text(nb, no, svg=f.endswith(".svg"))
                    rows.append(dict(group=grp, file=f, result="IDENTICAL" if r["identical_text"] else "DIFF",
                                     detail=r, core=core))
            except Exception as e:  # noqa: BLE001
                rows.append(dict(group=grp, file=f, result="ERROR", detail=repr(e), core=core))
    os.makedirs(os.path.join(PKG, "build"), exist_ok=True)
    with open(os.path.join(PKG, "build", "compare_report.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["group", "file", "result", "core", "detail"])
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    c = Counter((r["group"], r["result"]) for r in rows)
    L = ["# Output comparison", "", f"Tolerance: {TOL} (config validation.tolerance)", "",
         "| Group | Result | Files/sheets |", "|---|---|---|"]
    L += [f"| {g} | {res} | {n} |" for (g, res), n in sorted(c.items())]
    open(os.path.join(PKG, "build", "compare_summary.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))
    core_fail = [r for r in rows if r["core"] and isinstance(r["detail"], dict) and r["detail"].get("num_over_tol")]
    sys.exit(1 if core_fail else 0)


if __name__ == "__main__":
    main()
