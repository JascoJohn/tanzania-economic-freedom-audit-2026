import streamlit as st

from lib import card, card_header, footer, fraser_note, load_text, showing, source, table, tiles

st.title("Monitoring and evaluation indicators")
st.markdown(
    "The M&E framework (Appendix 6) gives each Reform Matrix action one or more indicators (I-1 to I-32), with a "
    "baseline, an indicative target, the data source and how often it is measured. Several baselines are EFW ratings."
)

m = load_text("report_extracts/appendix6_me_indicators.csv")
is_efw = m["Source; frequency"].str.contains("EFW|Fraser", case=False) | m.Indicator.str.contains("EFW", case=False)
first_round = m["Baseline (year)"].str.contains("First monitoring round", case=False)

tiles([
    dict(label="Indicators", value=str(len(m))),
    dict(label="EFW-based", value=str(int(is_efw.sum()))),
    dict(label="Baseline set in first monitoring round", value=str(int(first_round.sum()))),
])

with card("table"):
    keys = ["me_tbl_search", "me_tbl_efw"]
    pop = card_header("Indicators", "me_tbl", keys)
    with pop:
        q = st.text_input("Search indicators", key="me_tbl_search", placeholder="e.g. land, border, EFW")
        efw_only = st.toggle("EFW-based indicators only", key="me_tbl_efw")
    showing([f"search “{q}”" if q else "", "EFW-based only" if efw_only else ""])
    f = m
    if q:
        f = f[f.Indicator.str.contains(q, case=False) | f["Source; frequency"].str.contains(q, case=False)]
    if efw_only:
        f = f[f.index.isin(m[is_efw].index)]
    st.caption(f"{len(f)} of {len(m)} indicators")
    if f.empty:
        st.info("No indicator matches this table's Filters.")
    else:
        table(f.drop(columns=["section"]), "me_indicators", ["report_extracts/appendix6_me_indicators.csv"],
              "Monitoring and evaluation indicators", ratings=True)
source("report_extracts/appendix6_me_indicators.csv")
fraser_note()
footer()
