import plotly.graph_objects as go
import streamlit as st

from lib import AREA_NAMES, SHORT, C, card, card_header, chart, footer, fraser_note, load, showing, source, table, tiles, wrap

st.title("Trends 2014–2024 and what drove the change")
st.markdown(
    "Tanzania's ratings against unweighted group averages (which exclude Tanzania), and a decomposition of the change. "
    "The summary rating is the average of the five areas, so each area contributes one fifth of its own change."
)

tr = load("trends_2014_2024.csv")
da = load("decomposition_areas.csv")
dc = load("decomposition_components.csv")
periods = list(dict.fromkeys(da.period))
AREA_OF = {"AREA1": "Area 1", "AREA2": "Area 2", "AREA3": "Area 3", "AREA4": "Area 4", "AREA5": "Area 5"}
# Page-wide controls: the indicator drives the tiles and the trend chart; the period drives a tile, the waterfall
# and the component chart.
with st.container(horizontal=True, vertical_alignment="bottom"):
    ind = st.selectbox("Indicator (tiles and trend chart)", list(dict.fromkeys(tr.indicator)),
                       format_func=lambda s: AREA_NAMES.get(s, s), key="tr_indicator")
    period = st.selectbox("Period (tiles, waterfall and components)", periods, key="tr_period")

c = C()
t = tr[tr.indicator == ind].pivot(index="year", columns="series", values="rating")
tz_chg = t.loc[2024, "Tanzania"] - t.loc[2014, "Tanzania"]
avg_chg = t.loc[2024, "SADC ∪ EAC avg"] - t.loc[2014, "SADC ∪ EAC avg"]
a = da[(da.period == period) & da.area.isin(list(AREA_OF))].copy()
drag = a.sort_values("contribution_to_summary").iloc[0]
peak_year = int(t["Tanzania"].idxmax())
tiles([
    dict(label=f"Tanzania: {SHORT[ind]}, 2024", value=f"{t.loc[2024, 'Tanzania']:.2f}", delta=f"{tz_chg:+.2f}", vs="vs 2014"),
    dict(label="SADC ∪ EAC average change", value=f"{avg_chg:+.2f}", delta=f"{tz_chg - avg_chg:+.2f}", vs="Tanzania vs average"),
    dict(label=f"Largest drag, {period}", value=SHORT[AREA_OF[drag.area]], delta=f"{drag.contribution_to_summary:+.2f}",
         vs="contribution to summary"),
    dict(label="Peak year (Tanzania)", value=str(peak_year), delta=f"{t.loc[2024, 'Tanzania'] - t['Tanzania'].max():+.2f}",
         vs="2024 vs peak"),
])

DEFAULT_SERIES = ["Tanzania", "SADC ∪ EAC avg", "SSA avg"]
with card("lines"):
    keys = ["tr_lines_series"]
    pop = card_header(f"{AREA_NAMES[ind]}, 2014–2024", "tr_lines", keys)
    with pop:
        series = st.multiselect("Series", list(dict.fromkeys(tr.series)), default=DEFAULT_SERIES, key="tr_lines_series")
    showing(["series: " + ", ".join(series) if sorted(series) != sorted(DEFAULT_SERIES) else ""])
    d = tr[(tr.indicator == ind) & tr.series.isin(series)]
    if d.empty:
        st.info("Select at least one series in this chart's Filters.")
    else:
        fig = go.Figure()
        for s in series:
            x = d[d.series == s]
            fig.add_scatter(x=x.year, y=x.rating, mode="lines+markers", name=s,
                            line=dict(width=3 if s == "Tanzania" else 2, color=c["tz"] if s == "Tanzania" else None),
                            hovertemplate=f"{s}<br>%{{x}}: %{{y:.2f}}<extra></extra>")
        fig.update_layout(yaxis_title="Rating (0–10)", xaxis=dict(dtick=1), hovermode="x unified")
        chart(fig, "tr_lines_chart", f"Line chart of {ind} for Tanzania and the selected group averages, 2014 to 2024")
        table(d.pivot(index="year", columns="series", values="rating").round(2).reset_index(), f"trend_{ind.replace(' ', '')}",
              ["trends_2014_2024.csv"], f"{ind} by year for the selected series", ratings=True)

with card("waterfall"):
    card_header(f"Waterfall: change in the summary rating, {period}")
    start = float(a.start.mean())                                  # summary = mean of the five areas
    end = float(a.end.mean())
    labels = ["Start"] + [wrap(AREA_NAMES[x].split(": ")[1], 16) for x in a.area] + ["End"]
    fig = go.Figure(go.Waterfall(
        x=labels, measure=["absolute"] + ["relative"] * len(a) + ["total"],
        y=[start] + list(a.contribution_to_summary) + [end], base=0,
        text=[f"{start:.2f}"] + [f"{v:+.3f}" for v in a.contribution_to_summary] + [f"{end:.2f}"], textposition="outside",
        increasing=dict(marker_color=c["pos"]), decreasing=dict(marker_color=c["neg"]), totals=dict(marker_color=c["tz"]),
        connector=dict(line=dict(color=c["grid"])), hovertemplate="%{x}: %{text}<extra></extra>", cliponaxis=False))
    lo, hi = min(start, end) - 0.45, max(start, end) + 0.25
    fig.update_layout(yaxis=dict(title="Summary rating", range=[lo, hi]), xaxis=dict(tickangle=0, automargin=True),
                      showlegend=False, margin=dict(t=60))
    chart(fig, "tr_waterfall", f"Waterfall chart of area contributions to the change in Tanzania's summary rating, {period}",
          height=420)
    st.caption("Each area contributes one fifth of its own change. Start and end are the unrounded means of the five area "
               "ratings, so they can differ from the published summary by rounding.")
    table(a[["area", "start", "end", "change", "contribution_to_summary"]].round(4), f"decomposition_areas_{period}",
          ["decomposition_areas.csv"], f"Area contributions, {period}", ratings=True)

with card("components"):
    keys = ["tr_comp_area"]
    area_now = st.session_state.get("tr_comp_area", "AREA1")
    pop = card_header(f"Components of {AREA_NAMES[area_now]}, {period} (Tanzania)", "tr_comp", keys)
    with pop:
        area = st.selectbox("Area", list(AREA_OF), format_func=lambda s: AREA_NAMES[s], key="tr_comp_area")
    showing([AREA_NAMES[area] if area != "AREA1" else ""])
    comp = dc[(dc.period == period) & (dc.area == area)].sort_values("contribution_to_area")
    fig = go.Figure(go.Bar(x=comp.contribution_to_area, y=comp["item"], orientation="h",
                           marker_color=[c["neg"] if v < 0 else c["pos"] for v in comp.contribution_to_area],
                           hovertemplate="%{y}: %{x:+.3f} to the area<extra></extra>"))
    fig.update_layout(xaxis_title="Contribution to the change in the area rating", showlegend=False)
    chart(fig, "tr_comp_chart", f"Bar chart of component contributions within {area}, {period}", height=300)
    table(comp[["item", "start", "end", "change", "contribution_to_area", "contribution_to_summary"]].round(4),
          f"decomposition_components_{area}_{period}", ["decomposition_components.csv"],
          "Component contributions within the selected area (Tanzania)", ratings=True)
source("trends_2014_2024.csv", "decomposition_areas.csv", "decomposition_components.csv")
fraser_note()
footer()
