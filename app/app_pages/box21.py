import plotly.graph_objects as go
import streamlit as st

from lib import C, card, card_header, chart, footer, fraser_note, load, load_text, showing, source, table, tiles

st.title("Box 2.1: the government-investment data issue")
st.markdown(
    "The size-of-government area includes component **1C, government investment**: the government's share of total "
    "fixed investment. The higher the share, the lower the rating. The EFW source puts Tanzania's share far above what "
    "Tanzania's national accounts and IMF data show, and this one component accounts for most of the fall in Tanzania's "
    "rating."
)

sh = load("box21_public_investment_share.csv").set_index("year")
sens = load("box21_sensitivity.csv")
labels = {"efw_1C_raw_share_pct": "EFW source (World Bank WDI)", "nbs2017_23_c_all_public_pct": "NBS 2017–23 edition",
          "nbs2019_25_rebased_c_all_public_pct": "NBS 2019–25 rebased edition", "wdi_implied_public_share_pct": "WDI implied",
          "imf_icsd_gg_share_pct": "IMF ICSD general government"}
sens_series = list(dict.fromkeys(sens.series))

# KPI tiles use the default sensitivity series, so the sensitivity chart's filter changes only that chart.
s24 = sens[(sens.series == sens_series[0]) & (sens.year == sens[sens.series == sens_series[0]].year.max())].iloc[0]
tiles([
    dict(label="EFW government share, 2024", value=f"{sh.loc[2024, 'efw_1C_raw_share_pct']:.1f}%",
         delta=f"{sh.loc[2024, 'efw_1C_raw_share_pct'] - sh.loc[2024, 'nbs2019_25_rebased_c_all_public_pct']:+.1f} pp",
         delta_color="inverse", vs="vs NBS rebased (30.0%)"),
    dict(label="1C rating, 2024", value=f"{sh.loc[2024, 'efw_1C_rating']:.2f}",
         delta=f"{sh.loc[2024, 'efw_1C_rating'] - sh.loc[2014, 'efw_1C_rating']:+.2f}", vs="vs 2014"),
    dict(label=f"Summary with official share, {int(s24.year)}", value=f"{s24.SUMMARY_sensitivity:.2f}",
         delta=f"{s24.SUMMARY_change_vs_published:+.2f}", vs="vs published (illustrative)"),
])

with card("text"):
    for p in load_text("report_extracts/box_2_1_text.csv").paragraph:
        st.markdown(p)
    source("report_extracts/box_2_1_text.csv")

c = C()
with card("shares"):
    keys = ["b21_shares_series"]
    pop = card_header("Government share of fixed investment, by source (%)", "b21_shares", keys)
    with pop:
        pick = st.multiselect("Series", list(labels), default=list(labels), format_func=labels.get, key="b21_shares_series")
    showing([f"{len(pick)} of {len(labels)} series" if len(pick) != len(labels) else ""])
    if not pick:
        st.info("Select at least one series in this chart's Filters.")
    else:
        fig = go.Figure()
        for k in pick:
            s = sh[k].dropna()
            fig.add_scatter(x=s.index, y=s.values, mode="lines+markers", name=labels[k],
                            line=dict(width=3, color=c["neg"]) if k == "efw_1C_raw_share_pct" else None,
                            hovertemplate=f"{labels[k]}<br>%{{x}}: %{{y:.1f}}%<extra></extra>")
        fig.update_layout(yaxis_title="Share of gross fixed capital formation (%)", xaxis=dict(dtick=1), hovermode="x unified",
                          margin=dict(t=80))
        chart(fig, "b21_shares_chart", "Line chart of the government share of fixed investment by data source", height=420)
        table(sh[pick].rename(columns=labels).reset_index(), "box21_public_investment_share",
              ["box21_public_investment_share.csv"], "Government share of fixed investment by source", ratings=True)

with card("sensitivity"):
    keys = ["b21_sens_series"]
    pop = card_header("Sensitivity: what if 1C used the official share?", "b21_sens", keys)
    with pop:
        ser = st.selectbox("Sensitivity series", sens_series, key="b21_sens_series")
    showing([ser if ser != sens_series[0] else ""])
    st.markdown("Illustrative only, not a re-rating. The other components and areas are held at published values, and "
                "ranks are not recomputed.")
    d = sens[sens.series == ser]
    fig = go.Figure()
    fig.add_scatter(x=d.year, y=d.SUMMARY_published, mode="lines+markers", name="Published summary", line=dict(color=c["tz"]))
    fig.add_scatter(x=d.year, y=d.SUMMARY_sensitivity, mode="lines+markers", name="With official 1C share",
                    line=dict(color=c["avg"], dash="dash"))
    fig.update_layout(yaxis_title="Summary rating", xaxis=dict(dtick=1), hovermode="x unified")
    chart(fig, "b21_sens_chart", "Line chart of the published summary rating against the 1C sensitivity")
    table(d[["year", "share_used_pct", "share_source", "1C_published", "1C_sensitivity", "SUMMARY_published",
             "SUMMARY_sensitivity", "SUMMARY_change_vs_published"]], "box21_sensitivity", ["box21_sensitivity.csv"],
          "1C sensitivity results by year", ratings=True)
source("box21_public_investment_share.csv", "box21_sensitivity.csv")
fraser_note()
footer()
