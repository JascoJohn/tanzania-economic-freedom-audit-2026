"""
Step 5 - comparators: SADC ∪ EAC (ISO lists in config), EFW 2026 edition, latest year.

Outputs (tables/report_tables_efw2026.xlsx):
  T2.3   ratings and ranks of Tanzania and every rated SADC ∪ EAC member (replaces 2025-edition reference Table 2.3)
  T2.4   gap table: Tanzania vs SADC, EAC, SADC ∪ EAC, SSA and world averages (replaces Table 2.4)
  C5_rank_within_set     Tanzania's rank within the set, summary and each area
  C5_outperforms         named list of members Tanzania outperforms, summary and each area
  C5_averages_trend      group averages 2014-2024 (+ number of countries averaged)
  T2.7, T2.9, T2.11, T2.13, T2.15  indicator tables on the new set
  APPX_old6_crosswalk    old six-country set (appendix only): 2025-edition reference (2023, 2025 ed.) vs 2026 ed. 2023 and 2024
Figures: F2.3_ranked_bar_<year>_efw2026 (summary + each area), F2.5_trends_summary_efw2026,
         F2.5_trends_areas_efw2026 (small multiples) - PNG 300 dpi + SVG
Log: logs/05_comparators_efw2026.log (unrated members by year)
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import ch2_build_efw2026 as B
import reference_parse_efw2026 as P
import efw_common_efw2026 as C

CODES = ["SUMMARY"] + [f"AREA{k}" for k in range(1, 6)]
LAB = {"SUMMARY": "Summary rating", **B.AREA_SHORT}


def ordinal(n):
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def style(ax, cfg):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#b5b4ae")
    ax.tick_params(colors=cfg["figures"]["text_secondary"], labelsize=8)
    ax.grid(axis="y", color="#ecebe6", lw=0.6)
    ax.set_axisbelow(True)


def save(fig, cfg, stem):
    for ext in ("png", "svg"):
        fig.savefig(C.out_path(cfg, "figures", f"{stem}_efw2026.{ext}"), dpi=cfg["figures"]["dpi"],
                    bbox_inches="tight")
    plt.close(fig)


def main():
    cfg = C.load_config()
    log = C.get_logger("05_comparators_efw2026")
    df = C.load_edition(cfg, "2026")
    d = B.Data(cfg, df)
    sets = C.comparator_sets(cfg)
    focus = cfg["comparators"]["focus"]
    w = cfg["window"]["2026"]
    y0, y1 = w["start"], w["end"]
    excl = [focus] if cfg["comparator_averages"]["exclude_focus"] else None
    of_n = cfg["validation"]["n_rated_label"]

    # ---------------- membership / unrated ----------------
    for name in ("SADC", "EAC"):
        for y in range(y0, y1 + 1):
            rated = set(df[(df.year == y) & df.iso3.isin(sets[name]) & df.SUMMARY.notna()].iso3)
            unrated = sorted(set(sets[name]) - rated)
            if y in (y0, y1) or unrated != prev.get(name):
                log.info("%s %d: %d of %d members rated; unrated: %s", name, y, len(rated), len(sets[name]),
                         ", ".join(unrated) or "none")
            prev[name] = unrated
    members = df[(df.year == y1) & df.iso3.isin(sets["SADC_EAC"]) & df.SUMMARY.notna()]
    members = members.sort_values("SUMMARY", ascending=False)
    rated = list(members.iso3)
    log.info("SADC ∪ EAC: %d members in config, %d rated in %d", len(sets["SADC_EAC"]), len(rated), y1)

    def grp(isos):
        return lambda y, c: d.avg(isos, y, c, exclude=excl)

    avg_rows = [("SADC average (excl. Tanzania)", grp(sets["SADC"])), ("EAC average (excl. Tanzania)", grp(sets["EAC"])),
                ("SADC ∪ EAC average (excl. Tanzania)", grp(sets["SADC_EAC"])),
                ("Sub-Saharan Africa average", d.ssa_avg), ("World average", d.world_avg)]

    # ---------------- T2.3 / T2.4 ----------------
    t23 = B.t23(d, rated, y1, avg_rows, title=f"EFW ratings and ranks of Tanzania and SADC ∪ EAC members, {y1}")
    C.write_sheet(cfg, "T2.3", t23.frame(), note=f"Table 2.3 (replaced): {t23.title}. Ranks are global ({of_n}). "
                                                 f"Members ordered by summary rating; group averages unweighted.")
    within = []
    outp = []
    for c in CODES:
        s = df[(df.year == y1) & df.iso3.isin(rated)].set_index("iso3")[c].dropna().sort_values(ascending=False)
        pos = list(s.index).index(focus) + 1
        within.append({"indicator": LAB[c], "Tanzania rating": round(s[focus], 2),
                       "rank within SADC ∪ EAC": f"{ordinal(pos)} of {len(s)}",
                       "global rank": int(d.rank(focus, y1, c)), "set leader": d.df.loc[d.df.iso3 == s.index[0], "country"].iloc[0],
                       "leader rating": round(s.iloc[0], 2)})
        below = s[s < s[focus]]
        outp.append({"indicator": LAB[c], "number outperformed": len(below), "of": len(s) - 1,
                     "countries Tanzania outperforms": "; ".join(B.country_name(d, i) for i in below.index)})
        log.info("%s: Tanzania %s of %d in SADC ∪ EAC; outperforms %d", LAB[c], ordinal(pos), len(s), len(below))
    within, outp = pd.DataFrame(within), pd.DataFrame(outp)
    C.write_sheet(cfg, "C5_rank_within_set", within, note=f"Tanzania's position within SADC ∪ EAC, {y1}")
    C.write_sheet(cfg, "C5_outperforms", outp, note=f"Members of SADC ∪ EAC rated below Tanzania, {y1}")

    hdr = ["Indicator", "Tanzania", "Rank within SADC ∪ EAC"]
    groups = [("SADC", grp(sets["SADC"])), ("EAC", grp(sets["EAC"])), ("SADC ∪ EAC", grp(sets["SADC_EAC"])),
              ("Sub-Saharan Africa", d.ssa_avg), ("World", d.world_avg)]
    for g, _ in groups:
        hdr += [f"{g} average", f"Gap with {g}"]
    rows = []
    for c, wr in zip(CODES, within.itertuples()):
        tz = d.v(focus, y1, c)
        r = [B.L(LAB[c]), B.V(tz), B.L(wr[3])]
        for _, fn in groups:
            av = fn(y1, c)
            r += [B.V(av), B.D(B.rdiff(tz, av))]
        rows.append(r)
    t24 = B.Tab("T2.4", f"Tanzania's ratings compared with comparator group averages, {y1}", hdr, rows)
    C.write_sheet(cfg, "T2.4", t24.frame(), note=f"Table 2.4 (replaced): {t24.title}. Group averages unweighted, "
                                                 "excluding Tanzania; gap = Tanzania minus average (rounded values).")

    # ---------------- indicator tables on the new set ----------------
    for name, (title, spec, kinds) in B.INDICATOR_SPECS.items():
        area = spec(y1, y0)[0][2]
        order = list(df[(df.year == y1) & df.iso3.isin(rated)].sort_values(area, ascending=False).iso3)
        k = kinds or tuple(True for _ in spec(y1, y0))
        ar = [(lab, fn, k) for lab, fn in avg_rows]
        t = B.indicator_table(d, name, f"{title}, {y1}", order, y1, y0, spec(y1, y0), ar)
        note = f"Table {name[1:]}: {t.title} (SADC ∪ EAC, ordered by area rating)."
        if name == "T2.9":
            note += " The WJP Rule of Law column of 2025-edition reference is not an EFW variable and is not updated here."
        C.write_sheet(cfg, name, t.frame(), note=note)

    # ---------------- trend averages ----------------
    tr = []
    for y in range(y0, y1 + 1):
        for c in CODES:
            row = {"year": y, "indicator": LAB[c], "Tanzania": d.v(focus, y, c)}
            for g, isos in (("SADC", sets["SADC"]), ("EAC", sets["EAC"]), ("SADC ∪ EAC", sets["SADC_EAC"])):
                row[f"{g} avg"] = d.avg(isos, y, c, exclude=excl)
                row[f"{g} n"] = d.n_avg(isos, y, c, exclude=excl)
            row["SSA avg"] = d.ssa_avg(y, c)
            row["SSA n"] = d.n_avg(d.ssa, y, c)
            row["World avg"] = d.world_avg(y, c)
            tr.append(row)
    tr = pd.DataFrame(tr)
    C.write_sheet(cfg, "C5_averages_trend", tr.round(3),
                  note="Unweighted group averages (excluding Tanzania); n = countries averaged that year.")

    # ---------------- appendix: old six crosswalk ----------------
    old = cfg["comparators"]["old_six"]
    if C.is_public(cfg):
        log.info("PUBLIC MODE: APPX_old6_crosswalk is built without its 2025-edition reference columns (they come from a file "
                 "report, which is not distributed); the 2026-edition columns are computed.")
        d23 = [[]]
    else:
        d23 = P.tables_by_number(cfg["paths"]["report_docx"])["2.3"]
    dmap = {r[0]: r for r in d23[1:]}
    rows = []
    for iso in [focus] + old["EAC peers"] + old["Continental benchmarks"]:
        nm = B.country_name(d, iso)
        grpname = "Focus" if iso == focus else ("EAC peer" if iso in old["EAC peers"] else "Continental benchmark")
        r = {"country": nm, "2025-edition reference group": grpname}
        for j, c in enumerate(CODES, start=1):
            r[f"{LAB[c]} — 2025-edition reference (2023, 2025 ed.)"] = dmap.get(nm, [""] * 7)[j]
            r[f"{LAB[c]} — 2023, 2026 ed."] = f"{d.v(iso, y1 - 1, c):.2f} ({int(d.rank(iso, y1 - 1, c))})"
            r[f"{LAB[c]} — {y1}, 2026 ed."] = f"{d.v(iso, y1, c):.2f} ({int(d.rank(iso, y1, c))})"
        rows.append(r)
    for gname, isos in (("EAC peer average", old["EAC peers"]), ("Continental benchmark average", old["Continental benchmarks"])):
        r = {"country": gname, "2025-edition reference group": "average"}
        for c in CODES:
            r[f"{LAB[c]} — 2025-edition reference (2023, 2025 ed.)"] = ""
            r[f"{LAB[c]} — 2023, 2026 ed."] = f"{d.avg(isos, y1 - 1, c):.2f}"
            r[f"{LAB[c]} — {y1}, 2026 ed."] = f"{d.avg(isos, y1, c):.2f}"
        rows.append(r)
    C.write_sheet(cfg, "APPX_old6_crosswalk", pd.DataFrame(rows),
                  note=f"Appendix only: the 2025-edition reference six-country comparator set. Old source: {cfg['paths']['report_docx']}")

    # ---------------- figures ----------------
    fc = cfg["figures"]
    for c in CODES:
        s = df[(df.year == y1) & df.iso3.isin(rated)].set_index("iso3")[c].dropna().sort_values()
        fig, ax = plt.subplots(figsize=(6.5, 0.28 * len(s) + 1.2))
        colors = [fc["focus_color"] if i == focus else fc["other_color"] for i in s.index]
        ax.barh([B.country_name(d, i) for i in s.index], s.values, color=colors, height=0.7)
        for i, (iso, v) in enumerate(s.items()):
            ax.text(v + 0.05, i, f"{v:.2f}", va="center", fontsize=7,
                    color="#0b0b0b" if iso == focus else fc["text_secondary"],
                    fontweight="bold" if iso == focus else "normal")
        sv = d.avg(sets["SADC_EAC"], y1, c, exclude=excl)
        ax.axvline(sv, color=fc["text_secondary"], lw=0.8, ls="--")
        ax.text(sv, len(s) - 0.4, f" SADC ∪ EAC avg {sv:.2f}", fontsize=7, color=fc["text_secondary"])
        ax.set_xlim(0, 10)
        ax.set_xlabel("EFW rating (0–10)", fontsize=8)
        ax.set_title(f"{LAB[c]}, SADC ∪ EAC members, {y1} (Tanzania highlighted)", fontsize=9, loc="left")
        style(ax, cfg)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color="#ecebe6", lw=0.6)
        save(fig, cfg, f"F2.3_ranked_bar_{c.lower()}_{y1}")

    series = [("Tanzania", "Tanzania", fc["series_colors"]["TZA"], "-", 2.2),
              ("SADC avg", "SADC average", fc["series_colors"]["SADC"], "-", 1.6),
              ("EAC avg", "EAC average", fc["series_colors"]["EAC"], "-", 1.6),
              ("SSA avg", "Sub-Saharan Africa average", fc["series_colors"]["SSA"], "--", 1.4)]

    def trend(ax, c, labels=True):
        sub = tr[tr.indicator == LAB[c]]
        ends = []
        for col, lab, colr, ls, lw in series:
            ax.plot(sub.year, sub[col], color=colr, ls=ls, lw=lw, label=lab, marker="o" if col == "Tanzania" else None,
                    ms=3.2)
            ends.append([sub[col].iloc[-1], lab.replace(" average", " avg"), colr])
        if labels:  # direct labels at the line ends, nudged apart
            ends.sort(key=lambda e: e[0])
            lo, hi = ax.get_ylim()
            gap = 0.045 * (hi - lo)                    # minimum label spacing, relative to the axis range
            for i in range(1, len(ends)):
                if ends[i][0] - ends[i - 1][0] < gap:
                    ends[i][0] = ends[i - 1][0] + gap
            for v, lab, colr in ends:
                ax.text(y1 + 0.2, v, lab, fontsize=7, va="center", color="#0b0b0b")
        ax.set_xticks(range(y0, y1 + 1, 2))
        style(ax, cfg)

    fig, ax = plt.subplots(figsize=(7.5, 4))
    trend(ax, "SUMMARY")
    ax.set_xlim(y0 - 0.3, y1 + 2.2)
    ax.set_ylabel("EFW summary rating", fontsize=8)
    ax.set_title(f"EFW summary rating, Tanzania and group averages, {y0}–{y1}", fontsize=9, loc="left")
    fig.text(0.01, -0.02, "Unweighted averages excluding Tanzania; composition varies with rated members "
             "(Somalia rated from 2019, South Sudan unrated). Source: EFW 2026 edition.", fontsize=6.5,
             color=fc["text_secondary"])
    ax.legend(fontsize=7, frameon=False, loc="lower left", ncol=2)
    save(fig, cfg, "F2.5_trends_summary")

    fig, axes = plt.subplots(2, 3, figsize=(11, 6.2), sharex=True)
    for ax, c in zip(axes.flat, CODES[1:]):
        trend(ax, c, labels=False)
        ax.set_title(LAB[c], fontsize=8.5, loc="left")
    axes.flat[-1].axis("off")
    h, l = axes.flat[0].get_legend_handles_labels()
    axes.flat[-1].legend(h, l, fontsize=8, frameon=False, loc="center")
    fig.suptitle(f"EFW area ratings, Tanzania and group averages, {y0}–{y1}", fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    save(fig, cfg, "F2.5_trends_areas")
    log.info("figures written")
    log.info("STEP 5 complete")


prev = {}

if __name__ == "__main__":
    main()
