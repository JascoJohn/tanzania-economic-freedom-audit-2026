import plotly.graph_objects as go
import streamlit as st

from lib import C, card, chart, footer, fraser_note, load, num, source, table, tiles, wrap

st.title("Economic impact of the reforms")
st.markdown(
    "Each Reform Matrix action is mapped to the EFW components it affects. Each scenario closes part of Tanzania's gap "
    "to a benchmark: **Low** (reforms already under way close half the gap), **Moderate** (every mapped reform closes "
    "half), **High** (the full gap). The rating changes are then translated into growth, investment and other outcomes "
    "with a panel model of Sub-Saharan African countries. The estimates are associations, not forecasts."
)

sc = load("impact_scenarios.csv")
ef = load("impact_effects.csv")
cu = load("impact_cumulative_2030.csv")
rc = load("impact_reform_contributions.csv")
co = load("impact_coefficients.csv")
# Page-wide controls: benchmark and scenario drive every tile, chart and table on this page.
with st.container(horizontal=True, vertical_alignment="bottom"):
    bench = st.selectbox("Benchmark (whole page)", list(dict.fromkeys(sc.benchmark)), key="im_bench")
    scen = st.segmented_control("Scenario (whole page)", ["Low", "Moderate", "High"], default="High", key="im_scenario") or "High"

c = C()
s = sc[sc.benchmark == bench].set_index("Scenario")
base = s.loc["Baseline (2024)"]
e = ef[ef.benchmark == bench].set_index("Outcome")
cum = cu[cu.benchmark == bench].set_index("Indicator")
growth = num(e.loc["GDP per capita growth", f"Core: {scen}"])
inv = num(e.loc["Investment", f"Core: {scen}"])
tiles([
    dict(label=f"Summary rating, {scen}", value=f"{s.loc[scen, 'Summary rating']:.2f}",
         delta=f"{s.loc[scen, 'Summary rating'] - base['Summary rating']:+.2f}", vs="gain vs 2024 baseline"),
    dict(label="GDP per capita growth (core)", value=f"{growth:+.2f} pp" if growth is not None else "n/a",
         delta=None, help="Steady-state annual effect, Table 3.2"),
    dict(label="Investment (core)", value=f"{inv:+.2f} pp of GDP" if inv is not None else "n/a", delta=None,
         help="Steady-state annual effect, Table 3.2"),
    dict(label="GDP level by 2030", value=str(cum.iloc[0][scen]), delta=None, help=cum.index[0]),
])
st.caption("Effects without a delta are already changes against the baseline.")

with card("scenarios"):
    st.subheader("Scenario comparison: ratings after reform (Table 3.1)")
    cols = ["Area 1", "Area 2", "Area 3", "Area 4", "Area 5", "Summary rating"]
    fig = go.Figure()
    for name, col in (("Baseline (2024)", c["other"]), ("Low", c["seq"][4]), ("Moderate", c["avg"]), ("High", c["tz"])):
        fig.add_bar(x=cols, y=[s.loc[name, k] for k in cols], name=name, marker_color=col,
                    marker_line=dict(width=2 if name == scen else 0, color=c["text"]),
                    hovertemplate=f"{name}<br>%{{x}}: %{{y:.2f}}<extra></extra>")
    fig.update_layout(barmode="group", yaxis=dict(title="Rating (0–10)", range=[0, 10]))
    chart(fig, "im_scen", "Grouped bar chart of area and summary ratings under the baseline and the three scenarios")
    table(s.reset_index().drop(columns=["benchmark"]), f"scenarios_{bench[:12].replace(' ', '_')}", ["impact_scenarios.csv"],
          "Table 3.1 scenario ratings", ratings=True)

with card("effects"):
    st.subheader("Steady-state annual effects by scenario (core estimates, Table 3.2)")
    rows = e.reset_index()
    fig = go.Figure()
    for name, col in (("Low", c["seq"][4]), ("Moderate", c["avg"]), ("High", c["tz"])):
        vals = [num(v) for v in rows[f"Core: {name}"]]
        fig.add_bar(y=[wrap(o, 24) for o in rows.Outcome], x=vals, orientation="h", name=name, marker_color=col,
                    customdata=rows.Unit, hovertemplate=f"{name}<br>%{{y}}: %{{x:.2f}} %{{customdata}}<extra></extra>")
    fig.update_layout(barmode="group", xaxis_title="Effect (unit varies by outcome)", yaxis=dict(autorange="reversed", automargin=True))
    chart(fig, "im_effects", "Grouped bar chart of core annual effects by outcome under the three scenarios", height=460)
    st.caption("Outcomes marked “No reliable effect” in the report have no bar.")
    table(rows[["Outcome", f"Core: {scen}", "Full model: High [95% CI]", "Five-year: High [95% CI]", "Unit"]],
          f"effects_{scen}", ["impact_effects.csv"], "Estimated annual effects by outcome for the selected scenario", ratings=True)

with card("coefficients"):
    st.subheader("Estimated coefficients (main specification, brief Table 3.1)")
    order = list(dict.fromkeys(co.Outcome))
    wide = (co.assign(cell=co.Coefficient + " " + co.SE)
              .pivot(index="Area", columns="Outcome", values="cell")[order].reset_index())
    table(wide, "coefficients", ["impact_coefficients.csv"],
          "Effect of a one-point increase in each EFW area rating on each outcome, with standard errors", ratings=True)
    st.caption("Effect of a one-point increase in each EFW area rating (lagged one year), specification A: panel of "
               "Sub-Saharan African countries, 2001–2021, country and year fixed effects, standard errors clustered by "
               "country in parentheses. *** p<0.01, ** p<0.05, * p<0.10. These are **steady-state** estimates: the "
               "change in the outcome per year once a rating has moved, not a forecast. Only areas significant at 10% "
               "enter the core effects above.")

with card("cumulative"):
    st.subheader("Cumulative effects by 2030 (Table 3.3)")
    table(cum.reset_index()[["Indicator", "Low", "Moderate", "High"]], "cumulative_2030", ["impact_cumulative_2030.csv"],
          "Cumulative effects by 2030", ratings=True)

with card("reforms"):
    st.subheader("Contribution of each reform (Table 3.4, full gap closure)")
    r = rc[rc.benchmark == bench].rename(columns={"Reform (Reform Matrix reference)": "reform"}).copy()
    r["change"] = [num(v) for v in r["Change in summary rating"]]
    rr = r.dropna(subset=["change"]).sort_values("change")
    fig = go.Figure(go.Bar(x=rr.change, y=rr.reform, orientation="h", marker_color=c["tz"],
                           customdata=rr["Growth effect, core (pp)"],
                           hovertemplate="%{y}: %{x:+.2f} to the summary rating<br>Growth effect (core): %{customdata}<extra></extra>"))
    fig.update_layout(xaxis_title="Change in summary rating", showlegend=False)
    chart(fig, "im_reforms", "Ranked bar chart of each reform's contribution to the summary rating", height=max(380, 28 * len(rr)))
    table(r.drop(columns=["benchmark", "change"]), "reform_contributions", ["impact_reform_contributions.csv"],
          "Contribution of individual reforms", ratings=True)
source("impact_scenarios.csv", "impact_effects.csv", "impact_cumulative_2030.csv", "impact_reform_contributions.csv",
       "impact_coefficients.csv")
fraser_note()
footer()
