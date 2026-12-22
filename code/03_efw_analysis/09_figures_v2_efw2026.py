"""
Figures v2. Redraws figures from the existing output tables; no
analysis step is re-run. v1 files are kept; v2 files carry the suffix _efw2026_v2.

  F2.2 (2014-2024, 2023-2024): full titles (wrapped, not truncated); value labels kept clear of the
       area names; |contribution| < 0.005 labelled "<0.01"; palette of F2.3/F2.5 (slot 1 blue =
       positive, slot 2 orange = negative).
  F2.3 ranked bars (summary + five areas): members whose rating rests on incomplete components
       (any component of that area - or, for the summary, of any area - unrated in the year) carry
       an asterisk, with a note listing the unrated components.
  F2.5 summary trends: end labels spaced so that no two collide, with thin leader lines.

Inputs (read only): tables/report_tables_efw2026.xlsx (D2.2_areas, C5_averages_trend);
                    EFW 2026 edition ratings (component coverage and 2024 ratings for F2.3).
Log: logs/09_figures_v2_efw2026.log
"""
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import ch2_build_efw2026 as B
import efw_common_efw2026 as C

CODES = ["SUMMARY"] + [f"AREA{k}" for k in range(1, 6)]
LAB = {"SUMMARY": "Summary rating", **B.AREA_SHORT}


def style(ax, cfg, grid_axis="y"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#b5b4ae")
    ax.tick_params(colors=cfg["figures"]["text_secondary"], labelsize=8)
    ax.grid(axis=grid_axis, color="#ecebe6", lw=0.6)
    ax.set_axisbelow(True)


def save(fig, cfg, stem, log):
    for ext in ("png", "svg"):
        path = C.out_path(cfg, "figures", f"{stem}_efw2026_v2.{ext}")
        fig.savefig(path, dpi=cfg["figures"]["dpi"], bbox_inches="tight")
    log.info("wrote %s_efw2026_v2.png/.svg", stem)
    plt.close(fig)


def fig22(cfg, log):
    fc = cfg["figures"]
    sc = fc["series_colors"]
    pos_c, neg_c = sc["TZA"], sc["SADC"]           # palette slots 1 (blue) and 2 (orange), as F2.3/F2.5
    d = pd.read_excel(C.out_path(cfg, cfg["tables_xlsx"]), "D2.2_areas", header=1)
    for period, g in d.groupby("period", sort=False):
        a = g[g.area.str.startswith("AREA")]
        tot = g[~g.area.str.startswith("AREA")].iloc[0]
        vals = a.contribution_to_summary.values[::-1]
        labels = [B.AREA_SHORT[x] for x in a.area][::-1]
        span = max(abs(vals).max(), 0.02)
        fig, ax = plt.subplots(figsize=(7.2, 3.8))
        ax.barh(labels, vals, color=[neg_c if v < 0 else pos_c for v in vals], height=0.62)
        ax.axvline(0, color="#6f6e69", lw=0.8)
        pad = 0.04 * span
        for i, v in enumerate(vals):
            txt = "<0.01" if abs(v) < 0.005 else f"{v:+.2f}".replace("-", "−")
            ax.text(v + (pad if v >= 0 else -pad), i, txt, va="center", ha="left" if v >= 0 else "right",
                    fontsize=8, color="#0b0b0b")
        # room for labels on both sides so negative labels never reach the area names
        ax.set_xlim(min(vals.min(), 0) - 0.30 * span, max(vals.max(), 0) + 0.30 * span)
        y0, y1 = period.split("–")
        title = (f"Contribution of each area to the change in Tanzania's summary rating, {period} "
                 f"(summary change {tot.change:+.2f})").replace("-", "−").replace("−", "-", 0)
        ax.set_title("\n".join(textwrap.wrap(title, 70)), fontsize=9, loc="left")
        ax.set_xlabel("Points of the summary rating (one-fifth of each area's change)", fontsize=8)
        style(ax, cfg, "x")
        ax.grid(axis="y", visible=False)
        fig.text(0.01, -0.03, "Labels below 0.005 in absolute value shown as <0.01. Source: EFW 2026 edition; "
                 "D2.2_areas.", fontsize=6.5, color=fc["text_secondary"])
        fig.tight_layout()
        save(fig, cfg, f"F2.2_contributions_{y0}_{y1}", log)


def fig23(cfg, log):
    fc = cfg["figures"]
    df = C.load_edition(cfg, "2026")
    y1 = cfg["window"]["2026"]["end"]
    focus = cfg["comparators"]["focus"]
    sets = C.comparator_sets(cfg)
    a = cfg["aggregation"]
    cur = df[(df.year == y1) & df.iso3.isin(sets["SADC_EAC"]) & df.SUMMARY.notna()].set_index("iso3")
    area_comps = {f"AREA{k}": a["areas"]["AREA2_UNADJ" if k == 2 else f"AREA{k}"] for k in range(1, 6)}
    area_comps["SUMMARY"] = sum(area_comps.values(), [])
    excl = [focus] if cfg["comparator_averages"]["exclude_focus"] else None
    d = B.Data(cfg, df)
    for c in CODES:
        s = cur[c].dropna().sort_values()
        missing = {i: [x for x in area_comps[c] if pd.isna(cur.at[i, x])] for i in s.index}
        missing = {i: m for i, m in missing.items() if m}
        for i, m in missing.items():
            log.info("%s: %s rating rests on incomplete components (unrated: %s)", c, cur.at[i, "country"], ", ".join(m))
        names = [cur.at[i, "country"] + ("*" if i in missing else "") for i in s.index]
        fig, ax = plt.subplots(figsize=(6.6, 0.28 * len(s) + 1.5))
        ax.barh(names, s.values, color=[fc["focus_color"] if i == focus else fc["other_color"] for i in s.index],
                height=0.7)
        for k_, (iso, v) in enumerate(s.items()):
            ax.text(v + 0.05, k_, f"{v:.2f}", va="center", fontsize=7,
                    color="#0b0b0b" if iso == focus else fc["text_secondary"],
                    fontweight="bold" if iso == focus else "normal")
        sv = d.avg(sets["SADC_EAC"], y1, c, exclude=excl)
        ax.axvline(sv, color=fc["text_secondary"], lw=0.8, ls="--")
        ax.text(sv, len(s) - 0.4, f" SADC ∪ EAC avg {sv:.2f}", fontsize=7, color=fc["text_secondary"])
        ax.set_xlim(0, 10)
        ax.set_xlabel("EFW rating (0–10)", fontsize=8)
        ax.set_title(f"{LAB[c]}, SADC ∪ EAC members, {y1} (Tanzania highlighted)", fontsize=9, loc="left")
        style(ax, cfg, "x")
        ax.grid(axis="y", visible=False)
        if missing:
            det = "; ".join(f"{cur.at[i, 'country']}: {', '.join(m)}" for i, m in missing.items())
            note = f"* rating based on incomplete components ({det} unrated in {y1})"
        else:
            note = "No member's rating rests on incomplete components."
        note += ". Average excludes Tanzania. Source: EFW 2026 edition."
        fig.text(0.01, -0.01, "\n".join(textwrap.wrap(note, 115)), fontsize=6.5, color=fc["text_secondary"], va="top")
        save(fig, cfg, f"F2.3_ranked_bar_{c.lower()}_{y1}", log)


def fig25(cfg, log):
    fc = cfg["figures"]
    tr = pd.read_excel(C.out_path(cfg, cfg["tables_xlsx"]), "C5_averages_trend", header=1)
    sub = tr[tr.indicator == "Summary rating"].sort_values("year")
    y0, y1 = int(sub.year.min()), int(sub.year.max())
    series = [("Tanzania", "Tanzania", fc["series_colors"]["TZA"], "-", 2.2),
              ("SADC avg", "SADC average", fc["series_colors"]["SADC"], "-", 1.6),
              ("EAC avg", "EAC average", fc["series_colors"]["EAC"], "-", 1.6),
              ("SSA avg", "Sub-Saharan Africa average", fc["series_colors"]["SSA"], "--", 1.4)]
    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    ends = []
    for col, lab, colr, ls, lw in series:
        ax.plot(sub.year, sub[col], color=colr, ls=ls, lw=lw, label=lab, marker="o" if col == "Tanzania" else None,
                ms=3.2)
        ends.append([sub[col].iloc[-1], sub[col].iloc[-1], lab.replace(" average", " avg"), colr])
    lo, hi = ax.get_ylim()
    gap = 0.07 * (hi - lo)                          # wider minimum spacing than v1 (0.045)
    ends.sort(key=lambda e: e[0])
    for i in range(1, len(ends)):
        if ends[i][1] - ends[i - 1][1] < gap:
            ends[i][1] = ends[i - 1][1] + gap
    for i in range(len(ends) - 2, -1, -1):          # keep the stack inside the axis, pushing down if needed
        if ends[-1][1] > hi:
            shift = ends[-1][1] - hi
            for e in ends:
                e[1] -= shift
    for yv, ylab, lab, colr in ends:
        ax.annotate(lab, xy=(y1, yv), xytext=(y1 + 0.45, ylab), fontsize=7, va="center", color="#0b0b0b",
                    arrowprops=dict(arrowstyle="-", color=colr, lw=0.7, shrinkA=0, shrinkB=2))
    ax.set_xlim(y0 - 0.3, y1 + 2.6)
    ax.set_xticks(range(y0, y1 + 1, 2))
    ax.set_ylabel("EFW summary rating", fontsize=8)
    ax.set_title(f"EFW summary rating, Tanzania and group averages, {y0}–{y1}", fontsize=9, loc="left")
    ax.legend(fontsize=7, frameon=False, loc="lower left", ncol=2)
    style(ax, cfg)
    fig.text(0.01, -0.02, "Unweighted averages excluding Tanzania; composition varies with rated members "
             "(Somalia rated from 2019, South Sudan unrated). Source: EFW 2026 edition.", fontsize=6.5,
             color=fc["text_secondary"])
    save(fig, cfg, "F2.5_trends_summary", log)


def main():
    cfg = C.load_config()
    log = C.get_logger("09_figures_v2_efw2026")
    fig22(cfg, log)
    fig23(cfg, log)
    fig25(cfg, log)
    log.info("FIGURES v2 complete (v1 files untouched)")


if __name__ == "__main__":
    main()
