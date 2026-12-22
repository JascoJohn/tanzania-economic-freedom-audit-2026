"""Tanzania Economic Freedom Audit 2026: interactive dashboard (aggregate data only).

Run from the repository root:  streamlit run app/app.py
"""
import streamlit as st

from lib import apply_theme, sidebar_about

st.set_page_config(page_title="Tanzania Economic Freedom Audit 2026", page_icon=":material/insights:", layout="wide")

page = st.navigation(
    {
        "Index results": [
            st.Page("app_pages/overview.py", title="Overview", icon=":material/home:", default=True,
                    help="Headline figures: Tanzania's 2024 summary and area ratings and ranks."),
            st.Page("app_pages/benchmarking.py", title="Benchmarking SADC–EAC", icon=":material/leaderboard:",
                    help="Tanzania against SADC and EAC members: summary and area ratings, Tanzania's components, Appendix 8."),
            st.Page("app_pages/trends.py", title="Trends and decomposition", icon=":material/show_chart:",
                    help="Ratings 2014–2024 against group averages, and a waterfall of what drove the change."),
            st.Page("app_pages/box21.py", title="Box 2.1: investment data", icon=":material/account_balance:",
                    help="Why the government-investment component (1C) is disputed: EFW, NBS, IMF and WDI series."),
        ],
        "Reform": [
            st.Page("app_pages/impact.py", title="Economic impact", icon=":material/trending_up:",
                    help="Reform scenarios compared, and the contribution of each reform."),
            st.Page("app_pages/reform_matrix.py", title="Reform Matrix tracker", icon=":material/checklist:",
                    help="The 23 actions of the Reform Matrix: status summaries and a filterable table."),
            st.Page("app_pages/recommendations_2024.py", title="2024 recommendations", icon=":material/history:",
                    help="Progress on the recommendations of the 2024 Audit."),
            st.Page("app_pages/me_indicators.py", title="M&E indicators", icon=":material/monitoring:",
                    help="The monitoring and evaluation framework: indicators, baselines and targets."),
            st.Page("app_pages/gender.py", title="Gender and inclusion", icon=":material/diversity_3:",
                    help="Section 4.7: gender and inclusion indicators and Reform Matrix features."),
        ],
    }
)
with st.sidebar:   # navigation (above), the light/dark switch and the about/citation links only - no chart filters
    st.toggle("Dark mode", key="theme_dark", help="Switch between a white and a near-black background.")
    sidebar_about()
apply_theme()
page.run()
