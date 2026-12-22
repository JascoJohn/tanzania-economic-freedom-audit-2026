"""
Chapter 2 table builders (new in this run; no previous script built these tables).
Each builder returns a Tab: header + rows of Cell(text, value, rank, ...) so that the same
object can be (i) written to the tables workbook and (ii) compared cell-by-cell with 2025-edition reference.

Builders take an edition frame and explicit years / country lists, so the 2025-edition gate
(2025-edition reference layout, old six comparators) and the 2026 run use identical code.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MINUS = "−"

AREA_LABEL = {
    "AREA1": "Area 1: Size of Government",
    "AREA2": "Area 2: Legal System and Property Rights",
    "AREA3": "Area 3: Sound Money",
    "AREA4": "Area 4: Freedom to Trade Internationally",
    "AREA5": "Area 5: Regulation",
}
AREA_SHORT = {"AREA1": "Area 1: Size of Government", "AREA2": "Area 2: Legal System and Property Rights",
              "AREA3": "Area 3: Sound Money", "AREA4": "Area 4: Freedom to Trade", "AREA5": "Area 5: Regulation"}
COMP_LABEL = {
    "1A": "1A Government consumption", "1B": "1B Transfers and subsidies", "1C": "1C Government investment",
    "1D": "1D Top marginal tax rate", "1E": "1E State ownership of assets",
    "2A": "2A Judicial independence", "2B": "2B Impartial courts", "2C": "2C Property rights",
    "2D": "2D Military interference", "2E": "2E Integrity of the legal system", "2F": "2F Contracts",
    "2G": "2G Real property", "2H": "2H Police and crime",
    "3A": "3A Money growth", "3B": "3B Standard deviation of inflation", "3C": "3C Inflation, most recent year",
    "3D": "3D Foreign currency bank accounts",
    "4Ai": "4Ai Trade tax revenue", "4Aii": "4Aii Mean tariff rate", "4Aiii": "4Aiii Standard deviation of tariff rates",
    "4A": "4A Tariffs", "4Bi": "4Bi Non-tariff trade barriers", "4Bii": "4Bii Costs of importing and exporting",
    "4B": "4B Regulatory trade barriers", "4C": "4C Black-market exchange rates", "4Di": "4Di Financial openness",
    "4Dii": "4Dii Capital controls", "4Diii": "4Diii Freedom of foreigners to visit",
    "4Div": "4Div Protection of foreign assets", "4D": "4D Controls on movement of capital and people",
    "5Ai": "5Ai Ownership of banks", "5Aii": "5Aii Private sector credit", "5Aiii": "5Aiii Interest rate controls",
    "5A": "5A Credit market regulation", "5B": "5B Labour market regulation", "5Ci": "5Ci Regulatory burden",
    "5Cii": "5Cii Bureaucracy costs", "5Ciii": "5Ciii Impartial public administration", "5Civ": "5Civ Tax compliance",
    "5C": "5C Business regulation", "5D": "5D Freedom to enter markets and compete",
}
COMPONENT_TABLES = {
    "T2.6": ("AREA1", ["1A", "1B", "1C", "1D", "1E"], True, False),
    "T2.8": ("AREA2", ["2A", "2B", "2C", "2D", "2E", "2F", "2G", "2H"], False, True),
    "T2.10": ("AREA3", ["3A", "3B", "3C", "3D"], True, False),
    "T2.12": ("AREA4", ["4Ai", "4Aii", "4Aiii", "4A", "4Bi", "4Bii", "4B", "4C", "4Di", "4Dii", "4Diii", "4Div", "4D"],
              False, False),
    "T2.14": ("AREA5", ["5Ai", "5Aii", "5Aiii", "5A", "5B", "5Ci", "5Cii", "5Ciii", "5Civ", "5C", "5D"], False, False),
}
AREA_N = {"AREA1": "Area 1", "AREA2": "Area 2", "AREA3": "Area 3", "AREA4": "Area 4", "AREA5": "Area 5"}


@dataclass
class Cell:
    text: str
    value: float = None
    rank: int = None
    rank_from: int = None
    rank_to: int = None
    places: float = None
    alt: list = None          # values under the 2025-edition reference's alternative rounding conventions (gate only)


@dataclass
class Tab:
    name: str
    title: str
    header: list
    rows: list = field(default_factory=list)
    note: str = ""

    def frame(self):
        return pd.DataFrame([[c.text for c in r] for r in self.rows], columns=self.header)


def f2(v):
    return ".." if v is None or pd.isna(v) else f"{v:.2f}"


def sgn(v):
    if v is None or pd.isna(v):
        return ".."
    r = round(v, 2)
    if r == 0:
        return "0.00"
    return (f"+{r:.2f}" if r > 0 else f"{MINUS}{abs(r):.2f}")


def L(t):
    return Cell(t)


def r2(v):
    """Round to 2 dp exactly as the value is displayed (f2). Built-in round() on numpy floats rounds half to
    even (6.205 -> 6.20 while f2 prints 6.21); this keeps a change equal to the difference of the printed values."""
    return float(f"{float(v):.2f}")


def rdiff(a, b):
    """Presentation rule (as 2025-edition reference): change/gap = difference of the ratings rounded to 2 dp (as displayed)."""
    if a is None or b is None or pd.isna(a) or pd.isna(b):
        return np.nan
    return round(r2(a) - r2(b), 2)


def V(v):
    return Cell(f2(v), value=v)


def D(v, alt=None):
    return Cell(sgn(v), value=v, alt=alt)


def Va(v, v_rounded_mean):
    """Group average; alternative (mean of rounded country values) kept for the gate."""
    return Cell(f2(v), value=v, alt=[("mean of rounded country values", v_rounded_mean)])


def Dg(tz, avg, avg_rounded_mean):
    return D(rdiff(tz, avg), alt=[("gap to mean of rounded values", round(tz, 2) - round(avg_rounded_mean, 2))])


def Dd(a1, a0):
    """Change = difference of rounded ratings; alternatives (unrounded difference; the half-even rounding used
    before 24 Nov 2026, which the reference tables reflect) kept for the gate."""
    alt = [("unrounded difference", a1 - a0)]
    if a1 is not None and a0 is not None and not (pd.isna(a1) or pd.isna(a0)):
        alt.append(("difference of half-even rounded ratings (convention of the reference tables)",
                    round(round(np.float64(a1), 2) - round(np.float64(a0), 2), 2)))
    return D(rdiff(a1, a0), alt=alt)


def VR(v, rk):
    if v is None or pd.isna(v):
        return Cell("..")
    return Cell(f"{v:.2f} ({int(rk)})" if pd.notna(rk) else f"{v:.2f}", value=v,
                rank=int(rk) if pd.notna(rk) else None)


def R(rk):
    return Cell(".." if pd.isna(rk) else f"{int(rk)}", value=None if pd.isna(rk) else float(rk))


def places(r0, r1):
    if pd.isna(r0) or pd.isna(r1):
        return Cell("..")
    p = int(r0) - int(r1)
    t = f"+{p} places" if p > 0 else (f"{MINUS}{abs(p)} places" if p < 0 else "0 places")
    return Cell(t, places=float(p))


class Data:
    def __init__(self, cfg, df):
        self.cfg, self.df = cfg, df
        self.idx = df.set_index(["iso3", "year"])
        self.ssa = df.loc[df.region == cfg["regions"]["ssa_label"], "iso3"].unique()

    def v(self, iso, year, code):
        try:
            return self.idx.at[(iso, year), code]
        except KeyError:
            return np.nan

    def rank(self, iso, year, code):
        rc = "SUMMARY_RANK" if code == "SUMMARY" else f"{code}_RANK"
        return self.v(iso, year, rc)

    def avg(self, isos, year, code, exclude=None):
        s = self.df[(self.df.year == year) & self.df.iso3.isin(isos)]
        if exclude:
            s = s[~s.iso3.isin(exclude)]
        return s[code].mean()

    def avg_rounded(self, isos, year, code, exclude=None):
        s = self.df[(self.df.year == year) & self.df.iso3.isin(isos)]
        if exclude:
            s = s[~s.iso3.isin(exclude)]
        return s[code].round(2).mean()

    def n_avg(self, isos, year, code, exclude=None):
        s = self.df[(self.df.year == year) & self.df.iso3.isin(isos)]
        if exclude:
            s = s[~s.iso3.isin(exclude)]
        return int(s[code].notna().sum())

    def ssa_avg(self, year, code):
        return self.avg(self.ssa, year, code)

    def world_avg(self, year, code):
        return self.df[self.df.year == year][code].mean()


# ------------------------------------------------------------------ Table 2.1 / 2.2
def t21(d, iso, y0, y1, of_n):
    header = ["Year", "Summary rating (rank)", "Area 1: Size of Government", "Area 2: Legal System and Property Rights",
              "Area 3: Sound Money", "Area 4: Freedom to Trade", "Area 5: Regulation"]
    t = Tab("T2.1", f"Tanzania's EFW summary and area ratings, {y0}–{y1}", header)
    for y in range(y0, y1 + 1):
        t.rows.append([L(str(y)), VR(d.v(iso, y, "SUMMARY"), d.rank(iso, y, "SUMMARY"))] +
                      [V(d.v(iso, y, f"AREA{k}")) for k in range(1, 6)])
    t.rows.append([L(f"Change {y0}–{y1}")] +
                  [Dd(d.v(iso, y1, c), d.v(iso, y0, c)) for c in ["SUMMARY"] + [f"AREA{k}" for k in range(1, 6)]])
    return t


def t22(d, iso, y0, y1):
    header = ["Area", f"Rating, {y0}", f"Rating, {y1}", "Change in rating",
              "Contribution to change in summary rating", f"Global rank, {y0} → {y1}"]
    t = Tab("T2.2", f"Change in ratings and ranks by area, and contribution to the change in the summary rating, "
                    f"{y0}–{y1}", header)
    tot = 0.0
    for k in range(1, 6):
        c = f"AREA{k}"
        a0, a1 = d.v(iso, y0, c), d.v(iso, y1, c)
        r0, r1 = d.rank(iso, y0, c), d.rank(iso, y1, c)
        tot += (a1 - a0) / 5
        t.rows.append([L(AREA_LABEL[c]), V(a0), V(a1), D(rdiff(a1, a0)), D(rdiff(a1, a0) / 5),
                       Cell(f"{int(r0)} → {int(r1)}", rank_from=int(r0), rank_to=int(r1))])
    s0, s1 = d.v(iso, y0, "SUMMARY"), d.v(iso, y1, "SUMMARY")
    r0, r1 = d.rank(iso, y0, "SUMMARY"), d.rank(iso, y1, "SUMMARY")
    t.rows.append([L("Summary rating"), V(s0), V(s1), D(rdiff(s1, s0)), D(rdiff(s1, s0)),
                   Cell(f"{int(r0)} → {int(r1)}", rank_from=int(r0), rank_to=int(r1))])
    t.note = (f"Contribution = one-fifth of each area's change (changes are differences of ratings rounded to 2 dp, "
              f"as in 2025-edition reference; exact values in sheet D2.2_areas). Sum of area contributions (unrounded) = {tot:.4f}; "
              f"published summary change = {s1 - s0:.4f}; difference reflects rounding of the published summary.")
    return t


# ------------------------------------------------------------------ component tables
def component_table(d, name, iso, years, of_n, title_years):
    area, comps, ssa_row, area2 = COMPONENT_TABLES[name]
    y0, y1 = years[0], years[-1]
    header = ["Component"] + [str(y) for y in years] + [f"Change {y0}–{y1}"]
    num = AREA_N[area]
    t = Tab(name, f"Tanzania's {num} component ratings, {title_years}", header)
    for c in comps:
        t.rows.append([L(COMP_LABEL[c])] + [V(d.v(iso, y, c)) for y in years] +
                      [Dd(d.v(iso, y1, c), d.v(iso, y0, c))])
    if area2:
        t.rows.append([L("Area 2, unadjusted")] + [V(d.v(iso, y, "AREA2_UNADJ")) for y in years] +
                      [Dd(d.v(iso, y1, "AREA2_UNADJ"), d.v(iso, y0, "AREA2_UNADJ"))])
        t.rows.append([L("Area 2, gender-adjusted")] + [V(d.v(iso, y, "AREA2")) for y in years] +
                      [Dd(d.v(iso, y1, "AREA2"), d.v(iso, y0, "AREA2"))])
    else:
        t.rows.append([L(f"{num} rating")] + [V(d.v(iso, y, area)) for y in years] +
                      [Dd(d.v(iso, y1, area), d.v(iso, y0, area))])
    t.rows.append([L(f"{num} global rank ({of_n})")] + [R(d.rank(iso, y, area)) for y in years] +
                  [places(d.rank(iso, y0, area), d.rank(iso, y1, area))])
    if ssa_row:
        t.rows.append([L("Sub-Saharan Africa average")] + [V(d.ssa_avg(y, area)) for y in years] +
                      [Dd(d.ssa_avg(y1, area), d.ssa_avg(y0, area))])
    return t


# ------------------------------------------------------------------ comparator tables
def country_name(d, iso):
    s = d.df.loc[d.df.iso3 == iso, "country"]
    return s.iloc[0] if len(s) else iso


def t23(d, countries, year, avg_rows, name="T2.3", title=None):
    header = ["Country", "Summary rating"] + [AREA_SHORT[f"AREA{k}"].replace("and Property Rights", "").strip()
                                              for k in range(1, 6)]
    header[3] = "Area 2: Legal System"
    t = Tab(name, title or f"EFW ratings and ranks of Tanzania and comparator countries, {year}", header)
    for iso in countries:
        t.rows.append([L(country_name(d, iso))] +
                      [VR(d.v(iso, year, c), d.rank(iso, year, c)) for c in ["SUMMARY"] + [f"AREA{k}" for k in range(1, 6)]])
    for lab, fn in avg_rows:
        t.rows.append([L(lab)] + [V(fn(year, c)) for c in ["SUMMARY"] + [f"AREA{k}" for k in range(1, 6)]])
    return t


def t24_old(d, iso, year, groups):
    """2025-edition reference layout: Tanzania vs EAC peer average and continental benchmark average."""
    (g1n, g1), (g2n, g2) = groups
    header = ["Indicator", "Tanzania", "EAC peer average", "Gap with EAC peers", "Continental benchmark average",
              "Gap with benchmarks", "Sub-Saharan Africa average"]
    t = Tab("T2.4", f"Tanzania's ratings compared with comparator group averages, {year}", header)
    for c in ["SUMMARY"] + [f"AREA{k}" for k in range(1, 6)]:
        tz = d.v(iso, year, c)
        a1, a2 = d.avg(g1, year, c), d.avg(g2, year, c)
        lab = "Summary rating" if c == "SUMMARY" else AREA_SHORT[c]
        r1_, r2_ = d.avg_rounded(g1, year, c), d.avg_rounded(g2, year, c)
        t.rows.append([L(lab), V(tz), Va(a1, r1_), Dg(tz, a1, r1_), Va(a2, r2_), Dg(tz, a2, r2_),
                       V(d.ssa_avg(year, c))])
    return t


def indicator_table(d, name, title, countries, year, y0, spec, avg_rows=()):
    """Generic comparator indicator table (Tables 2.7, 2.9, 2.11, 2.13, 2.15).
    spec: list of (header, kind, code) with kind in {'vr', 'v', 'chg'}."""
    header = ["Country"] + [h for h, _, _ in spec]
    t = Tab(name, title, header)
    for iso in countries:
        row = [L(country_name(d, iso))]
        for _, kind, code in spec:
            if kind == "vr":
                row.append(VR(d.v(iso, year, code), d.rank(iso, year, code)))
            elif kind == "v":
                row.append(V(d.v(iso, year, code)))
            elif kind == "chg":
                row.append(Dd(d.v(iso, year, code), d.v(iso, y0, code)))
            elif kind == "na":
                row.append(L("not updated"))
        t.rows.append(row)
    for lab, fn, kinds in avg_rows:
        row = [L(lab)]
        for (_, kind, code), show in zip(spec, kinds):
            if not show:
                row.append(L(".."))
            elif kind == "chg":
                row.append(Dd(fn(year, code), fn(y0, code)))
            else:
                row.append(V(fn(year, code)))
        t.rows.append(row)
    return t


INDICATOR_SPECS = {
    "T2.7": ("Size of Government indicators, Tanzania and comparator countries",
             lambda y, y0: [(f"Area 1 rating (rank), {y}", "vr", "AREA1"), (f"Change in Area 1 rating, {y0}–{y}", "chg", "AREA1"),
                            (f"1C Government investment, {y}", "v", "1C")], (True, True, False)),
    "T2.9": ("Legal system and rule of law indicators, Tanzania and comparator countries",
             lambda y, y0: [(f"Area 2 rating (rank), {y}", "vr", "AREA2"), ("Area 2 rating, unadjusted", "v", "AREA2_UNADJ"),
                            ("2C Property rights", "v", "2C"), ("2B Impartial courts", "v", "2B")], None),
    "T2.11": ("Sound Money indicators, Tanzania and comparator countries",
              lambda y, y0: [(f"Area 3 rating (rank), {y}", "vr", "AREA3"), (f"Change in Area 3 rating, {y0}–{y}", "chg", "AREA3"),
                             ("3C Inflation, most recent year", "v", "3C"), ("3D Foreign currency bank accounts", "v", "3D")],
              (True, True, False, False)),
    "T2.13": ("Freedom to Trade indicators, Tanzania and comparator countries",
              lambda y, y0: [(f"Area 4 rating (rank), {y}", "vr", "AREA4"), (f"Change in Area 4 rating, {y0}–{y}", "chg", "AREA4"),
                             ("4B Regulatory trade barriers", "v", "4B"), ("4Dii Capital controls", "v", "4Dii")],
              (True, True, False, False)),
    "T2.15": ("Regulation indicators, Tanzania and comparator countries",
              lambda y, y0: [("Area 5 rating (rank)", "vr", "AREA5"), ("5A Credit market regulation", "v", "5A"),
                             ("5B Labour market regulation", "v", "5B"), ("5Cii Bureaucracy costs", "v", "5Cii"),
                             ("5Civ Tax compliance", "v", "5Civ")], None),
}
