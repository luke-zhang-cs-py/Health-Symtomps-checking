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
SERVICE_TAGLINE = "Health and care while you wait · Northern Ireland"
SOURCE_URL = "https://github.com/luke-zhang-cs-py/Health-Symtomps-checking"

# Colours (kept in one place so charts and CSS agree)
BLUE_DARK = "#0b2a4a"  # header
BLUE = "#1d70b8"  # links, accents
GREEN = "#00703c"  # primary buttons
PURPLE = "#4c2c92"  # the GP section on the start page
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
[data-testid="stHeader"] {{ background: {BLUE_DARK} !important; height: 4.25rem !important; }}
[data-testid="stHeader"] button, [data-testid="stHeader"] svg {{ color: #fff !important; fill: #fff !important; }}
[data-testid="stDecoration"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"],
#MainMenu, footer, [data-testid="stStatusWidget"] {{ display: none !important; }}
[data-testid="stMainBlockContainer"], .block-container {{
  padding: 4.25rem 2.5rem 0 !important; max-width: 1240px;
}}

/* ---- header + phase banner (our own HTML) ----------------------------- */
.gov-header {{
  background: {BLUE_DARK}; color: #fff; margin: 0 -2.5rem; padding: 1.25rem 2.5rem 1rem;
  border-bottom: 10px solid {BLUE}; display: flex; align-items: center; gap: 1rem;
}}
.gov-header .mark {{
  width: 42px; height: 42px; border: 3px solid #fff; display: grid; place-items: center;
  font-weight: 700; font-size: 1.05rem; flex: 0 0 auto;
}}
.gov-header .name {{ font-size: 1.75rem; font-weight: 700; line-height: 1.1; color: #fff; }}
.gov-header .tag {{ font-size: 1.05rem; color: #fff; }}
.gov-phase {{
  margin: 0 -2.5rem 1.75rem; padding: .7rem 2.5rem; border-bottom: 1px solid {GREY_BORDER};
  font-size: 1.05rem; line-height: 1.45; display: flex; gap: .75rem; align-items: baseline;
}}
.gov-phase .badge {{
  background: {BLUE}; color: #fff; font-weight: 700; font-size: .85rem; letter-spacing: .05em;
  text-transform: uppercase; padding: .2rem .5rem; flex: 0 0 auto;
}}
.gov-lead {{ font-size: 1.35rem !important; line-height: 1.35; color: {TEXT}; margin: .25rem 0 1.25rem; max-width: 46rem; }}

/* ---- footer ----------------------------------------------------------- */
.gov-footer {{
  background: {GREY_BG}; border-top: 1px solid {GREY_BORDER}; margin: 3rem -2.5rem 0; padding: 2rem 2.5rem 2.5rem;
  font-size: 1.05rem; line-height: 1.5; color: {TEXT};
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

/* Start button: a page link inside st.container(key="start"), or any key that begins with "start".
   Never write an angle bracket in this CSS: Streamlit's HTML sanitiser drops the whole style block. */
[class*="st-key-start"] [data-testid="stPageLink"] a {{
  display: inline-flex; background: {GREEN}; box-shadow: 0 2px 0 #002d18; padding: .6rem 1.2rem; border-radius: 0;
  text-decoration: none !important;
}}
[class*="st-key-start"] [data-testid="stPageLink"] a span, [class*="st-key-start"] [data-testid="stPageLink"] a p {{
  color: #fff !important; font-size: 1.3rem !important; font-weight: 700; text-decoration: none !important;
}}
[class*="st-key-start"] [data-testid="stPageLink"] a:hover {{ background: #005a30 !important; }}

/* ---- landing page: "choose your section" boxes and the three marked sections ---- */
/* Each section has its own colour: patients blue, GPs purple, open statistics black. */
.door-patient, .zone-patient, .st-key-zone_patients {{ --zone: {BLUE}; }}
.door-gp, .zone-gp, .st-key-zone_gps {{ --zone: {PURPLE}; }}
.door-stats, .zone-stats, .st-key-zone_stats {{ --zone: {TEXT}; }}
.doors {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 1.25rem; margin: .5rem 0 1rem; }}
.doors a.door {{
  display: flex; flex-direction: column; gap: .55rem; padding: 1.1rem 1.25rem 1.3rem; background: #fff;
  border: 2px solid {GREY_BORDER}; border-top: 10px solid var(--zone); color: {TEXT} !important; text-decoration: none !important;
}}
.doors a.door:hover {{ border-color: var(--zone); background: {GREY_BG}; }}
.door-tag {{ font-size: .95rem; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: var(--zone); }}
.door-title {{ font-size: 1.5rem; font-weight: 700; line-height: 1.2; }}
.door-text {{ font-size: 1.08rem; line-height: 1.45; }}
.door-go {{ margin-top: auto; padding-top: .35rem; font-size: 1.15rem; font-weight: 700; color: {BLUE}; text-decoration: underline; }}
.doors a.door:focus .door-go, .doors a.door:focus .door-tag {{ color: {TEXT}; }}

.zone-banner {{ background: var(--zone); color: #fff; margin: 2.5rem 0 0; padding: 1.25rem 1.5rem 1.4rem; scroll-margin-top: 5.5rem; }}
.zone-banner h2 {{ color: #fff !important; margin: .5rem 0 .35rem; padding: 0; }}
.zone-banner p {{ color: #fff; font-size: 1.2rem; line-height: 1.4; margin: 0; max-width: 54rem; }}
.zone-tag {{
  display: inline-block; background: #fff; color: var(--zone); font-weight: 700; font-size: .95rem;
  text-transform: uppercase; letter-spacing: .05em; padding: .2rem .55rem;
}}
.st-key-zone_patients, .st-key-zone_gps, .st-key-zone_stats {{ border-left: 10px solid var(--zone); padding: 1.25rem 0 1.75rem 1.5rem; }}
.task-need {{ display: inline-block; background: var(--zone, {BLUE}); color: #fff; font-weight: 700; font-size: 1rem; padding: .15rem .55rem; }}
.st-key-task_symptoms, .st-key-task_waiting {{ background: {GREY_BG}; border-top: 5px solid {BLUE}; padding: 1rem 1.25rem 1.25rem; height: 100%; }}
.st-key-zone_gps [class*="st-key-card"], .st-key-zone_gps [data-testid="stMetric"] {{ border-top-color: {PURPLE}; }}
.stDownloadButton button {{ min-height: 3rem; border-radius: 0 !important; }}
.stDownloadButton button p {{ font-size: 1.15rem !important; font-weight: 700; }}
.st-key-zone_gps [class*="st-key-card"] .task-need {{ margin-bottom: .25rem; }}
[class*="st-key-card"] [data-testid="stPageLink"] a, [class*="st-key-card"] [data-testid="stPageLink"] a * {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important; max-width: 100%;
}}
.st-key-never_box {{ border: 3px solid {TEXT}; padding: .75rem 1.25rem 1rem; }}
.st-key-help_box {{ border-left: 10px solid #d4351c; background: #fdf4f2; padding: .75rem 1.25rem; margin: .5rem 0; }}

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
[data-testid="stMetricValue"] {{ font-weight: 700; color: {TEXT}; font-size: 1.6rem !important; line-height: 1.2; }}
[data-testid="stMetricLabel"] p {{ font-size: 1rem !important; color: #505a5f; }}
.stTabs [data-baseweb="tab"] {{ font-size: 1.05rem; }}
.stTabs [aria-selected="true"] {{ font-weight: 700; }}
[data-testid="stExpander"] details {{ border-radius: 0 !important; }}
[data-testid="stExpander"] summary p {{ color: {BLUE}; text-decoration: underline; }}
[data-testid="stForm"] {{ border-radius: 0 !important; border: 1px solid {GREY_BORDER} !important; }}
hr {{ border-color: {GREY_BORDER} !important; }}

/* ======================================================================
   Big and clear: large text, large touch targets (at least 48px tall),
   strong borders and obvious selected states. The theme already sets an
   18px base font (.streamlit/config.toml: baseFontSize).
   ====================================================================== */

/* Question and field labels: bold and large */
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] {{
  font-size: 1.15rem !important; font-weight: 700 !important; color: {TEXT} !important; line-height: 1.35;
}}
[data-testid="stForm"] .stMarkdown p strong {{ font-size: 1.25rem; }}
[data-testid="stForm"] [data-testid="stRadio"] {{ padding: .5rem 0 1rem; border-bottom: 1px solid #e5e5e5; }}

/* Radio options: each answer is a large, bordered, clickable tile */
[data-testid="stRadioGroup"] {{ gap: .6rem !important; flex-wrap: wrap; }}
[data-testid="stRadioOption"] {{
  border: 2px solid {GREY_BORDER}; background: #fff; padding: .55rem 1rem .55rem .7rem !important;
  min-height: 3rem; align-items: center; cursor: pointer; margin: 0 !important;
}}
[data-testid="stRadioOption"]:hover {{ border-color: {TEXT}; }}
[data-testid="stRadioOption"][data-selected="true"] {{
  border: 3px solid {BLUE}; background: #eef4fa; padding: calc(.55rem - 1px) calc(1rem - 1px) calc(.55rem - 1px) calc(.7rem - 1px) !important;
}}
[data-testid="stRadioOption"][data-selected="true"] p {{ font-weight: 700; }}
[data-testid="stRadioOption"] p {{ font-size: 1.1rem !important; color: {TEXT} !important; }}
[data-testid="stRadioOption"] > div > div:not([data-testid]) {{ transform: scale(1.45); margin-right: .55rem; }}
[data-testid="stRadioOption"]:has(input:focus-visible) {{ outline: 3px solid {YELLOW_FOCUS}; outline-offset: 0; box-shadow: 0 0 0 6px {TEXT}; }}

/* Drop-downs, text boxes and the SMS reply box */
[data-testid="stSelectbox"] [role="group"], [data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stNumberInput"] [data-baseweb="input"], [data-testid="stChatInput"] > div {{
  border: 2px solid {TEXT} !important; border-radius: 0 !important; min-height: 3rem; background: #fff !important;
}}
[data-testid="stSelectbox"] input, [data-testid="stTextInput"] input, [data-testid="stChatInput"] textarea {{
  font-size: 1.1rem !important; color: {TEXT} !important;
}}
[data-testid="stSelectbox"] [role="group"]:focus-within, [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stChatInput"] > div:focus-within {{
  outline: 3px solid {YELLOW_FOCUS} !important; box-shadow: inset 0 0 0 2px {TEXT} !important;
}}
[role="listbox"] [role="option"] {{ font-size: 1.1rem !important; min-height: 2.75rem; }}

/* Buttons: tall and easy to hit */
.stButton button, .stFormSubmitButton button {{ min-height: 3rem; font-weight: 700 !important; font-size: 1.15rem !important; }}
.stButton button p, .stFormSubmitButton button p {{ font-size: 1.15rem !important; font-weight: 700; }}

/* Sliders */
[data-testid="stSlider"] [role="slider"] {{ width: 1.6rem !important; height: 1.6rem !important; }}
[data-testid="stSliderTickBar"], [data-testid="stSliderThumbValue"] {{ font-size: 1rem !important; }}

/* Tabs: large labels and a thick underline on the open tab */
[data-testid="stTab"] {{ padding: .7rem 1.1rem !important; min-height: 3rem; }}
[data-testid="stTab"] p {{ font-size: 1.15rem !important; color: {BLUE}; text-decoration: underline; }}
[data-testid="stTab"][aria-selected="true"] {{ background: #fff; border: 1px solid {GREY_BORDER}; border-bottom: 0; box-shadow: inset 0 5px 0 {BLUE}; }}
[data-testid="stTab"][aria-selected="true"] p {{ color: {TEXT}; font-weight: 700; text-decoration: none; }}

/* Expanders ("show more" sections) */
[data-testid="stExpander"] summary {{ min-height: 3rem; padding: .6rem .9rem !important; }}
[data-testid="stExpander"] summary p {{ font-size: 1.1rem !important; }}

/* Notices, metrics, captions */
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] li {{ font-size: 1.1rem !important; line-height: 1.45; }}
[data-testid="stMetricLabel"] p {{ font-size: 1.05rem !important; color: {TEXT} !important; font-weight: 700; }}
[data-testid="stCaptionContainer"] p {{ font-size: 1.05rem !important; }}
[data-testid="stMetric"] *, [data-testid="stMetric"] .stMarkdownEllipsis {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important;
}}
/* Plain tables (st.table): large text, clear rows */
[data-testid="stTable"] table {{ border-collapse: collapse; width: 100%; }}
[data-testid="stTable"] th, [data-testid="stTable"] td {{
  font-size: 1.05rem !important; padding: .5rem .6rem !important; border-bottom: 1px solid {GREY_BORDER} !important; color: {TEXT};
}}
[data-testid="stTable"] th {{ font-weight: 700 !important; }}

/* Sidebar menu: large links with plenty of space between them */
[data-testid="stSidebarNav"] a {{ min-height: 3rem; padding: .55rem .9rem !important; margin-bottom: .25rem; }}
[data-testid="stSidebarNav"] a p, [data-testid="stSidebarNav"] a span {{ font-size: 1.15rem !important; }}
[data-testid="stSidebarNav"] a:not([aria-current="page"]) p {{ color: {BLUE} !important; text-decoration: underline; }}
[data-testid="stSidebarNav"] a[aria-current="page"] p {{ color: {TEXT} !important; font-weight: 700; }}

/* Top navigation bar (st.navigation position="top"): large white links on the dark header */
[data-testid="stHeader"] [data-testid="stTopNav"] {{ align-items: center; gap: .25rem; }}
[data-testid="stHeader"] [data-testid="stTopNavLink"], [data-testid="stHeader"] [data-testid="stTopNavSection"] {{
  min-height: 3rem; padding: .5rem 1rem !important; border-radius: 0 !important; background: transparent !important;
  border-bottom: 4px solid transparent; display: flex; align-items: center;
}}
[data-testid="stHeader"] [data-testid="stTopNavLink"] p, [data-testid="stHeader"] [data-testid="stTopNavSection"] p,
[data-testid="stHeader"] [data-testid="stTopNavLink"] span {{
  color: #fff !important; font-size: 1.15rem !important; font-weight: 700; text-decoration: none;
}}
[data-testid="stHeader"] [data-testid="stTopNavSection"] [data-testid="stIconMaterial"] {{ color: #fff !important; font-size: 1.5rem !important; }}
[data-testid="stHeader"] [data-testid="stTopNavLink"][aria-current="page"] {{ border-bottom-color: #fff; }}
[data-testid="stHeader"] [data-testid="stTopNavLink"]:hover, [data-testid="stHeader"] [data-testid="stTopNavSection"]:hover {{
  background: rgba(255, 255, 255, .14) !important;
}}
[data-testid="stHeader"] [data-testid="stTopNavLink"]:hover *, [data-testid="stHeader"] [data-testid="stTopNavSection"]:hover * {{ text-decoration: underline; }}
/* The drop-down lists that open from "For patients" / "For GPs" */
[data-testid="stTopNavPopover"] {{ border-radius: 0 !important; border: 2px solid {TEXT}; padding: .25rem 0; }}
[data-testid="stTopNavDropdownLink"] {{ min-height: 3rem; padding: .5rem 1.1rem !important; border-radius: 0 !important; display: flex; align-items: center; }}
[data-testid="stTopNavDropdownLink"] p {{ font-size: 1.15rem !important; color: {BLUE} !important; text-decoration: underline; }}
[data-testid="stTopNavDropdownLink"][aria-current="page"] {{ border-left: 5px solid {BLUE}; }}
[data-testid="stTopNavDropdownLink"][aria-current="page"] p {{ color: {TEXT} !important; font-weight: 700; text-decoration: none; }}

/* SMS conversation bubbles */
[data-testid="stChatMessage"] p {{ font-size: 1.1rem !important; line-height: 1.45; }}

/* Small screens: keep the page edges and header tidy */
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"], .block-container {{ padding: 4.25rem 1rem 0 !important; }}
  .gov-header, .gov-phase, .gov-footer {{ margin-left: -1rem; margin-right: -1rem; padding-left: 1rem; padding-right: 1rem; }}
  .gov-phase {{ flex-direction: column; gap: .4rem; }}
  h1 {{ font-size: 2rem !important; }}
  [data-testid="stTab"] {{ padding: .6rem .7rem !important; }}
  [data-testid="stTab"] p {{ font-size: 1rem !important; }}
  .gov-header .mark {{ width: 36px; height: 36px; }}
  .st-key-zone_patients, .st-key-zone_gps, .st-key-zone_stats {{ border-left-width: 6px; padding-left: .75rem; }}
  .zone-banner {{ padding: 1rem; }}
}}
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
  <span>This is a student hackathon prototype, <strong>not an official government or Health and Social Care (HSC)
  service</strong>. All data is synthetic. Do not enter real personal or medical details.</span>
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
      <h2>Get help now</h2>
      <p><strong>In an emergency, call 999.</strong></p>
      <p>If you need medical help that can't wait, contact your GP practice. When it is closed, contact your
      GP out-of-hours service.</p>
      <p>Feeling in distress or despair? Call Lifeline free on <strong>0808 808 8000</strong>, or Samaritans on
      <strong>116 123</strong>, any time.</p>
    </div>
    <div>
      <h2>About this prototype</h2>
      <p>{SERVICE_NAME} shows how patients could check their symptoms and tell the health service how they are
      while they wait for treatment, and how a GP practice could triage what comes in, using simple rules anyone
      can read.</p>
      <p><strong>For clinicians:</strong> scores, flags and possible conditions support clinical judgement. They do
      not replace it, and they are not a diagnosis. A flag never changes anyone's place on a waiting list.</p>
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
