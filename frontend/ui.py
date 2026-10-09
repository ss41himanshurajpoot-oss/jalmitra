import streamlit as st
from i18n import tr

# Solid, field-inspired palette: soil, leaf, water and charcoal.
FOREST = "#315B35"
FOREST_DARK = "#203F26"
LEAF = "#6B8E3D"
SOIL = "#8A623D"
WATER = "#2F7180"
INK = "#242A22"
MUTED = "#697365"
BORDER = "#D9DDCF"
PAPER = "#F5F4EC"
WHITE = "#FFFFFF"
GOLD = "#C59A43"
RED = "#A9483E"


def inject_css():
    st.markdown(f"""
    <style>
    :root {{ color-scheme: light; }}
    .stApp {{ background:{PAPER}; color:{INK}; }}
    [data-testid="stAppDeployButton"] {{ display:none; }}
    [data-testid="stAppViewContainer"] > .main {{ background:{PAPER}; }}
    .main .block-container {{ max-width:1450px; padding-top:1.25rem; padding-bottom:2.5rem; }}
    section[data-testid="stSidebar"] {{ background:#E8EBDD; border-right:1px solid {BORDER}; }}
    section[data-testid="stSidebar"] > div {{ padding-top:1rem; }}
    h1,h2,h3,h4 {{ color:{INK} !important; letter-spacing:-.025em; }}
    p, label, [data-testid="stCaptionContainer"] {{ color:{MUTED}; }}
    .jm-brand {{ padding:18px; background:{FOREST_DARK}; color:white; border-radius:8px; margin-bottom:16px; }}
    .jm-brand-name {{ font-size:28px; font-weight:800; color:#FFFFFF; letter-spacing:-.04em; }}
    .jm-brand-tag {{ font-size:11px; color:#D7E1CF; margin-top:3px; }}
    .jm-header {{ background:{FOREST_DARK}; padding:25px 28px; border-radius:8px; color:white; margin-bottom:20px; }}
    .jm-eyebrow {{ color:#C7D9A5; font-size:11px; font-weight:800; letter-spacing:.13em; text-transform:uppercase; }}
    .jm-title {{ font-size:32px; line-height:1.15; font-weight:800; color:white; margin-top:7px; }}
    .jm-subtitle {{ font-size:14px; color:#E0E7D9; margin-top:8px; max-width:850px; }}
    .jm-card {{ background:{WHITE}; border:1px solid {BORDER}; border-radius:9px; padding:18px; margin-bottom:14px; }}
    .jm-card-green {{ border-top:4px solid {LEAF}; }}
    .jm-card-water {{ border-top:4px solid {WATER}; }}
    .jm-card-soil {{ border-top:4px solid {SOIL}; }}
    .jm-label {{ font-size:11px; font-weight:800; color:{MUTED}; text-transform:uppercase; letter-spacing:.07em; }}
    .jm-value {{ font-size:28px; font-weight:800; color:{INK}; line-height:1.25; margin-top:5px; }}
    .jm-note {{ font-size:12px; color:{MUTED}; margin-top:4px; }}
    .jm-section {{ font-size:20px; font-weight:800; margin:18px 0 8px; color:{INK}; }}
    .jm-subsection {{ font-size:13px; color:{MUTED}; margin-bottom:12px; }}
    .jm-pill {{ display:inline-block; background:#E7EDDE; color:{FOREST_DARK}; border-radius:4px; padding:5px 9px; font-size:11px; font-weight:800; }}
    .jm-decision {{ padding:16px; border-radius:6px; font-size:21px; font-weight:850; text-align:center; }}
    .jm-go {{ background:#E4EDDA; color:{FOREST_DARK}; border:1px solid #C9D8BA; }}
    .jm-stop {{ background:#F5E6E1; color:#873E35; border:1px solid #E4C6BD; }}
    .jm-recommendation {{ padding:22px; margin:8px 0 16px; }}
    .jm-result-title {{ font-size:25px; font-weight:800; line-height:1.25; margin-top:6px; }}
    .jm-result-copy {{ font-size:15px; line-height:1.6; margin-top:7px; }}
    .jm-skip {{ background:#F5E6E1; color:#71372F; border-left:6px solid {RED}; }}
    .jm-irrigate {{ background:#E4EDDA; color:{FOREST_DARK}; border-left:6px solid {LEAF}; }}
    .jm-delay {{ background:#F6EED9; color:#6A501B; border-left:6px solid {GOLD}; }}
    .jm-recommendation .jm-result-title, .jm-recommendation .jm-result-copy {{ color:inherit; }}
    [data-testid="stTable"] {{ background:{WHITE}; }}
    .jm-footer {{ margin-top:28px; padding-top:14px; border-top:1px solid {BORDER}; font-size:11px; color:{MUTED}; }}
    div[data-testid="stMetric"] {{ background:{WHITE}; border:1px solid {BORDER}; padding:13px; border-radius:7px; }}
    div[data-testid="stMetricLabel"] p {{ color:{MUTED} !important; font-weight:700; }}
    .stButton > button, .stDownloadButton > button {{ background:{FOREST}; color:white; border:1px solid {FOREST}; border-radius:5px; font-weight:750; min-height:42px; }}
    .stButton > button:hover, .stDownloadButton > button:hover {{ background:{FOREST_DARK}; color:white; border-color:{FOREST_DARK}; }}
    input, textarea {{ border-radius:4px !important; }}
    [data-testid="stSelectbox"] label, [data-testid="stNumberInput"] label, [data-testid="stSlider"] label {{ font-weight:700; color:{INK}; }}
    hr {{ border-color:{BORDER}; }}
    @media (max-width: 700px) {{
      .main .block-container {{ padding:1rem .85rem 2rem; }}
      .jm-header {{ padding:19px 18px; }}
      .jm-title {{ font-size:26px; }}
      .jm-recommendation {{ padding:17px; }}
      .jm-result-title {{ font-size:21px; }}
    }}
    </style>
    """, unsafe_allow_html=True)


def sidebar(active_page=""):
    st.sidebar.markdown(f"""
    <div class="jm-brand">
      <div class="jm-brand-name">JalMitra</div>
      <div class="jm-brand-tag">{tr("brand_tag")}</div>
    </div>
    """, unsafe_allow_html=True)
    if active_page:
        st.sidebar.caption(f"{tr('current_page')} · {active_page}")
    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**{tr('optimizes')}**")
    st.sidebar.markdown(
        f"- {tr('opt_water')}\n- {tr('opt_energy')}\n- {tr('opt_pump')}"
    )
    st.sidebar.caption(tr("data_note"))


def page_header(title, subtitle, eyebrow="SMART IRRIGATION • ENERGY & CARBON"):
    if eyebrow == "SMART IRRIGATION • ENERGY & CARBON":
        eyebrow = tr("eyebrow")
    st.markdown(f"""
    <div class="jm-header">
      <div class="jm-eyebrow">{eyebrow}</div>
      <div class="jm-title">{title}</div>
      <div class="jm-subtitle">{subtitle}</div>
    </div>""", unsafe_allow_html=True)


def footer():
    st.markdown(f'<div class="jm-footer">{tr("footer")}</div>', unsafe_allow_html=True)
