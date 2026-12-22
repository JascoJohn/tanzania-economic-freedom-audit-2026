"""Shared helpers for the dashboard: data loading, light/dark theme, KPI tiles, cards, Plotly styling, tables with
CSV download, source lines and the citation footer."""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

VERSION = "v1.0.0"
# Same wording as LICENSE, LICENSE-DATA, README.md, CITATION.cff and .zenodo.json
LICENCE = [
    "Reports, and figures and tables copied from them (here: reports/, outputs/efw2026/figures/ and app/data/report_extracts/): © 2026 Liberty Sparks, CC BY-NC-ND 4.0. Permission for other uses should be sought from Liberty Sparks.",
    "Code, including app/, tools/ and config/: © 2026 Rosemary Mnongya, Jasco John, Samwel Sanga Alananga and Mboni Kibelloh, MIT licence.",
    "The authors' own derived data: © 2026 Rosemary Mnongya, Jasco John, Samwel Sanga Alananga and Mboni Kibelloh, CC BY 4.0.",
    "Fraser Institute ratings: credited to the Fraser Institute and not covered by these licences. Obtain them from https://www.fraserinstitute.org/economic-freedom/dataset.",
    "Other third-party data: under the terms of its source.",
]
DOIS = {"Report": "10.5281/zenodo.24439592", "Data": "10.5281/zenodo.24442148", "Code": "10.5281/zenodo.24442024"}
DATA = Path(__file__).parent / "data"
REPO = "https://github.com/JascoJohn/tanzania-economic-freedom-audit-2026"
FRASER_TXT = ("Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). Economic Freedom Dataset, published in "
              "Economic Freedom of the World: 2026 Annual Report. Fraser Institute.")
FRASER = ("Gwartney, J., Lawson, R., Murphy, R., & Mitchell, M. (2026). *Economic Freedom Dataset*, published in "
          "*Economic Freedom of the World: 2026 Annual Report*. Fraser Institute.")
AREA_NAMES = {"Summary": "Summary rating", "Area 1": "Area 1: Size of Government", "Area 2": "Area 2: Legal System and Property Rights",
              "Area 3": "Area 3: Sound Money", "Area 4": "Area 4: Freedom to Trade Internationally", "Area 5": "Area 5: Regulation",
              "AREA1": "Area 1: Size of Government", "AREA2": "Area 2: Legal System and Property Rights",
              "AREA3": "Area 3: Sound Money", "AREA4": "Area 4: Freedom to Trade Internationally", "AREA5": "Area 5: Regulation"}
SHORT = {"Summary": "Summary", "Area 1": "Size of Government", "Area 2": "Legal System", "Area 3": "Sound Money",
         "Area 4": "Freedom to Trade", "Area 5": "Regulation"}

PALETTE = {
    "light": dict(bg="#ffffff", side="#f4f4f2", card="#fafaf8", text="#1f1f1d", muted="#55544f", border="#e0dfda",
                  grid="#e8e7e2", code_bg="#f0efeb", code_fg="#3d3c38", tz="#1f6fd1", other="#b9b8b2", avg="#c2591f", pos="#12865e", neg="#c93a36",
                  seq=["#1f6fd1", "#c2591f", "#12865e", "#7b4fc9", "#8a8984", "#b0367a"]),
    "dark": dict(bg="#0f1012", side="#16181b", card="#1b1d21", text="#ececea", muted="#b8b7b2", border="#33363c",
                 grid="#2c2f34", code_bg="#26292e", code_fg="#d7d6d1", tz="#5aa2f2", other="#5d6066", avg="#f0904f", pos="#3ccf95", neg="#ff7a74",
                 seq=["#5aa2f2", "#f0904f", "#3ccf95", "#b495f0", "#a9a8a3", "#f07ab8"]),
}


def mode() -> str:
    return "dark" if st.session_state.get("theme_dark") else "light"


def C() -> dict:
    return PALETTE[mode()]


def apply_theme() -> None:
    """CSS for the light/dark toggle (Streamlit has no runtime theme API): page, sidebar, cards, tiles, tables,
    widget surfaces and text. Charts follow via style_fig()."""
    c = C()
    css = f"""
<style>
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stBottom"] > div {{
  background-color: {c['bg']} !important; }}
[data-testid="stSidebar"], [data-testid="stSidebar"] > div {{ background-color: {c['side']} !important; }}
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] * ,
[data-testid="stHeading"] *, [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] *,
[data-testid="stWidgetLabel"] *, [data-testid="stMetricLabel"] *, [data-testid="stMetricValue"],
[data-testid="stMetricValue"] *, [data-testid="stSidebarNav"] span, [data-testid="stSidebarNavItems"] span,
[data-testid="stSidebarNavSeparator"], [data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] * ,
[data-testid="stToggle"] p {{ color: {c['text']} !important; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {c['muted']} !important; }}
[data-testid="stMetricDelta"] [data-testid="stMarkdownContainer"], [data-testid="stMetricDelta"] [data-testid="stMarkdownContainer"] * {{
  color: inherit !important; }}
[data-testid="stMarkdownContainer"] a {{ color: {c['tz']} !important; }}
.stApp code, [data-testid="stCaptionContainer"] code, [data-testid="stMarkdownContainer"] code {{
  background-color: {c['code_bg']} !important; color: {c['code_fg']} !important; border: 1px solid {c['border']}; }}
[data-testid="stSelectbox"] div, [data-testid="stMultiSelect"] div, [data-testid="stTextInput"] div,
[data-testid="stNumberInput"] div, [data-testid="stDateInput"] div, [data-testid="stTextArea"] div,
[data-testid="stTextInputRootElement"] {{ background-color: {c['card']} !important; color: {c['text']} !important;
  border-color: {c['border']} !important; }}
[data-testid="stSelectbox"] [data-testid="stWidgetLabel"], [data-testid="stSelectbox"] [data-testid="stWidgetLabel"] *,
[data-testid="stMultiSelect"] [data-testid="stWidgetLabel"], [data-testid="stMultiSelect"] [data-testid="stWidgetLabel"] *,
[data-testid="stTextInput"] [data-testid="stWidgetLabel"], [data-testid="stTextInput"] [data-testid="stWidgetLabel"] *,
[data-testid="stNumberInput"] [data-testid="stWidgetLabel"], [data-testid="stNumberInput"] [data-testid="stWidgetLabel"] *,
[data-testid="stDateInput"] [data-testid="stWidgetLabel"], [data-testid="stDateInput"] [data-testid="stWidgetLabel"] *,
[data-testid="stTextArea"] [data-testid="stWidgetLabel"], [data-testid="stTextArea"] [data-testid="stWidgetLabel"] * {{
  background-color: transparent !important; }}   /* widget labels have no box in dark mode */
[data-testid="stSelectbox"] input, [data-testid="stMultiSelect"] input, [data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input, [data-testid="stTextArea"] textarea {{ background-color: transparent !important;
  color: {c['text']} !important; -webkit-text-fill-color: {c['text']} !important; }}
.stApp input::placeholder, .stApp textarea::placeholder {{ color: {c['muted']} !important; -webkit-text-fill-color: {c['muted']} !important; }}
[data-testid="stSelectbox"] svg, [data-testid="stMultiSelect"] svg {{ fill: {c['muted']} !important; color: {c['muted']} !important; }}
[data-testid="stMultiSelect"] span[class] {{ color: inherit; }}
[role="listbox"], [role="listbox"] *, [role="option"], [data-testid="stSelectboxVirtualDropdown"],
[data-testid="stSelectboxVirtualDropdown"] * {{ background-color: {c['card']} !important; color: {c['text']} !important; }}
[role="option"]:hover, [role="option"][aria-selected="true"] {{ background-color: {c['border']} !important; }}
[data-testid="stSlider"] [data-testid="stSliderThumbValue"], [data-testid="stSlider"] div {{ color: {c['text']} !important; }}
[data-testid="stPopoverBody"], [data-testid="stPopoverBody"] > div, [data-baseweb="popover"] [data-testid="stVerticalBlock"] {{
  background-color: {c['card']} !important; color: {c['text']} !important; }}
[data-testid="stPopoverBody"] {{ border: 1px solid {c['border']} !important; }}
[data-testid="stPopoverBody"] [data-testid="stMarkdownContainer"] *, [data-testid="stPopoverBody"] [data-testid="stWidgetLabel"] * {{
  color: {c['text']} !important; }}
[data-testid="stPopover"] button, [data-testid="stPopoverButton"] {{ background-color: {c['card']} !important;
  color: {c['text']} !important; border-color: {c['border']} !important; }}
[data-testid="stPopover"] button p, [data-testid="stPopover"] button span {{ color: {c['text']} !important; }}
[class*="st-key-card"] {{ background-color: {c['card']} !important; border: 1px solid {c['border']} !important;
  border-radius: 0.6rem; padding: 0.9rem 1rem !important; }}
[data-testid="stMetric"] {{ background-color: {c['card']} !important; border-color: {c['border']} !important; }}
[data-testid="stTable"] table, [data-testid="stTable"] th, [data-testid="stTable"] td {{
  background-color: {c['card']} !important; color: {c['text']} !important; border-color: {c['border']} !important; }}
[data-testid="stTable"] th {{ background-color: {c['bg']} !important; font-weight: 600; }}
[data-baseweb="select"] > div, [data-baseweb="input"] > div, [data-baseweb="base-input"],
[data-testid="stTextInputRootElement"] input {{ background-color: {c['card']} !important; color: {c['text']} !important;
  border-color: {c['border']} !important; }}
[data-baseweb="select"] input, [data-baseweb="select"] div[value], [data-baseweb="select"] span:not([role="presentation"]) {{
  color: {c['text']} !important; }}
[data-baseweb="popover"] ul, [data-baseweb="popover"] li, [data-baseweb="menu"] {{ background-color: {c['card']} !important;
  color: {c['text']} !important; }}
[data-baseweb="tag"] {{ background-color: {c['tz']} !important; }}
[data-baseweb="tag"] span {{ color: #ffffff !important; }}
[data-testid^="stBaseButton"] {{ background-color: {c['card']} !important; color: {c['text']} !important;
  border-color: {c['border']} !important; }}
[data-testid^="stBaseButton"] p {{ color: {c['text']} !important; }}
[data-testid="stBaseButton-segmented_controlActive"], [data-testid="stBaseButton-pillsActive"] {{
  background-color: {c['tz']} !important; border-color: {c['tz']} !important; }}
[data-testid="stBaseButton-segmented_controlActive"] p, [data-testid="stBaseButton-pillsActive"] p {{ color: #ffffff !important; }}
hr {{ border-color: {c['border']} !important; }}
.block-container {{ padding-top: 2.2rem; }}
</style>"""
    st.html(css)


def style_fig(fig: go.Figure, height: int = 380) -> go.Figure:
    c = C()
    fig.update_layout(
        template="plotly_dark" if mode() == "dark" else "plotly_white", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color=c["text"], size=13),
        margin=dict(l=max(10, fig.layout.margin.l or 0), r=max(10, fig.layout.margin.r or 0), t=max(50, fig.layout.margin.t or 0),
                    b=max(10, fig.layout.margin.b or 0)), colorway=c["seq"],
        legend=dict(font=dict(color=c["text"]), bgcolor="rgba(0,0,0,0)", orientation="h", y=1.02, yanchor="bottom", x=0),
        hoverlabel=dict(bgcolor=c["card"], font_color=c["text"], bordercolor=c["border"]),
        title=dict(font=dict(color=c["text"], size=15)))
    fig.update_xaxes(gridcolor=c["grid"], zerolinecolor=c["grid"], linecolor=c["border"], tickfont=dict(color=c["text"]),
                     title_font=dict(color=c["text"]))
    fig.update_yaxes(gridcolor=c["grid"], zerolinecolor=c["grid"], linecolor=c["border"], tickfont=dict(color=c["text"]),
                     title_font=dict(color=c["text"]))
    return fig


def chart(fig: go.Figure, key: str, alt: str, height: int = 380) -> None:
    st.plotly_chart(style_fig(fig, height), key=key, theme=None, alt=alt, config={"displaylogo": False})


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name, comment="#", encoding="utf-8")


@st.cache_data
def load_text(name: str) -> pd.DataFrame:
    """Report extracts shown as text: every cell a string, blanks for missing values."""
    return pd.read_csv(DATA / name, comment="#", encoding="utf-8", dtype=str, keep_default_na=False)


@st.cache_data
def source_of(name: str) -> str:
    with open(DATA / name, encoding="utf-8") as f:
        line = f.readline().strip()
    return line[len("# Source: "):] if line.startswith("# Source: ") else ""


def source(*names: str) -> None:
    for n in names:
        st.caption(f":material/description: Source: {source_of(n)}")


def card(key: str):
    """Card-style section (keyed container; styled for both modes in apply_theme)."""
    return st.container(key=f"card_{key}")


def _fmt(df: pd.DataFrame) -> pd.DataFrame:
    """Display formatting only: whole numbers without decimals, others to at most 4 decimals, blanks for missing."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_numeric_dtype(out[col]):
            out[col] = [("" if pd.isna(v) else (str(int(v)) if float(v).is_integer() else f"{round(float(v), 4)}"))
                        for v in out[col]]
    return out


def table(df: pd.DataFrame, key: str, sources: list[str], alt: str, ratings: bool = False) -> None:
    """Table that follows the light/dark theme, with a CSV download of exactly the rows shown (same data rules),
    headed by its source line(s) and the Fraser citation where ratings are used."""
    st.table(_fmt(df.reset_index(drop=True)), border="horizontal", hide_index=True, alt=alt)
    head = "".join(f"# Source: {source_of(s)}\n" for s in sources)
    if ratings and "Fraser" not in head:
        head += f"# Ratings: {FRASER_TXT}\n"
    st.download_button("Download CSV", head + df.to_csv(index=False), file_name=f"{key}.csv", mime="text/csv",
                       key=f"dl_{key}", icon=":material/download:", on_click="ignore")


def tiles(items: list[dict]) -> None:
    """KPI tiles: value, short label and change against its comparison point."""
    with st.container(horizontal=True, gap="small"):
        for it in items:
            st.metric(it["label"], it["value"], delta=it.get("delta"), delta_color=it.get("delta_color", "normal"),
                      delta_description=it.get("vs"), help=it.get("help"), border=True, height="stretch")


def fraser_note() -> None:
    st.caption(f"Ratings: {FRASER}")


def footer() -> None:
    st.divider()
    st.caption(
        f"**Tanzania Economic Freedom Audit 2026** · {VERSION}. Mnongya, R., John, J., Alananga, S. S., & Kibelloh, M. (2026). "
        f"Commissioned by Liberty Sparks. Repository: [{REPO}]({REPO})."
    )
    st.caption(" · ".join(f"{k}: [doi.org/{v}](https://doi.org/{v})" for k, v in DOIS.items()))
    st.caption("**Licences**\n\n" + "\n".join(f"- {x}" for x in LICENCE))
    st.caption(f"EFW data: {FRASER}")


def num(s) -> float | None:
    try:
        return float(str(s).replace("−", "-").replace("+", "").replace("%", "").strip())
    except ValueError:
        return None


# ---------------------------------------------------------------- per-chart filters
def wrap(text: str, width: int = 22) -> str:
    """Wrap a label onto several lines for Plotly (<br>), never truncating."""
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    return "<br>".join(lines)


def _reset(keys: list[str]) -> None:
    for k in keys:
        st.session_state.pop(k, None)


def card_header(title: str, prefix: str | None = None, keys: list[str] | None = None, level: str = "subheader"):
    """Card title with, when the chart has its own controls, a "Filters" popover at the top right.
    Returns the popover container (use `with`) or None. The popover holds a Reset button that clears `keys`."""
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute", key=f"hdr_{prefix or title[:20]}"):
        (st.subheader if level == "subheader" else st.markdown)(title)
        if not prefix:
            return None
        pop = st.popover("Filters", icon=":material/tune:", key=f"{prefix}_popover")
    with pop:
        st.button("Reset", key=f"{prefix}_reset", icon=":material/restart_alt:", on_click=_reset, args=(keys or [],),
                  help="Back to the default view of this chart")
    return pop


def showing(parts: list[str]) -> None:
    """One-line caption of the active (non-default) filter state; nothing when the defaults are in use."""
    parts = [p for p in parts if p]
    if parts:
        st.caption("Showing: " + " · ".join(parts))


def sidebar_about() -> None:
    st.caption("**About and citation**")
    st.caption(" · ".join(f"[{k}](https://doi.org/{v})" for k, v in DOIS.items()))
    st.caption("Licences: see the foot of each page.")
