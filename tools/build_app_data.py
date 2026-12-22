"""Build the tidy data behind the dashboard (app/data/) from this repository's public outputs and, for the
report extracts, the final report (Word file, read only).

    python tools/build_app_data.py --report <path/to/final_report.docx>

Without --report the existing app/data/report_extracts/ are kept and only the output-based files are rebuilt.
Every file starts with a "# Source:" line, which the dashboard shows, and a "# Built from:" line, which names the
repository file behind it. app/data/report_extracts/README.md records the SHA-256 of the report used.

Scope rules: aggregate data only. Fraser component ratings for Tanzania only; other
SADC-EAC countries at summary and area level only, except Tables 2.7-2.15 kept as printed in the report.
"""
import argparse
import hashlib
import os
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app" / "data"
EXT = DATA / "report_extracts"
TABLES = ROOT / "outputs" / "efw2026" / "tables" / "report_tables_efw2026.xlsx"
REC_1C = ROOT / "data" / "processed" / "1C" / "1C_reconciliation_efw2026.csv"
FRASER = ("Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). Economic Freedom Dataset, published in "
          "Economic Freedom of the World: 2026 Annual Report. Fraser Institute.")
AREAS = {"Summary rating": "Summary", "Area 1: Size of Government": "Area 1", "Area 2: Legal System and Property Rights": "Area 2",
         "Area 2: Legal System": "Area 2", "Area 3: Sound Money": "Area 3", "Area 4: Freedom to Trade": "Area 4",
         "Area 4: Freedom to Trade Internationally": "Area 4", "Area 5: Regulation": "Area 5"}
COMP_RE = re.compile(r"^([1-5][A-H](?:[ivx]+)?)\s+(.*)$")
NUM_RANK = re.compile(r"^\s*([−\-+]?\d+(?:\.\d+)?)\s*(?:\((\d+)\))?\s*$")


def num(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    s = str(s).replace("−", "-").replace("–", "-").strip()
    try:
        return float(s)
    except ValueError:
        return None


def split_rating(s):
    m = NUM_RANK.match(str(s).replace("−", "-"))
    return (float(m.group(1)), int(m.group(2)) if m.group(2) else None) if m else (None, None)


def write(df, path, source, built_from=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(f"# Source: {source}\n")
        if built_from:
            f.write(f"# Built from: {built_from}\n")
        df.to_csv(f, index=False)
    return path


def sheet(name, as_text=False):
    """as_text: keep every cell as printed (e.g. "+0.27", "0.10"); pandas would otherwise turn a column whose
    cells all look numeric into floats and drop the sign and trailing zeros."""
    return pd.read_excel(TABLES, sheet_name=name, header=1, dtype=str if as_text else None)


def outputs_based():
    src = "outputs/efw2026/tables/report_tables_efw2026.xlsx"
    # 1. Tanzania summary and area ratings 2014-2024 (Table 2.1)
    t = sheet("T2.1")
    rows = []
    for _, r in t.iterrows():
        if not str(r["Year"]).strip().isdigit():
            continue
        for col in t.columns[1:]:
            ind = "Summary" if str(col).startswith("Summary rating") else AREAS.get(col)
            if ind:
                v, rk = split_rating(r[col])
                rows.append(dict(year=int(r["Year"]), indicator=ind, rating=v, rank=rk))
    write(pd.DataFrame(rows), DATA / "tza_ratings_2014_2024.csv", f"Final report, Table 2.1. Data: {FRASER}", f"{src}, sheet T2.1")
    # 2. SADC-EAC summary and area ratings and ranks, 2024 (Table 2.3)
    t = sheet("T2.3")
    rows = []
    for _, r in t.iterrows():
        for col in t.columns[1:]:
            v, rk = split_rating(r[col])
            rows.append(dict(country=r["Country"], indicator=AREAS.get(col, col), rating=v, global_rank=rk))
    write(pd.DataFrame(rows), DATA / "sadc_eac_ratings_2024.csv",
          f"Final report, Table 2.3 (summary and area ratings). Data: {FRASER}", f"{src}, sheet T2.3")
    # 3. Tanzania component ratings (Tables 2.6, 2.8, 2.10, 2.12, 2.14) - Tanzania only
    rows = []
    for tb, area in (("T2.6", "Area 1"), ("T2.8", "Area 2"), ("T2.10", "Area 3"), ("T2.12", "Area 4"), ("T2.14", "Area 5")):
        t = sheet(tb)
        for _, r in t.iterrows():
            m = COMP_RE.match(str(r["Component"]))
            if not m:          # area rating / rank rows of the report table are not components
                continue
            code, name = m.group(1), m.group(2)
            for y in [c for c in t.columns if str(c).isdigit()]:
                rows.append(dict(area=area, code=code, component=name, year=int(y), rating=num(r[y]), table=tb.replace("T", "Table ")))
    write(pd.DataFrame(rows), DATA / "tza_components.csv", f"Final report, Tables 2.6, 2.8, 2.10, 2.12 and 2.14 (Tanzania). Data: {FRASER}",
          f"{src}, sheets T2.6, T2.8, T2.10, T2.12 and T2.14")
    # 4. Tables 2.7-2.15 as printed in the report (SADC-EAC members, 2024)
    rows = []
    for tb in ("T2.7", "T2.9", "T2.11", "T2.13", "T2.15"):
        t = sheet(tb, as_text=True)   # keeps the final zeros printed in the report (e.g. 5.60)
        for _, r in t.iterrows():
            for col in t.columns[1:]:
                rows.append(dict(table=tb.replace("T", "Table "), country=r["Country"], column=col, value=str(r[col])))
    write(pd.DataFrame(rows), DATA / "report_tables_2_7_to_2_15.csv",
          f"Final report, Tables 2.7, 2.9, 2.11, 2.13 and 2.15, as printed. Data: {FRASER}",
          f"{src}, sheets T2.7, T2.9, T2.11, T2.13 and T2.15")
    # 5. Group comparison 2024 (Table 2.4)
    t = sheet("T2.4")
    write(t, DATA / "tza_vs_groups_2024.csv", f"Final report, Table 2.4; group averages exclude Tanzania. Data: {FRASER}",
          f"{src}, sheet T2.4")
    # 6. Trends: Tanzania and group averages 2014-2024
    t = sheet("C5_averages_trend")
    keep = ["year", "indicator", "Tanzania", "SADC avg", "EAC avg", "SADC ∪ EAC avg", "SSA avg", "World avg"]
    t = t[[c for c in keep if c in t.columns]].melt(id_vars=["year", "indicator"], var_name="series", value_name="rating")
    t["indicator"] = t["indicator"].map(lambda s: AREAS.get(s, s))
    write(t, DATA / "trends_2014_2024.csv", f"Final report, Figures 2.1 and 2.4 (unweighted group averages, excluding Tanzania). Data: {FRASER}",
          f"{src}, sheet C5_averages_trend")
    # 7. Decomposition (Table 2.2 / Figure 2.2), Tanzania
    write(sheet("D2.2_areas"), DATA / "decomposition_areas.csv", f"Final report, Table 2.2 and Figure 2.2. Data: {FRASER}",
          f"{src}, sheet D2.2_areas")
    w = sheet("D2.2_within")
    write(w[w["level"] == "component"], DATA / "decomposition_components.csv",
          f"Authors' calculations behind Table 2.2 of the final report (components, Tanzania). Data: {FRASER}",
          f"{src}, sheet D2.2_within")
    # 8. Box 2.1 data
    rec = pd.read_csv(REC_1C)
    cols = ["year", "efw_1C_raw_share_pct", "efw_1C_rating", "nbs2017_23_c_all_public_pct", "nbs2019_25_rebased_c_all_public_pct",
            "wdi_implied_public_share_pct", "imf_icsd_gg_share_pct"]
    write(rec[[c for c in cols if c in rec.columns]], DATA / "box21_public_investment_share.csv",
          "Final report, Box 2.1: National Bureau of Statistics, national accounts 2017-23 and rebased 2019-25, Table 23; "
          f"IMF Investment and Capital Stock Dataset; World Development Indicators; EFW component 1C for Tanzania. {FRASER}",
          "data/processed/1C/1C_reconciliation_efw2026.csv")
    s = sheet("S6_1C_sensitivity")
    write(s, DATA / "box21_sensitivity.csv", f"Authors' calculations for Box 2.1 of the final report (illustrative, not a re-rating). Data: {FRASER}",
          f"{src}, sheet S6_1C_sensitivity")
    # 9. Impact: scenarios and reform contributions, both benchmarks
    for base, out in (("T3.1", "impact_scenarios.csv"), ("T3.2", "impact_effects.csv"), ("T3.3", "impact_cumulative_2030.csv"),
                      ("T3.4", "impact_reform_contributions.csv")):
        frames = []
        for bm, label in (("EAC3", "Kenya/Uganda/Rwanda average"), ("TOPQ", "SADC ∪ EAC top-quartile average")):
            f = sheet(f"{base}_{bm}", as_text=(base != "T3.1"))   # T3.1 ratings stay numeric (used in charts)
            f.insert(0, "benchmark", label)
            frames.append(f)
        df = pd.concat(frames, ignore_index=True)
        note = ""
        if base == "T3.4":   # wording as printed in report Table 3.4 and in the brief
            col = "Growth effect, core (pp)"
            b1 = (df["benchmark"] == "Kenya/Uganda/Rwanda average") & df.iloc[:, 1].astype(str).str.match(r"B1\b")
            assert b1.sum() == 1, "B1 row of T3.4_EAC3 not found"
            df.loc[b1, col] = df.loc[b1, col].replace("Not reliable", "No effect detected")
            note = "; B1's core growth effect 'Not reliable' is shown as 'No effect detected', as printed in the report"
        write(df, DATA / out,
              f"Final report, Table {base[1:]}, for the Kenya/Uganda/Rwanda benchmark; authors' calculations for the top-quartile "
              f"benchmark. Data: {FRASER}", f"{src}, sheets {base}_EAC3 and {base}_TOPQ{note}")
    # 10. Impact: coefficients of the main specification (brief Table 3.1)
    m = sheet("M7_coefficients")
    OUT5 = {"gdppc_growth": "GDP per capita growth (% per year)", "inv_gdp": "Investment (% of GDP)",
            "fdi_gdp": "FDI inflows (% of GDP)", "exports_gdp": "Exports (% of GDP)", "emp_growth": "Employment growth (% per year)"}
    m = m[(m.spec == "A") & m.outcome.isin(OUT5) & m.variable.str.match(r"^AREA[1-5]_L1$")].copy()
    m["Outcome"] = m.outcome.map(OUT5)
    m["Area"] = m.variable.str.replace("_L1", "", regex=False).str.replace("AREA", "Area ", regex=False)
    m["stars"] = ["***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else "" for p in m.p]
    m["Coefficient"] = [f"{b:.2f}{st}" for b, st in zip(m.coef, m.stars)]
    m["SE"] = [f"({se:.2f})" for se in m.se]
    m["outcome_order"] = m.outcome.map(list(OUT5).index)
    m = m.sort_values(["outcome_order", "Area"])
    write(m[["Outcome", "Area", "Coefficient", "SE", "coef", "se", "p", "N", "countries", "sample"]], DATA / "impact_coefficients.csv",
          "Economic Impact Modelling Brief, Table 3.1: effect of a one-point increase in each EFW "
          "area rating (lagged one year) on the outcome; country and year fixed effects, standard errors clustered by "
          f"country (in parentheses); *** p<0.01, ** p<0.05, * p<0.10. Steady-state associations, not forecasts. Data: {FRASER}",
          f"{src}, sheet M7_coefficients, specification A")


def docx_blocks(path):
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(path)
    heads, cap, out = {}, None, []
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(el, d)
            t = p.text.strip()
            st = p.style.name if p.style is not None else ""
            if st.startswith("Heading") and t:
                lvl = int(st.split()[-1]) if st.split()[-1].isdigit() else 1
                heads = {k: v for k, v in heads.items() if k < lvl}
                heads[lvl] = t
            if re.match(r"^Table \d", t) and "\t" not in t:
                cap = t
        elif tag == "tbl":
            rows = [[c.text.strip() for c in r.cells] for r in Table(el, d).rows]
            out.append(dict(caption=cap, heading=" > ".join(heads[k] for k in sorted(heads)), rows=rows))
            cap = None
    return out


def frame(rows):
    return pd.DataFrame(rows[1:], columns=rows[0])


def report_based(report):
    sha = hashlib.sha256(Path(report).read_bytes()).hexdigest()
    tag = "Final report"
    bl = docx_blocks(report)
    by_cap = {re.match(r"^Table ([\d.]+)", b["caption"]).group(1): b for b in bl if b["caption"]}
    by_app = {}
    for b in bl:
        m = re.search(r"Appendix (\d+):", b["heading"])
        if m:
            by_app.setdefault(int(m.group(1)), []).append(b)

    def sections(rows):
        """Rows whose cells all repeat one label are section headers -> carry them as a column."""
        out, sec = [], ""
        for r in rows[1:]:
            if len(set(r)) == 1:
                sec = r[0]
                continue
            out.append([sec] + r)
        return pd.DataFrame(out, columns=["section"] + rows[0])

    # Appendix 8: other countries at summary/area level only; component rows keep Tanzania and group averages
    a8 = by_app[8][0]["rows"]
    df = sections(a8)
    other = [c for c in df.columns if c not in ("section", "Indicator", "Tanzania") and "average" not in c]
    is_comp = df["Indicator"].str.match(r"^[1-5][A-H]")
    df.loc[is_comp, other] = ""
    write(df, EXT / "appendix8_competitiveness_dashboard.csv",
          f"{tag}, Appendix 8. Component rows show Tanzania and group averages only. Data: {FRASER}")
    # Box 2.1 text
    box = next(b for b in bl if b["rows"] and b["rows"][0][0].startswith("Box 2.1"))
    paras = [p.strip() for p in box["rows"][0][0].split("\n") if p.strip()]
    write(pd.DataFrame({"paragraph": paras}), EXT / "box_2_1_text.csv", f"{tag}, Box 2.1")
    # Reform Matrix tracker: Appendix 4 (actions, indicators, timeline, responsibilities) + 7 (tier) + 5 (status)
    a4 = sections(by_app[4][0]["rows"])
    a4.insert(1, "ref", a4["Policy area"].str.extract(r"^(B\d+)")[0])
    a4["action"] = a4["Policy area"].str.replace(r"^B\d+\.\s*", "", regex=True)
    a7 = sections(by_app[7][0]["rows"])[["Ref.", "Tier", "Evidence", "Economic impact", "EFW rating effect", "Feasibility",
                                         "Stakeholder support", "Timeline"]]
    a7 = a7.rename(columns={"Ref.": "ref", "Timeline": "Timeline (priority matrix)"})
    a5 = frame(by_app[5][0]["rows"])[["Ref.", "Baseline status", "Basis for baseline status"]].rename(columns={"Ref.": "ref"})
    rm = a4.merge(a7, on="ref", how="left").merge(a5, on="ref", how="left")
    rm = rm.rename(columns={"section": "area", "Responsibilities": "Lead institutions", "Baseline status": "Status"})
    write(rm[["ref", "action", "area", "Tier", "Lead institutions", "Status", "Success indicators", "Action steps", "Timeline",
              "Basis for baseline status", "Evidence", "Economic impact", "EFW rating effect", "Feasibility", "Stakeholder support"]],
          EXT / "reform_matrix_tracker.csv", f"{tag}, Appendix 4 (Reform Matrix), Appendix 7 (tier), Appendix 5 (baseline status)")
    # Progress on the 2024 recommendations: Table 4.1 + Appendix 3 (headline recommendations)
    write(frame(by_cap["4.1"]["rows"]), EXT / "table_4_1_progress_by_pillar.csv", f"{tag}, Table 4.1")
    write(sections(by_app[3][0]["rows"]).rename(columns={"section": "pillar"}), EXT / "appendix3_headline_recommendations.csv",
          f"{tag}, Appendix 3 (headline recommendations of the 2024 Audit)")
    write(sections(by_app[3][1]["rows"]).rename(columns={"section": "policy_area"}), EXT / "appendix3_policy_actions.csv",
          f"{tag}, Appendix 3 (policy areas and principal actions)")
    # M&E indicators: Appendix 6
    write(sections(by_app[6][0]["rows"]), EXT / "appendix6_me_indicators.csv", f"{tag}, Appendix 6 (M&E framework). EFW baselines: {FRASER}")
    # Gender and inclusion: Tables 4.7, 4.8
    write(frame(by_cap["4.7"]["rows"]), EXT / "table_4_7_gender_indicators.csv", f"{tag}, Table 4.7")
    write(frame(by_cap["4.8"]["rows"]), EXT / "table_4_8_inclusion_features.csv", f"{tag}, Table 4.8")
    (EXT / "README.md").write_text(
        "# Report extracts\n\n"
        "The figures in this folder come from the **final report**, corrected version of 22 December 2026.\n\n"
        "- Report: *Tanzania Economic Freedom Audit 2026 Report (2025 Reporting Year)*, https://doi.org/10.5281/zenodo.24439592\n"
        f"- SHA-256 of the Word file used: `{sha}`\n"
        "- Licence: © 2026 Liberty Sparks, CC BY-NC-ND 4.0 (copied from the report)\n\n"
        "**To re-sync:** run `python tools/build_app_data.py --report <final report .docx>`. The first line of "
        "each extract (`# Source:`) names the part of the report it comes from.\n\n"
        "| File | Report source |\n|---|---|\n"
        "| `appendix8_competitiveness_dashboard.csv` | Appendix 8 (component rows: Tanzania and group averages only) |\n"
        "| `box_2_1_text.csv` | Box 2.1 |\n"
        "| `reform_matrix_tracker.csv` | Appendices 4, 5 and 7 |\n"
        "| `table_4_1_progress_by_pillar.csv` | Table 4.1 |\n"
        "| `appendix3_headline_recommendations.csv`, `appendix3_policy_actions.csv` | Appendix 3 |\n"
        "| `appendix6_me_indicators.csv` | Appendix 6 |\n"
        "| `table_4_7_gender_indicators.csv`, `table_4_8_inclusion_features.csv` | Tables 4.7 and 4.8 |\n",
        encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=os.environ.get("TEFA_FINAL_REPORT"))
    a = ap.parse_args()
    outputs_based()
    if a.report:
        report_based(a.report)
    files = sorted(p.relative_to(ROOT).as_posix() for p in DATA.rglob("*.csv") if p.name != "SOURCES.csv")
    rows = [dict(file=f, source=open(ROOT / f, encoding="utf-8").readline()[len("# Source: "):].strip()) for f in files]
    pd.DataFrame(rows).to_csv(DATA / "SOURCES.csv", index=False)
    print(f"{len(files)} data files written to app/data/")


if __name__ == "__main__":
    main()
