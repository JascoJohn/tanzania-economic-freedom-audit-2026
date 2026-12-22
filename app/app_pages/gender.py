import re

import plotly.graph_objects as go
import streamlit as st

from lib import C, card, card_header, chart, footer, load_text, num, showing, source, table, tiles, wrap

st.title("Gender and inclusion")
st.markdown(
    "Section 4.7 of the report looks at how economic freedom differs for women and other groups, and at how the "
    "Reform Matrix addresses it. The EFW index includes a gender adjustment in Area 2, based on legal equality for "
    "women."
)

g = load_text("report_extracts/table_4_7_gender_indicators.csv")
t = load_text("report_extracts/table_4_8_inclusion_features.csv")


def ssa(s):
    m = re.search(r"Sub-Saharan Africa\s+([\d.]+)", s)
    return float(m.group(1)) if m else None


g["tz"] = [num(v) for v in g.Tanzania]
g["ssa"] = [ssa(v) for v in g.Comparison]
both = g.dropna(subset=["tz", "ssa"])
items = [dict(label=r.Indicator[:48] + ("…" if len(r.Indicator) > 48 else ""), value=f"{r.tz:g}", delta=f"{r.tz - r.ssa:+.1f}",
              vs="vs Sub-Saharan Africa", help=r.Indicator) for r in both.head(3).itertuples()]
items.append(dict(label="Reform Matrix actions with inclusion features", value=str(len(t))))
tiles(items)

c = C()
with card("indicators"):
    card_header("Gender and inclusion indicators for Tanzania (Table 4.7)")
    if not both.empty:
        lab = [wrap(s, 34) for s in both.Indicator]
        fig = go.Figure()
        fig.add_bar(y=lab, x=both.tz, orientation="h", name="Tanzania", marker_color=c["tz"],
                    hovertemplate="Tanzania: %{x}<extra></extra>")
        fig.add_bar(y=lab, x=both.ssa, orientation="h", name="Sub-Saharan Africa", marker_color=c["other"],
                    hovertemplate="Sub-Saharan Africa: %{x}<extra></extra>")
        fig.update_layout(barmode="group", yaxis=dict(autorange="reversed", automargin=True), xaxis_title="Value (as in Table 4.7)",
                          margin=dict(t=60))
        chart(fig, "gi_chart", "Grouped bar chart of Tanzania against Sub-Saharan Africa for Table 4.7 indicators with both values",
              height=max(320, 80 * len(both)))
        st.caption("Indicators with a numeric Tanzania value and a Sub-Saharan Africa comparison in Table 4.7.")
    table(g.drop(columns=["tz", "ssa"]), "table_4_7_gender_indicators", ["report_extracts/table_4_7_gender_indicators.csv"],
          "Table 4.7 gender and inclusion indicators")

with card("features"):
    keys = ["gi_feat_actions"]
    pop = card_header("Gender and inclusion features of the Reform Matrix (Table 4.8)", "gi_feat", keys)
    with pop:
        pick = st.multiselect("Reform Matrix actions", list(t.Action), default=list(t.Action), key="gi_feat_actions")
    showing([f"{len(pick)} of {len(t)} actions" if len(pick) != len(t) else ""])
    f = t[t.Action.isin(pick)]
    if f.empty:
        st.info("Select at least one action in this table's Filters.")
    else:
        table(f, "table_4_8_inclusion_features", ["report_extracts/table_4_8_inclusion_features.csv"],
              "Table 4.8 inclusion features of Reform Matrix actions")
source("report_extracts/table_4_7_gender_indicators.csv", "report_extracts/table_4_8_inclusion_features.csv")
footer()
