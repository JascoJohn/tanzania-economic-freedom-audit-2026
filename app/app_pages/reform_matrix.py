import plotly.graph_objects as go
import streamlit as st

from lib import C, card, card_header, chart, footer, load_text, showing, source, table, tiles

st.title("Reform Matrix tracker")
st.markdown(
    "The Reform Matrix sets out 23 actions (B1–B23) across the five areas. **Tier** gives the priority (1 = immediate). "
    "**Status** is the baseline status at the time of the audit. The success indicators link to the M&E framework "
    "(I-numbers)."
)

rm = load_text("report_extracts/reform_matrix_tracker.csv")
tiers = sorted(rm.Tier.unique())
areas = list(dict.fromkeys(rm.area))
statuses = sorted(rm.Status.unique())

tiles([
    dict(label="Actions", value=str(len(rm))),
    dict(label="Tier 1 (immediate)", value=str(rm.Tier.str.startswith("1").sum())),
    dict(label="In progress", value=str((rm.Status == "In progress").sum())),
    dict(label="Partially in progress", value=str((rm.Status == "Partially in progress").sum())),
    dict(label="Under preparation", value=str((rm.Status == "Under preparation").sum())),
    dict(label="Not started", value=str((rm.Status == "Not started").sum())),
    dict(label="Implemented", value=str((rm.Status == "Implemented").sum())),
])

c = C()
with card("summary"):
    card_header("Status by tier")
    order = ["In progress", "Under preparation", "Not started"] + [x for x in statuses if x not in
                                                                    ("In progress", "Under preparation", "Not started")]
    cnt = rm.groupby(["Tier", "Status"]).size().unstack(fill_value=0)
    fig = go.Figure()
    for st_, col in zip(order, [c["pos"], c["avg"], c["other"], c["seq"][3], c["seq"][5]]):
        if st_ in cnt.columns:
            fig.add_bar(x=[f"Tier {t}" for t in cnt.index], y=cnt[st_], name=st_, marker_color=col,
                        hovertemplate=f"%{{x}}, {st_}: %{{y}} actions<extra></extra>")
    fig.update_layout(barmode="stack", yaxis_title="Actions", margin=dict(t=60))
    chart(fig, "rm_status_chart", "Stacked bar chart of Reform Matrix actions by tier and baseline status", height=340)
    t2 = cnt.reset_index()
    t2.insert(0, "Tier", t2.pop("Tier"))
    table(t2, "reform_matrix_status_by_tier", ["report_extracts/reform_matrix_tracker.csv"], "Counts of actions by tier and status")

with card("table"):
    keys = ["rm_tbl_tier", "rm_tbl_area", "rm_tbl_status", "rm_tbl_search", "rm_tbl_detail"]
    pop = card_header("Actions", "rm_tbl", keys)
    with pop:
        tier = st.multiselect("Tier", tiers, default=tiers, key="rm_tbl_tier")
        area = st.multiselect("Area", areas, default=areas, key="rm_tbl_area")
        status = st.multiselect("Status", statuses, default=statuses, key="rm_tbl_status")
        q = st.text_input("Search lead institution or action", key="rm_tbl_search", placeholder="e.g. Ministry of Finance")
    showing(["tier " + ", ".join(tier) if len(tier) != len(tiers) else "",
             f"{len(area)} of {len(areas)} areas" if len(area) != len(areas) else "",
             "status " + ", ".join(status) if len(status) != len(statuses) else "",
             f"search “{q}”" if q else ""])
    f = rm[rm.Tier.isin(tier) & rm.area.isin(area) & rm.Status.isin(status)]
    if q:
        f = f[f["Lead institutions"].str.contains(q, case=False) | f.action.str.contains(q, case=False)]
    st.caption(f"{len(f)} of {len(rm)} actions")
    if f.empty:
        st.info("No action matches this table's Filters.")
    else:
        table(f[["ref", "action", "area", "Tier", "Lead institutions", "Status", "Success indicators", "Timeline"]],
              "reform_matrix_actions", ["report_extracts/reform_matrix_tracker.csv"], "Reform Matrix actions matching the filters")
        pick = st.selectbox("Details for action", list(f.ref + " " + f.action), key="rm_tbl_detail")
        row = f[(f.ref + " " + f.action) == pick].iloc[0]
        st.markdown(f"**{pick}** · Tier {row.Tier} · {row.Status}")
        st.markdown(f"**Action steps.** {row['Action steps']}")
        st.markdown(f"**Basis for baseline status.** {row['Basis for baseline status']}")
        st.markdown(f"**Priority assessment.** Evidence: {row.Evidence}; economic impact: {row['Economic impact']}; "
                    f"EFW rating effect: {row['EFW rating effect']}; feasibility: {row.Feasibility}; stakeholder support: "
                    f"{row['Stakeholder support']}.")
source("report_extracts/reform_matrix_tracker.csv")
footer()
