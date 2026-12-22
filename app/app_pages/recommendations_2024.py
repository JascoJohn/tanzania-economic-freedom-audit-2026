import plotly.graph_objects as go
import streamlit as st

from lib import C, card, card_header, chart, footer, load, load_text, showing, source, table, tiles, wrap

st.title("Progress on the 2024 recommendations")
st.markdown(
    "The 2024 Audit made headline recommendations for each pillar. This page shows, from documentary evidence, which "
    "have been implemented, which are in progress, and which show no public evidence of action."
)

t = load("report_extracts/table_4_1_progress_by_pillar.csv")
body = t[~t.Pillar.str.lower().str.startswith("total")]
h = load_text("report_extracts/appendix3_headline_recommendations.csv")
a = load_text("report_extracts/appendix3_policy_actions.csv")

tot = body[["Headline recommendations", "Implemented", "In progress or partially in progress", "No public evidence found"]].sum()
tiles([
    dict(label="Headline recommendations", value=str(int(tot.iloc[0]))),
    dict(label="Implemented", value=str(int(tot.iloc[1]))),
    dict(label="In progress", value=str(int(tot.iloc[2]))),
    dict(label="No public evidence", value=str(int(tot.iloc[3]))),
])

c = C()
with card("chart"):
    card_header("Status by pillar (Table 4.1)")
    fig = go.Figure()
    for k, col in (("Implemented", c["pos"]), ("In progress or partially in progress", c["avg"]), ("No public evidence found", c["other"])):
        fig.add_bar(y=[wrap(p, 22) for p in body.Pillar], x=body[k], orientation="h", name=k, marker_color=col,
                    hovertemplate=f"%{{y}}<br>{k}: %{{x}}<extra></extra>")
    fig.update_layout(barmode="stack", xaxis_title="Headline recommendations", yaxis=dict(autorange="reversed", automargin=True),
                      margin=dict(t=70))
    chart(fig, "r24_status_chart", "Stacked bar chart of 2024 headline recommendations by status and pillar", height=380)
    table(t, "table_4_1_progress_by_pillar", ["report_extracts/table_4_1_progress_by_pillar.csv"], "Table 4.1")

pillars = list(dict.fromkeys(h.pillar))
sts = sorted(h.Status.unique())
with card("headline"):
    keys = ["r24_head_pillar", "r24_head_status"]
    pop = card_header("Headline recommendations", "r24_head", keys)
    with pop:
        p = st.multiselect("Pillar", pillars, default=pillars, key="r24_head_pillar")
        s = st.multiselect("Status", sts, default=sts, key="r24_head_status")
    showing([f"{len(p)} of {len(pillars)} pillars" if len(p) != len(pillars) else "",
             "status " + ", ".join(s) if len(s) != len(sts) else ""])
    f = h[h.pillar.isin(p) & h.Status.isin(s)]
    if f.empty:
        st.info("No recommendation matches this table's Filters.")
    else:
        table(f, "headline_recommendations_2024", ["report_extracts/appendix3_headline_recommendations.csv"],
              "Headline recommendations of the 2024 Audit and their status")

areas = list(dict.fromkeys(a.policy_area))
with card("policy"):
    keys = ["r24_pol_area"]
    pop = card_header("Policy areas and principal actions", "r24_pol", keys)
    with pop:
        sel = st.multiselect("Policy area", areas, default=areas, key="r24_pol_area")
    showing([f"{len(sel)} of {len(areas)} policy areas" if len(sel) != len(areas) else ""])
    g = a[a.policy_area.isin(sel)]
    if g.empty:
        st.info("Select at least one policy area in this table's Filters.")
    else:
        table(g, "policy_actions_2024", ["report_extracts/appendix3_policy_actions.csv"],
              "Policy actions of the 2024 Audit and their status")
source("report_extracts/table_4_1_progress_by_pillar.csv", "report_extracts/appendix3_headline_recommendations.csv",
       "report_extracts/appendix3_policy_actions.csv")
footer()
