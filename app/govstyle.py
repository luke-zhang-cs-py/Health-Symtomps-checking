"""Public-sector look for the Streamlit pages: header, phase banner, footer and CSS.

The style follows common UK public-service design patterns (plain type, a
strong header, a phase banner, green start buttons, a grey footer). It does
not use any real government logo, crest or typeface, and every page says
clearly that this is a prototype and not an official service.

common.page_header() calls header(); each page calls common.page_footer()
at the end, which calls footer().
"""

from __future__ import annotations

import streamlit as st

SERVICE_NAME = "WaitWatch NI"
SERVICE_TAGLINE = "For GP practices · Northern Ireland"
SOURCE_URL = "https://github.com/luke-zhang-cs-py/Health-Symtomps-checking"

# Colours (kept in one place so charts and CSS agree)
BLUE_DARK = "#0b2a4a"  # header
BLUE = "#1d70b8"  # links, accents
GREEN = "#00703c"  # primary buttons
TEXT = "#0b0c0c"
GREY_BG = "#f3f2f1"
GREY_BORDER = "#b1b4b6"
YELLOW_FOCUS = "#ffdd00"

CSS = f"""
<style>
/* ---- base type -------------------------------------------------------- */
/* Every element except Streamlit's icon glyphs, which need their own icon font. */
html, body, .stApp *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {{
  font-family: Arial, "Helvetica Neue", Helvetica, sans-serif !important;
}}
.stApp {{ color: {TEXT}; }}
.stMarkdown p, .stMarkdown li {{ font-size: 1.1rem; line-height: 1.45; }}
h1, h2, h3, h4 {{ font-weight: 700 !important; color: {TEXT} !important; letter-spacing: 0 !important; }}
h1 {{ font-size: 2.5rem !important; line-height: 1.1 !important; padding: 0 0 .25rem !important; }}
h2 {{ font-size: 1.9rem !important; }}
h3 {{ font-size: 1.45rem !important; }}
a, a:visited {{ color: {BLUE} !important; text-decoration: underline; text-underline-offset: .15em; }}
a:hover {{ color: #003078 !important; text-decoration-thickness: 3px; }}
a:focus, button:focus-visible, [role="radio"]:focus-visible, input:focus {{
  outline: 3px solid transparent !important;
  background-color: {YELLOW_FOCUS} !important;
  box-shadow: 0 -2px {YELLOW_FOCUS}, 0 4px {TEXT} !important;
  color: {TEXT} !important;
}}
.stCaption, [data-testid="stCaptionContainer"] {{ color: #505a5f !important; font-size: 1rem !important; }}

/* ---- Streamlit chrome ------------------------------------------------- */
[data-testid="stHeader"] {{ background: {BLUE_DARK} !important; height: 3rem; }}
[data-testid="stHeader"] button, [data-testid="stHeader"] svg {{ color: #fff !important; fill: #fff !important; }}
[data-testid="stDecoration"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"],
#MainMenu, footer, [data-testid="stStatusWidget"] {{ display: none !important; }}
[data-testid="stMainBlockContainer"], .block-container {{
  padding: 3rem 2.5rem 0 !important; max-width: 1100px;
}}

/* Top navigation links sit on the dark header: white text, active page underlined in bold. */
[data-testid="stHeader"] [data-testid="stTopNavLink"], [data-testid="stHeader"] [data-testid="stTopNavLink"] span,
[data-testid="stHeader"] [data-testid="stTopNavLink"] p {{ color: #fff !important; text-decoration: none !important; }}
[data-testid="stHeader"] [data-testid="stTopNavLink"]:hover {{ background: rgba(255, 255, 255, .12) !important; }}
[data-testid="stHeader"] [data-testid="stTopNavLink"][aria-current="page"] {{
  background: rgba(255, 255, 255, .18) !important; box-shadow: inset 0 -3px 0 #fff;
}}
[data-testid="stHeader"] [data-testid="stTopNavLink"][aria-current="page"] span {{ font-weight: 700; }}

/* ---- header + phase banner (our own HTML) ----------------------------- */
.gov-header {{
  background: {BLUE_DARK}; color: #fff; margin: 0 -2.5rem; padding: 1.25rem 2.5rem 1rem;
  border-bottom: 10px solid {BLUE}; display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;
}}
.gov-header .mark {{
  width: 42px; height: 42px; border: 3px solid #fff; display: grid; place-items: center;
  font-weight: 700; font-size: 1.05rem; flex: 0 0 auto;
}}
.gov-header .name {{ font-size: 1.6rem; font-weight: 700; line-height: 1.1; color: #fff; }}
.gov-header .tag {{ font-size: 1rem; color: #dbe6f1; }}
.gov-phase {{
  margin: 0 -2.5rem 1.75rem; padding: .7rem 2.5rem; border-bottom: 1px solid {GREY_BORDER};
  font-size: 1rem; line-height: 1.4; display: flex; gap: .75rem; align-items: baseline;
}}
.gov-phase .badge {{
  background: {BLUE}; color: #fff; font-weight: 700; font-size: .85rem; letter-spacing: .05em;
  text-transform: uppercase; padding: .2rem .5rem; flex: 0 0 auto;
}}
.gov-lead {{ font-size: 1.35rem !important; line-height: 1.35; color: {TEXT}; margin: .25rem 0 1.25rem; max-width: 46rem; }}

/* ---- footer ----------------------------------------------------------- */
.gov-footer {{
  background: {GREY_BG}; border-top: 1px solid {GREY_BORDER}; margin: 3rem -2.5rem 0; padding: 2rem 2.5rem 2.5rem;
  font-size: 1rem; line-height: 1.45; color: {TEXT};
}}
.gov-footer h2 {{ font-size: 1.3rem !important; margin: 0 0 .5rem; padding: 0; }}
.gov-footer .cols {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 2rem; }}
.gov-footer .urgent {{ border-left: 10px solid #d4351c; padding-left: 1rem; }}
.gov-footer .meta {{ border-top: 1px solid {GREY_BORDER}; margin-top: 1.75rem; padding-top: 1rem; color: #505a5f; }}

/* ---- sidebar navigation ----------------------------------------------- */
[data-testid="stSidebar"] {{ background: {GREY_BG} !important; border-right: 1px solid {GREY_BORDER}; }}
[data-testid="stSidebarNav"] a {{ border-radius: 0 !important; border-left: 5px solid transparent; }}
[data-testid="stSidebarNav"] a span {{ color: {BLUE} !important; font-size: 1.05rem; text-decoration: underline; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ border-left-color: {BLUE}; background: #fff !important; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color: {TEXT} !important; font-weight: 700; text-decoration: none; }}

/* ---- buttons ---------------------------------------------------------- */
.stButton button, .stFormSubmitButton button, [data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondaryFormSubmit"],
[data-testid="stBaseButton-primaryFormSubmit"] {{
  border-radius: 0 !important; border: 2px solid transparent !important; font-size: 1.1rem !important;
  padding: .45rem 1rem !important;
}}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: {GREEN} !important; color: #fff !important; box-shadow: 0 2px 0 #002d18 !important;
}}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{ background: #005a30 !important; }}
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: {GREY_BG} !important; color: {TEXT} !important; box-shadow: 0 2px 0 #929191 !important;
}}

/* Start button: a page link inside st.container(key="start") */
.st-key-start [data-testid="stPageLink"] a {{
  display: inline-flex; background: {GREEN}; box-shadow: 0 2px 0 #002d18; padding: .6rem 1.2rem; border-radius: 0;
  text-decoration: none !important;
}}
.st-key-start [data-testid="stPageLink"] a span, .st-key-start [data-testid="stPageLink"] a p {{
  color: #fff !important; font-size: 1.3rem !important; font-weight: 700;
}}
.st-key-start [data-testid="stPageLink"] a:hover {{ background: #005a30; }}

/* Link cards on the home page: page links inside st.container(key="cards...") */
[class*="st-key-card"] {{ border-top: 5px solid {BLUE}; background: {GREY_BG}; padding: 1rem 1.1rem 1.1rem; height: 100%; }}
[class*="st-key-card"] [data-testid="stPageLink"] a span, [class*="st-key-card"] [data-testid="stPageLink"] a p {{
  color: {BLUE} !important; font-size: 1.25rem !important; font-weight: 700; text-decoration: underline;
}}
[data-testid="stPageLink"] a {{ padding-left: 0 !important; }}
[data-testid="stPageLink"] a:hover {{ background: transparent !important; }}

/* ---- notices (st.info / success / warning / error) -------------------- */
[data-testid="stAlertContainer"], [data-baseweb="notification"] {{
  border-radius: 0 !important; background: #fff !important; color: {TEXT} !important;
  border-left: 10px solid {GREY_BORDER} !important; padding-left: .25rem;
}}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {{ border-left-color: {BLUE} !important; background: #f4f8fb !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{ border-left-color: {GREEN} !important; background: #f3f9f6 !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{ border-left-color: #f47738 !important; background: #fef7f2 !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{ border-left-color: #d4351c !important; background: #fdf4f2 !important; }}
[data-testid="stAlertContainer"] p {{ color: {TEXT} !important; }}

/* ---- metrics, tabs, expanders, inputs --------------------------------- */
[data-testid="stMetric"] {{ border-top: 5px solid {BLUE}; background: {GREY_BG}; padding: .75rem 1rem; }}
[data-testid="stMetricValue"] {{ font-weight: 700; color: {TEXT}; font-size: 1.75rem !important; }}
[data-testid="stMetricLabel"] p {{ font-size: 1rem !important; color: #505a5f; }}
.stTabs [data-baseweb="tab"] {{ font-size: 1.05rem; }}
.stTabs [aria-selected="true"] {{ font-weight: 700; }}
[data-testid="stExpander"] details {{ border-radius: 0 !important; }}
[data-testid="stExpander"] summary p {{ color: {BLUE}; text-decoration: underline; }}
[data-baseweb="select"] > div, [data-baseweb="input"], textarea {{ border-radius: 0 !important; border: 2px solid {TEXT} !important; }}
[data-testid="stForm"] {{ border-radius: 0 !important; border: 1px solid {GREY_BORDER} !important; }}
hr {{ border-color: {GREY_BORDER} !important; }}
</style>
"""


def header(lead: str | None = None) -> None:
    """Inject the CSS, the service header and the prototype phase banner."""
    st.html(CSS)
    st.html(
        f"""
<div class="gov-header" role="banner">
  <div class="mark" aria-hidden="true">WW</div>
  <div><div class="name">{SERVICE_NAME}</div><div class="tag">{SERVICE_TAGLINE}</div></div>
</div>
<div class="gov-phase">
  <span class="badge">Prototype</span>
  <span>This is a student hackathon prototype for GP practices, <strong>not an official government or Health and
  Social Care (HSC) service</strong>. All patient data is synthetic. Do not enter real patient details.</span>
</div>
"""
    )


def footer() -> None:
    """The page footer with urgent-help information and prototype notices."""
    st.html(
        f"""
<div class="gov-footer" role="contentinfo">
  <div class="cols">
    <div class="urgent">
      <h2>Clinical safety</h2>
      <p>Scores, flags and possible conditions support clinical judgement. They do not replace it, and they are
      not a diagnosis.</p>
      <p>A flag never changes anyone's place on a waiting list.</p>
      <p>Signposting for patients: <strong>999</strong> in an emergency; Lifeline <strong>0808 808 8000</strong>;
      Samaritans <strong>116 123</strong>.</p>
    </div>
    <div>
      <h2>About this prototype</h2>
      <p>{SERVICE_NAME} shows how a GP practice could triage patients' health checks and keep watch over
      patients on hospital waiting lists, using simple rules anyone can read.</p>
      <p>Every number on this site is synthetic or a placeholder.</p>
    </div>
    <div>
      <h2>Support links</h2>
      <p><a href="{SOURCE_URL}" target="_blank" rel="noopener">Source code on GitHub</a></p>
      <p><a href="{SOURCE_URL}/blob/main/docs/health_check.md" target="_blank" rel="noopener">How the health check works</a></p>
      <p><a href="{SOURCE_URL}/blob/main/docs/flagging_logic.md" target="_blank" rel="noopener">How flagging works</a></p>
      <p><a href="{SOURCE_URL}/blob/main/docs/assumptions.md" target="_blank" rel="noopener">Assumptions and placeholders</a></p>
    </div>
  </div>
  <div class="meta">Not an official government website. Released under the MIT licence.</div>
</div>
"""
    )
