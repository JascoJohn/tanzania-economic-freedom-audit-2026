import plotly.graph_objects as go
import streamlit as st

from lib import AREA_NAMES, SHORT, C, card, chart, footer, fraser_note, load, source, table, tiles, wrap

st.title("Tanzania Economic Freedom Audit 2026")
st.markdown(
    "The audit measures Tanzania's economic freedom with the Fraser Institute's *Economic Freedom of the World* (EFW) "
    "index. The index rates 165 jurisdictions from 0 to 10 in five areas: size of government, legal system and "
    "property rights, sound money, freedom to trade, and regulation. The latest edition (2026) has data to 2024."
)

r = load("tza_ratings_2014_2024.csv")
latest, first = r[r.year == 2024].set_index("indicator"), r[r.year == 2014].set_index("indicator")
reg = load("sadc_eac_ratings_2024.csv")
members = reg[~reg.country.str.contains("average", case=False)]
summ = members[members.indicator == "Summary"].sort_values("rating", ascending=False).reset_index(drop=True)
reg_rank = int(summ.index[summ.country == "Tanzania"][0]) + 1
tr = load("trends_2014_2024.csv")
avg = tr[(tr.indicator == "Summary") & (tr.series == "SADC ∪ EAC avg")].set_index("year").rating
chg = latest.loc["Summary", "rating"] - first.loc["Summary", "rating"]
avg_chg = avg.loc[2024] - avg.loc[2014]

tiles([
    dict(label="Summary rating, 2024", value=f"{latest.loc['Summary', 'rating']:.2f}", delta=f"{chg:+.2f}", vs="vs 2014"),
    dict(label="Global rank, 2024", value=f"{int(latest.loc['Summary', 'rank'])} of 165",
         delta=f"{int(first.loc['Summary', 'rank']) - int(latest.loc['Summary', 'rank']):+d} places", vs="vs 2014"),
    dict(label="Rank in SADC–EAC, 2024", value=f"{reg_rank} of {len(summ)}",
         delta=f"{latest.loc['Summary', 'rating'] - avg.loc[2024]:+.2f}", vs="rating vs SADC ∪ EAC average"),
    dict(label="Change since 2014", value=f"{chg:+.2f}", delta=f"{chg - avg_chg:+.2f}",
         vs="vs SADC ∪ EAC average change"),
])
st.caption("Global rank change: positive = places gained. Regional rank is the order of the 21 SADC and EAC members by "
           "2024 summary rating (report Table 2.3).")

with card("plain"):
    st.markdown(
        "**In plain terms.** Tanzania's rating fell slightly over the decade, from 6.49 in 2014 to 6.26 in 2024. The "
        "fall is concentrated in one area, size of government, and mostly in one component, government investment. "
        "The data behind that component are disputed (see *Box 2.1*). Sound money improved; the legal system and "
        "trade remain the weakest areas against regional peers."
    )

c = C()
left, right = st.columns(2)
with left, card("trend"):
    st.subheader("Summary rating, 2014–2024")
    fig = go.Figure()
    for s, col, dash in (("Tanzania", c["tz"], "solid"), ("SADC ∪ EAC avg", c["avg"], "dash"), ("SSA avg", c["other"], "dot")):
        d = tr[(tr.indicator == "Summary") & (tr.series == s)]
        fig.add_scatter(x=d.year, y=d.rating, mode="lines+markers", name=s, line=dict(color=col, dash=dash),
                        hovertemplate=f"{s}<br>%{{x}}: %{{y:.2f}}<extra></extra>")
    fig.update_layout(yaxis_title="Rating (0–10)", xaxis=dict(dtick=1))
    chart(fig, "ov_trend", "Line chart of Tanzania's summary rating against the SADC-EAC and Sub-Saharan Africa averages")
with right, card("areas"):
    st.subheader("Area ratings, 2014 and 2024")
    areas = ["Area 1", "Area 2", "Area 3", "Area 4", "Area 5"]
    full = {"Area 1": "Size of Government", "Area 2": "Legal System and Property Rights", "Area 3": "Sound Money",
            "Area 4": "Freedom to Trade Internationally", "Area 5": "Regulation"}
    labels = [wrap(full[a], 18) for a in areas]
    v14 = [first.loc[a, "rating"] for a in areas]
    v24 = [latest.loc[a, "rating"] for a in areas]
    deltas = [b - a for a, b in zip(v14, v24)]
    fig = go.Figure()
    fig.add_bar(y=labels, x=v14, orientation="h", name="2014", marker_color=c["other"],
                hovertemplate="%{y}, 2014: %{x:.2f}<extra></extra>")
    fig.add_bar(y=labels, x=v24, orientation="h", name="2024", marker_color=c["tz"],
                text=[f"{v:.2f} ({d:+.2f})".replace("-", "−") for v, d in zip(v24, deltas)], textposition="outside",
                textfont=dict(color=[c["pos"] if d > 0 else c["neg"] if d < 0 else c["muted"] for d in deltas], size=12),
                cliponaxis=False, hovertemplate="%{y}, 2024: %{x:.2f}<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.25, xaxis=dict(title="Rating (0–10)", range=[0, 10], dtick=2),
                      yaxis=dict(autorange="reversed", automargin=True), margin=dict(r=90))
    chart(fig, "ov_areas", "Horizontal grouped bar chart of Tanzania's five area ratings in 2014 and 2024, "
          "with the 2024 value and change from 2014", height=440)
    st.caption("Label: 2024 rating (change from 2014). Green = gain, red = decline.")

with card("groups"):
    st.subheader("Tanzania compared with group averages, 2024")
    table(load("tza_vs_groups_2024.csv"), "tanzania_vs_group_averages_2024", ["tza_vs_groups_2024.csv"],
          "Table 2.4: Tanzania's ratings against group averages", ratings=True)
source("tza_ratings_2014_2024.csv", "sadc_eac_ratings_2024.csv", "trends_2014_2024.csv", "tza_vs_groups_2024.csv")
fraser_note()
footer()
