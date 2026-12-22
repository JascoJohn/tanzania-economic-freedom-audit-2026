"""
Shared helpers for the EFW 2026 extension run.

- load_config(): reads config_efw2026.yaml (all parameters live there)
- get_logger(name): one log file per script in logs/
- load_edition(cfg, ed): wide frame (iso3, country, year, region, SUMMARY, ranks, areas,
  components, subcomponents, GDI, raw 'data' inputs for 1C) from the EFW master xlsx.
  Header parsing reuses find_header_row / classify_index_columns from the previous run's
  extract_efw_trends.py (verbatim copy: scripts/lib_extract_efw_trends_efw2026.py).
- aggregate(): recomputes components -> areas -> summary with the index's averaging rules.
- write_sheet(): writes one report table as one sheet of the tables workbook.
"""
import importlib.util
import logging
import os
import sys

import numpy as np
import pandas as pd
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
# the package root holds config/; every relative path in the
# config is resolved against it. Outputs go to paths.run_dir (default build/efw2026).
PKG = os.path.abspath(os.path.join(HERE, "..", ".."))
CONFIG = os.environ.get("TEFA_CONFIG", os.path.join(PKG, "config", "config_efw2026.yaml"))


def _abs(v):
    return v if os.path.isabs(v) else os.path.normpath(os.path.join(PKG, v))


def load_config():
    with open(CONFIG, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    for k, v in cfg["paths"].items():
        if isinstance(v, str):
            cfg["paths"][k] = _abs(v)
    cfg["impact"]["prior_panel_csv"] = _abs(cfg["impact"]["prior_panel_csv"])
    cfg["public_mode"] = is_public(cfg)
    return cfg


def is_public(cfg):
    """Public mode (run_all.py --public, or config public_mode: true): skip every check that needs a restricted
    input (the 2025-edition reference file, the frozen 2025-edition panel) and the gates G1-G3. The default run keeps them."""
    return bool(cfg.get("public_mode")) or os.environ.get("TEFA_PUBLIC_MODE") == "1"


RUN = load_config()["paths"]["run_dir"]


def get_logger(name):
    os.makedirs(os.path.join(RUN, "logs"), exist_ok=True)
    lg = logging.getLogger(name)
    if not lg.handlers:
        lg.setLevel(logging.INFO)
        fh = logging.FileHandler(os.path.join(RUN, "logs", f"{name}.log"), mode="w", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        lg.addHandler(fh)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        lg.addHandler(sh)
    return lg


def prior_lib(cfg):
    path = cfg["paths"]["prior_lib"]   # resolved by load_config()
    spec = importlib.util.spec_from_file_location("prior_extract_efw_trends", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_CACHE = {}


def load_edition(cfg, ed):
    """Wide frame for one edition. Column codes follow the previous run's classifier
    (SUMMARY, SUMMARY_RANK, AREAk, AREAk_RANK, AREA2_UNADJ, 2_GDI, 1A, 1Ai, ...)."""
    if ed in _CACHE:
        return _CACHE[ed].copy()
    lib = prior_lib(cfg)
    e = cfg["editions"][ed]
    raw = pd.read_excel(cfg["paths"][f"efw_{ed}"], sheet_name=e["sheet"], header=None)
    h = lib.find_header_row(raw)
    if h != e["header_row"] - 1:
        raise ValueError(f"edition {ed}: header row found at {h + 1}, config says {e['header_row']}")
    cols, ids, _ = lib.classify_index_columns(raw, h)
    body = raw.iloc[h + 1:].reset_index(drop=True)
    df = pd.DataFrame({"iso3": body[ids["iso3"]].map(lib.norm), "country": body[ids["country"]].map(lib.norm),
                       "year": pd.to_numeric(body[ids["year"]], errors="coerce"),
                       "region": body[ids["region"]].map(lib.norm)})
    for c in cols:
        df[c["code"]] = pd.to_numeric(body[c["col"]], errors="coerce")
    # raw input share for 1C (the 'data' column right after the 1C rating)
    j1c = next(c["col"] for c in cols if c["code"] == "1C")
    if str(raw.iloc[h, j1c + 1]).strip().lower() != "data":
        raise ValueError("1C raw 'data' column not where expected")
    df["1C_data"] = pd.to_numeric(body[j1c + 1], errors="coerce")
    df = df[df.iso3.ne("") & df.year.notna()].copy()
    df["year"] = df["year"].astype(int)
    _CACHE[ed] = df
    return df.copy()


def mean_avail(frame, cols):
    cols = [c for c in cols if c in frame.columns]
    return frame[cols].mean(axis=1, skipna=True).where(frame[cols].notna().any(axis=1))


def aggregate(cfg, df, components_from_sub=True):
    """Recompute components (from subcomponents), areas and summary. Returns a new frame with
    *_calc columns; published columns are left untouched."""
    a = cfg["aggregation"]
    out = df.copy()
    comp = {}
    for c, subs in a["components_from_subcomponents"].items():
        comp[c] = mean_avail(out, subs) if components_from_sub else out[c]
        out[f"{c}_calc"] = comp[c]
    for area, comps in a["areas"].items():
        frame = pd.DataFrame({c: (out[f"{c}_calc"] if f"{c}_calc" in out else out[c]) for c in comps})
        out[f"{area}_calc"] = mean_avail(frame, comps)
    out["AREA2_calc"] = gender_adjust(out["AREA2_UNADJ_calc"], out["2_GDI"])
    out["SUMMARY_calc"] = mean_avail(pd.DataFrame({k: out[f"{k}_calc"] for k in a["summary"]}), a["summary"])
    return out


def gender_adjust(area2_unadj, gdi):
    """Area 2 gender adjustment: unadjusted rating x (1 + GDI) / 2 (config aggregation.gender_adjustment)."""
    return area2_unadj * (1 + gdi) / 2


def area_from_components(cfg, comp_values, gdi):
    """Area and summary ratings from a dict of component values (scenario / sensitivity use)."""
    a = cfg["aggregation"]
    areas = {}
    for area, comps in a["areas"].items():
        v = [comp_values[c] for c in comps if c in comp_values and pd.notna(comp_values[c])]
        areas[area] = float(np.mean(v)) if v else np.nan
    areas["AREA2"] = gender_adjust(areas["AREA2_UNADJ"], gdi)
    areas["SUMMARY"] = float(np.mean([areas[k] for k in a["summary"]]))
    return areas


def ssa_list(cfg, df):
    return sorted(df.loc[df.region == cfg["regions"]["ssa_label"], "iso3"].unique())


def comparator_sets(cfg):
    c = cfg["comparators"]
    union = sorted(set(c["SADC"]) | set(c["EAC"]))
    return {"SADC": sorted(c["SADC"]), "EAC": sorted(c["EAC"]), "SADC_EAC": union}


def fmt(v, nd=2, sign=False):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ".."
    s = f"{v:+.{nd}f}" if sign else f"{v:.{nd}f}"
    return s.replace("-", "−") if sign or v < 0 else s


def out_path(cfg, *parts):
    p = os.path.join(cfg["paths"]["run_dir"], *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def write_sheet(cfg, sheet, frame, note=None, book=None):
    """Append/replace one sheet in the tables workbook (one sheet per report table)."""
    path = out_path(cfg, book or cfg["tables_xlsx"])
    mode = "a" if os.path.exists(path) else "w"
    kw = {"if_sheet_exists": "replace"} if mode == "a" else {}
    with pd.ExcelWriter(path, engine="openpyxl", mode=mode, **kw) as xw:
        frame.to_excel(xw, sheet_name=sheet[:31], index=False, startrow=1 if note else 0)
        if note:
            xw.sheets[sheet[:31]].cell(row=1, column=1, value=note)
    return path
