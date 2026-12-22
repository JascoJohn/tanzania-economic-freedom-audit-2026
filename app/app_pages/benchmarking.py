import plotly.graph_objects as go
import streamlit as st

from lib import (AREA_NAMES, SHORT, C, card, card_header, chart, footer, fraser_note, load, load_text, showing, source, table,
                 tiles, wrap)

st.title("Benchmarking against SADC and EAC members")
st.markdown(
    "How Tanzania compares with the 21 members of the Southern African Development Community (SADC) and the East "
    "African Community (EAC). Other countries are shown at **summary and area level** only, as published in the "
    "report. Component ratings are shown for **Tanzania only**, apart from report Tables 2.7–2.15, which are "
    "reproduced as printed."
)

df = load("sadc_eac_ratings_2024.csv")
is_avg = df.country.str.contains("average", case=False)
countries = sorted(df[~is_avg].country.unique())
indicators = list(dict.fromkeys(df.indicator))
# Page-wide control: the indicator drives both the KPI tiles and the ranking chart.
ind = st.selectbox("Indicator (tiles and ranking)", indicators, format_func=lambda s: AREA_NAMES.get(s, s), key="bm_indicator")

c = C()
mem = df[(df.indicator == ind) & ~is_avg].sort_values("rating", ascending=False).reset_index(drop=True)
tz = mem[mem.country == "Tanzania"].iloc[0]
regional = int(mem.index[mem.country == "Tanzania"][0]) + 1
avg_row = df[(df.indicator == ind) & df.country.str.startswith("SADC ∪ EAC average")]
avg_v = float(avg_row.rating.iloc[0]) if len(avg_row) else None
leader = mem.iloc[0]
tiles([
    dict(label=f"Tanzania: {SHORT[ind]}, 2024", value=f"{tz.rating:.2f}",
         delta=f"{tz.rating - avg_v:+.2f}" if avg_v is not None else None, vs="vs SADC ∪ EAC average"),
    dict(label="Global rank", value=f"{int(tz.global_rank)} of 165", delta=None),
    dict(label="Rank in SADC–EAC", value=f"{regional} of {len(mem)}", delta=None),
    dict(label=f"Leader: {leader.country}", value=f"{leader.rating:.2f}", delta=f"{tz.rating - leader.rating:+.2f}",
         vs="Tanzania vs leader"),
])

with card("ranking"):
    keys = ["bm_rank_countries", "bm_rank_avg"]
    pop = card_header(f"{AREA_NAMES[ind]}, 2024", "bm_rank", keys)
    with pop:
        sel = st.multiselect("Countries", countries, default=countries, key="bm_rank_countries")
        show_avg = st.toggle("Show group averages", value=True, key="bm_rank_avg")
    showing([f"{len(sel)} of {len(countries)} countries" if len(sel) != len(countries) else "",
             "group averages hidden" if not show_avg else ""])
    d = df[(df.indicator == ind) & (df.country.isin(sel) | (is_avg & show_avg))].sort_values("rating")
    if d.empty:
        st.info("Select at least one country in this chart's Filters.")
    else:
        top3 = set(mem.country.head(3))
        colors = [c["tz"] if x == "Tanzania" else (c["avg"] if "average" in x.lower() else
                  (c["pos"] if x in top3 else c["other"])) for x in d.country]
        fig = go.Figure(go.Bar(x=d.rating, y=d.country, orientation="h", marker_color=colors,
                               customdata=d.global_rank.fillna(-1),
                               hovertemplate="%{y}: %{x:.2f}<br>Global rank: %{customdata}<extra></extra>"))
        if avg_v is not None:
            fig.add_vline(x=avg_v, line_dash="dash", line_color=c["avg"], annotation_text=f"SADC ∪ EAC average {avg_v:.2f}",
                          annotation_position="bottom right", annotation_font_color=c["text"])
        fig.update_layout(xaxis_title="Rating (0–10)", showlegend=False, yaxis=dict(automargin=True))
        chart(fig, "bm_rank_chart", f"Horizontal bar chart of {ind} ratings, Tanzania highlighted, with the SADC-EAC average line",
              height=max(380, 22 * len(d)))
        st.caption("Blue: Tanzania · green: the three highest-rated members · orange: group averages. "
                   "Hover for the global rank.")
        table(d.sort_values("rating", ascending=False)[["country", "rating", "global_rank"]], f"sadc_eac_{ind.replace(' ', '')}_2024",
              ["sadc_eac_ratings_2024.csv"], "Ratings and global ranks of the selected countries", ratings=True)

with card("gaps"):
    card_header("Tanzania against the average and the leader, by area (2024)")
    rows = []
    for a in ["Summary", "Area 1", "Area 2", "Area 3", "Area 4", "Area 5"]:
        m = df[(df.indicator == a) & ~is_avg]
        av = df[(df.indicator == a) & df.country.str.startswith("SADC ∪ EAC average")].rating
        top = m.sort_values("rating", ascending=False).iloc[0]
        rows.append(dict(indicator=wrap(AREA_NAMES[a].split(": ")[-1], 20), Tanzania=float(m[m.country == "Tanzania"].rating.iloc[0]),
                         average=float(av.iloc[0]) if len(av) else None, leader=top.country, leader_rating=float(top.rating)))
    fig = go.Figure()
    for r in rows:
        fig.add_scatter(x=[r["Tanzania"], r["leader_rating"]], y=[r["indicator"]] * 2, mode="lines",
                        line=dict(color=c["grid"], width=6), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=[r["average"] for r in rows], y=[r["indicator"] for r in rows], mode="markers", name="SADC ∪ EAC average",
                    marker=dict(color=c["avg"], size=12, symbol="diamond"), hovertemplate="Average: %{x:.2f}<extra></extra>")
    fig.add_scatter(x=[r["leader_rating"] for r in rows], y=[r["indicator"] for r in rows], mode="markers", name="Leader",
                    marker=dict(color=c["pos"], size=12), customdata=[r["leader"] for r in rows],
                    hovertemplate="Leader: %{customdata} %{x:.2f}<extra></extra>")
    fig.add_scatter(x=[r["Tanzania"] for r in rows], y=[r["indicator"] for r in rows], mode="markers", name="Tanzania",
                    marker=dict(color=c["tz"], size=14), hovertemplate="Tanzania: %{x:.2f}<extra></extra>")
    fig.update_layout(xaxis_title="Rating (0–10)", yaxis=dict(autorange="reversed", automargin=True))
    chart(fig, "bm_gaps", "Dot chart of Tanzania, the SADC-EAC average and the leading member for the summary and each area", height=420)
    st.caption("Leaders are the highest-rated SADC or EAC member at summary or area level (report Table 2.3).")

with card("components"):
    keys = ["bm_comp_area"]
    area_opts = ["Area 1", "Area 2", "Area 3", "Area 4", "Area 5"]
    area_now = st.session_state.get("bm_comp_area", "Area 1")
    pop = card_header(f"Tanzania's components: {AREA_NAMES[area_now]}", "bm_comp", keys)
    with pop:
        area = st.selectbox("Area", area_opts, format_func=lambda a: AREA_NAMES[a], key="bm_comp_area")
    showing([AREA_NAMES[area] if area != "Area 1" else ""])
    comp = load("tza_components.csv")
    cc = comp[(comp.area == area) & comp.year.isin([2014, 2024])].copy()
    cc["label"] = [wrap(f"{a} {b}", 26) for a, b in zip(cc.code, cc.component)]
    fig = go.Figure()
    for y, col in ((2014, c["other"]), (2024, c["tz"])):
        s = cc[cc.year == y]
        fig.add_bar(y=s.label, x=s.rating, orientation="h", name=str(y), marker_color=col,
                    hovertemplate=f"%{{y}}, {y}: %{{x:.2f}}<extra></extra>")
    fig.update_layout(barmode="group", xaxis=dict(title="Rating (0–10)", range=[0, 10]),
                      yaxis=dict(autorange="reversed", automargin=True))
    chart(fig, "bm_comp_chart", f"Grouped bar chart of Tanzania's {area} component ratings in 2014 and 2024",
          height=max(340, 75 * cc.code.nunique()))
    wide = cc.pivot_table(index=["code", "component"], columns="year", values="rating").reset_index()
    wide.columns = [str(x) for x in wide.columns]
    table(wide, f"tanzania_components_{area.replace(' ', '')}", ["tza_components.csv"],
          f"Tanzania's {area} component ratings, 2014 and 2024", ratings=True)

with card("printed"):
    rt = load("report_tables_2_7_to_2_15.csv")
    opts = sorted(rt.table.unique(), key=lambda t: float(t.split()[-1].split(".")[1]))
    keys = ["bm_print_table"]
    pop = card_header(f"Report {st.session_state.get('bm_print_table', opts[0])} (as printed)", "bm_print", keys)
    with pop:
        tb = st.selectbox("Report table", opts, key="bm_print_table")
    showing([tb if tb != opts[0] else ""])
    piv = rt[rt.table == tb].pivot(index="country", columns="column", values="value").reset_index()
    table(piv, f"report_{tb.replace(' ', '_').replace('.', '_')}", ["report_tables_2_7_to_2_15.csv"], f"{tb} as printed in the report",
          ratings=True)

with card("a8"):
    card_header("Appendix 8: Comparative competitiveness dashboard")
    table(load_text("report_extracts/appendix8_competitiveness_dashboard.csv"), "appendix8_competitiveness_dashboard",
          ["report_extracts/appendix8_competitiveness_dashboard.csv"], "Appendix 8 comparative competitiveness dashboard", ratings=True)
    st.caption("Component rows show Tanzania and group averages only; other countries appear at summary and area level.")
source("sadc_eac_ratings_2024.csv", "tza_components.csv", "report_tables_2_7_to_2_15.csv",
       "report_extracts/appendix8_competitiveness_dashboard.csv")
fraser_note()
footer()
