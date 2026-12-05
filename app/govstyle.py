"""UK public-service look for the Streamlit pages: header, navigation, phase banner, footer and CSS.

Every size, colour and spacing value below was measured from the GOV.UK
Design System examples (design-system.service.gov.uk, 2025 refresh), at
desktop width and at 375px for mobile, and matched element by element.
The Design System's code is MIT licensed and its patterns are published for
public services to reuse.

What is deliberately NOT copied, because it is reserved for real government
services: the crown logo, the "GOV.UK" name and the GDS Transport typeface
(Arial is used, which is GOV.UK's own fallback). Every page also says
clearly that this is a prototype and not an official service.

common.page_header() calls header(); each page calls common.page_footer()
at the end, which calls footer().
"""

from __future__ import annotations

import streamlit as st

SERVICE_NAME = "WaitWatch NI"
SOURCE_URL = "https://github.com/luke-zhang-cs-py/WaitWatch-NI"

# GOV.UK Design System colours (2025 refresh), as measured
TEXT = "#0b0c0c"
SECONDARY_TEXT = "#484949"
BRAND = "#1d70b8"  # header bar, footer top border
LINK = "#1a65a6"
LINK_HOVER = "#0f385c"
FOCUS = "#ffdd00"
BORDER = "#cecece"
LIGHT_BLUE = "#f4f8fb"  # service navigation and footer background
NAV_BORDER = "#8eb8dc"
GREEN = "#0f7a52"
ERROR = "#ca3535"

# A simple white "WW" mark for the header (no crown or government logo)
_MARK = (
    "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='32' height='32'%3E"
    "%3Crect x='1.5' y='1.5' width='29' height='29' fill='none' stroke='white' stroke-width='3'/%3E"
    "%3Ctext x='16' y='21' font-family='Arial' font-weight='700' font-size='12' fill='white' "
    "text-anchor='middle'%3EWW%3C/text%3E%3C/svg%3E\")"
)

# Content is 960px wide with 30px gutters (15px on mobile), like govuk-width-container.
_GUTTER = "max(30px, calc((100% - 960px) / 2))"

CSS = """
<style>
/* =====================================================================
   Base: GOV.UK type is 19px/25px on desktop and mobile (new type scale)
   ===================================================================== */
html, body, .stApp *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {
  font-family: Arial, sans-serif !important;  /* GOV.UK's fallback for GDS Transport */
}
.stApp { color: #0b0c0c; background: #ffffff; }
.stMarkdown p, .stMarkdown li { font-size: 19px !important; line-height: 25px !important; color: #0b0c0c; }
.stMarkdown p { margin: 0 0 20px; }
.stMarkdown ul, .stMarkdown ol { padding-left: 20px; margin: 0 0 20px; }
.stMarkdown li { margin-bottom: 5px; }
.stMarkdown strong, .stMarkdown b { font-weight: 700; }

/* Headings: govuk-heading-xl / l / m / s */
h1, h2, h3, h4 { font-weight: 700 !important; color: #0b0c0c !important; letter-spacing: 0 !important; scroll-margin-top: 130px; }
h1 { font-size: 48px !important; line-height: 50px !important; padding: 0 0 30px !important; margin: 0 !important; }
h2 { font-size: 36px !important; line-height: 40px !important; padding: 10px 0 0 !important; margin: 0 !important; }
h3 { font-size: 24px !important; line-height: 30px !important; padding: 5px 0 0 !important; margin: 0 !important; }
h4 { font-size: 19px !important; line-height: 25px !important; padding: 0 !important; margin: 0 !important; }
[data-testid="stHeaderActionElements"] { display: none !important; }  /* no anchor-link icons on headings */
.gov-lead { font-size: 24px !important; line-height: 30px !important; color: #0b0c0c; margin: 0 0 10px; max-width: 640px; }

/* Links: govuk-link */
a { color: #1a65a6 !important; text-decoration: underline !important; text-decoration-thickness: max(1px, .0625rem) !important;
    text-underline-offset: .1578em !important; }
.stMarkdown a:visited { color: #54319f !important; }
a:hover { color: #0f385c !important; text-decoration-thickness: max(3px, .1875rem, .12em) !important; }
a:focus, a:focus-visible {
  outline: 3px solid transparent !important; color: #0b0c0c !important; background-color: #ffdd00 !important;
  box-shadow: 0 -2px #ffdd00, 0 4px #0b0c0c !important; text-decoration: none !important;
}

/* Hint text (st.caption): govuk-hint */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
  color: #484949 !important; font-size: 19px !important; line-height: 25px !important; opacity: 1 !important;  /* Streamlit fades captions to 60% */
}

/* Section break (st.divider): govuk-section-break--l */
hr { border: 0 !important; border-bottom: 1px solid #cecece !important; margin: 30px 0 !important; background: none !important; }

/* =====================================================================
   Page layout: govuk-width-container (960px) and govuk-main-wrapper
   ===================================================================== */
[data-testid="stMain"] { overflow-x: hidden; scrollbar-gutter: stable both-edges; }  /* edge-to-edge footer; content centred like the header */
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 1020px !important; padding: 120px 30px 0 !important;  /* 120px = header + navigation */
}
[data-testid="stDecoration"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"], #MainMenu,
footer:not(.gov-footer), [data-testid="stStatusWidget"] {
  display: none !important;
}

/* =====================================================================
   Header (govuk-header: 60px blue bar) + service navigation (59px light bar)
   Both live in Streamlit's header, which also holds the page links.
   ===================================================================== */
[data-testid="stHeader"] {
  height: 120px !important; background: #f4f8fb !important; border-bottom: 1px solid #8eb8dc !important;
  box-shadow: none !important; z-index: 999990;
}
[data-testid="stHeader"]::before {
  content: "WaitWatch NI"; position: absolute; top: 0; left: 0; right: 0; height: 60px; box-sizing: border-box;
  background: #1d70b8 __MARK__ no-repeat; background-position: max(30px, calc(50% - 464px)) 14px;  /* 32px mark at the content edge */
  padding: 16px 0 0 calc(__GUTTER__ + 42px); color: #ffffff; font: 700 24px/28px Arial, sans-serif;
}
[data-testid="stToolbar"] {
  position: absolute !important; top: 60px; left: 0; right: 0; height: 59px; padding: 0 __GUTTER__ !important;
  display: flex; align-items: stretch; background: transparent !important;
}
/* stTopNav in Streamlit 1.68; the in-browser build's older Streamlit only has the .rc-overflow strip */
[data-testid="stTopNav"], [data-testid="stToolbar"] .rc-overflow {
  align-items: stretch !important; gap: 0 !important; height: 59px; margin: 0 !important; padding: 0 !important; flex: 1 1 auto !important;
}
[data-testid="stToolbar"] .rc-overflow > div, [data-testid="stToolbar"] .rc-overflow > div > div { margin: 0 !important; padding: 0 !important; }
/* The older build keeps a 200px slot for the (hidden) toolbar menu, which squeezes the links */
[data-testid="stToolbar"] > div > div:has([data-testid="stMainMenu"]), [data-testid="stToolbar"] > div > div:has([data-testid="stToolbarActions"]) { display: none !important; }
/* Navigation links are never underlined until hovered, as in govuk-service-navigation */
[data-testid="stHeader"] a, [data-testid="stSidebar"] a, [data-testid="stTopNavPopover"] a { text-decoration: none !important; }
[data-testid="stTopNav"] > div, [data-testid="stTopNav"] > div > div { margin: 0 !important; padding: 0 !important; }
/* govuk-service-navigation__item / __link */
[data-testid="stHeader"] [data-testid="stTopNavLink"], [data-testid="stHeader"] [data-testid="stTopNavSection"] {
  height: 59px; box-sizing: border-box; padding: 15px 0 !important; margin: 0 30px 0 0 !important; border-radius: 0 !important;
  background: transparent !important; border: 0 !important; border-bottom: 5px solid transparent !important;
  display: flex; align-items: flex-start; gap: 4px; min-height: 0 !important;
}
[data-testid="stHeader"] [data-testid="stTopNavLink"] p, [data-testid="stHeader"] [data-testid="stTopNavSection"] p,
[data-testid="stHeader"] [data-testid="stTopNavSection"] > span {
  color: #1a65a6 !important; font-size: 19px !important; line-height: 29px !important; font-weight: 400 !important;
  text-decoration: none;
}
[data-testid="stHeader"] [data-testid="stTopNavLink"]:hover p, [data-testid="stHeader"] [data-testid="stTopNavSection"]:hover p,
[data-testid="stHeader"] [data-testid="stTopNavSection"]:hover > span {
  color: #0f385c !important; text-decoration: underline; text-decoration-thickness: 3px; text-underline-offset: .1578em;
}
[data-testid="stHeader"] [data-testid="stTopNavLink"][aria-current="page"] { border-bottom-color: #1a65a6 !important; padding-bottom: 10px !important; }
[data-testid="stHeader"] [data-testid="stTopNavLink"][aria-current="page"] p { font-weight: 700 !important; }
/* GOV.UK navigation has no icons: hide each page's emoji and the box around it */
[data-testid="stTopNavLink"] > span:has([data-testid="stIconEmoji"]), [data-testid="stTopNavDropdownLink"] > span:has([data-testid="stIconEmoji"]),
[data-testid="stPageLink"] a > span:has([data-testid="stIconEmoji"]) { display: none !important; }
[data-testid="stHeader"] [data-testid="stTopNavSection"] [data-testid="stIconMaterial"] { color: #1a65a6 !important; font-size: 24px !important; line-height: 29px; }
[data-testid="stHeader"] [data-testid="stTopNavLink"]:focus-visible, [data-testid="stHeader"] [data-testid="stTopNavSection"]:focus-visible {
  outline: 3px solid transparent !important; background: #ffdd00 !important; box-shadow: 0 -2px #ffdd00, 0 4px #0b0c0c !important;
}
/* The list that opens from "For GPs" */
[data-testid="stTopNavPopover"] { border-radius: 0 !important; border: 1px solid #cecece !important; box-shadow: none !important; padding: 5px 0 !important; }
[data-testid="stTopNavDropdownLink"] { min-height: 44px; padding: 10px 15px !important; border-radius: 0 !important; display: flex; align-items: center; }
[data-testid="stTopNavDropdownLink"] [data-testid="stIconEmoji"] { display: none !important; }
[data-testid="stTopNavDropdownLink"] p { font-size: 19px !important; line-height: 25px !important; color: #1a65a6 !important; text-decoration: underline; }
[data-testid="stTopNavDropdownLink"]:hover p { color: #0f385c !important; text-decoration-thickness: 3px; }
[data-testid="stTopNavDropdownLink"][aria-current="page"] { border-left: 5px solid #1a65a6; padding-left: 10px !important; }
[data-testid="stTopNavDropdownLink"][aria-current="page"] p { color: #0b0c0c !important; font-weight: 700; text-decoration: none; }

/* On phones Streamlit swaps the links for a button that opens them in a sidebar:
   styled as govuk-service-navigation__toggle ("Menu", bold link colour) */
[data-testid="stExpandSidebarButton"] {
  background: transparent !important; border: 0 !important; padding: 0 !important; margin: 17px 0 0 !important; height: 25px; width: auto !important;
  display: inline-flex !important; align-items: center; gap: 5px;
}
[data-testid="stExpandSidebarButton"] > * { display: none !important; }
[data-testid="stToolbar"] div:has(> [data-testid="stExpandSidebarButton"]) { margin-left: 0 !important; padding-left: 0 !important; }
[data-testid="stExpandSidebarButton"]::before { content: "Menu"; color: #1a65a6; font: 700 19px/25px Arial, sans-serif; }
[data-testid="stExpandSidebarButton"]::after {
  content: ""; width: 0; height: 0; border-style: solid; border-width: 7px 5px 0; border-color: #1a65a6 transparent transparent; margin-top: 2px;
}
[data-testid="stExpandSidebarButton"]:focus-visible { outline: 3px solid transparent !important; background: #ffdd00 !important; box-shadow: 0 -2px #ffdd00, 0 4px #0b0c0c !important; }
/* The page list in that sidebar: govuk-service-navigation__list on mobile */
[data-testid="stSidebar"] { background: #ffffff !important; border-right: 1px solid #cecece; }
[data-testid="stSidebarNav"] { padding-top: 10px; }
[data-testid="stSidebarNavSeparator"] { display: none; }
[data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] * { font-size: 16px !important; line-height: 20px !important; color: #484949 !important;
  font-weight: 700 !important; text-transform: none !important; letter-spacing: 0 !important; margin-top: 15px; }
[data-testid="stSidebarNavLink"] { border-radius: 0 !important; padding: 10px 0 10px 15px !important; margin: 0 !important; min-height: 44px; background: transparent !important;
  border-left: 5px solid transparent; }
[data-testid="stSidebarNavLink"] > span:has([data-testid="stIconEmoji"]) { display: none !important; }
[data-testid="stSidebarNavLink"] p, [data-testid="stSidebarNavLink"] span { font-size: 19px !important; line-height: 25px !important; color: #1a65a6 !important; }
[data-testid="stSidebarNavLink"]:hover p { color: #0f385c !important; text-decoration: underline; text-decoration-thickness: 3px; }
[data-testid="stSidebarNavLink"][aria-current="page"] { border-left-color: #1a65a6; }
[data-testid="stSidebarNavLink"][aria-current="page"] p, [data-testid="stSidebarNavLink"][aria-current="page"] span { font-weight: 700 !important; }

/* Phase banner: govuk-phase-banner + govuk-tag (blue) */
.gov-phase { padding: 10px 0; border-bottom: 1px solid #cecece; margin: 0 0 21px; font-size: 16px; line-height: 20px; color: #0b0c0c; display: flex; align-items: baseline; }
.gov-phase .gov-tag { margin: -2px 10px -3px 0; flex: 0 0 auto; }

/* Tags: govuk-tag and its colours */
.gov-tag { display: inline-block; font-size: 16px; line-height: 20px; font-weight: 400; padding: 2px 8px 3px; max-width: 160px;
  color: #0f385c; background: #d2e2f1; overflow-wrap: break-word; }
.gov-tag--green { color: #083d29; background: #cfe4dc; }
.gov-tag--blue { color: #0f385c; background: #d2e2f1; }
.gov-tag--orange { color: #7a3c1c; background: #fde4d7; }
.gov-tag--red { color: #651b1b; background: #f4d7d7; }
.gov-tag--grey { color: #0b0c0c; background: #cecece; }

/* =====================================================================
   Footer: govuk-footer (light blue, 10px brand-blue top border)
   ===================================================================== */
.gov-footer {
  margin: 50px calc(50% - 50vw) 0; background: #f4f8fb; border-top: 10px solid #1d70b8; padding: 40px 0 25px;
  font-size: 19px; line-height: 25px; color: #0b0c0c;
}
.gov-footer .inner { max-width: 1020px; box-sizing: border-box; margin: 0 auto; padding: 0 30px; }
.gov-footer .cols { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 30px; }
.gov-footer h2 { font-size: 24px !important; line-height: 30px !important; padding: 0 0 20px !important; margin: 0 0 30px !important;
  border-bottom: 1px solid #8eb8dc; }
.gov-footer p { margin: 0 0 15px; }
.gov-footer ul { list-style: none; padding: 0; margin: 0; }
.gov-footer li { margin: 0 0 15px; }
.gov-footer .break { border-bottom: 1px solid #8eb8dc; margin: 15px 0 25px; }
.gov-footer .meta { font-size: 19px; }

/* =====================================================================
   Form controls
   ===================================================================== */
/* Labels: govuk-label--s (19px bold) */
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p {
  font-size: 19px !important; line-height: 25px !important; font-weight: 700 !important; color: #0b0c0c !important;
}
[data-testid="stWidgetLabel"] { margin-bottom: 5px !important; }

/* Text, number and select inputs: govuk-input / govuk-select (40px, 2px black border) */
[data-testid="stSelectbox"] [role="group"], [data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stNumberInputContainer"], [data-testid="stNumberInput"] [data-baseweb="input"] {
  border: 2px solid #0b0c0c !important; border-radius: 0 !important; min-height: 40px; background: #ffffff !important;
}
[data-testid="stSelectbox"] input, [data-testid="stTextInput"] input, [data-testid="stNumberInput"] input {
  font-size: 19px !important; line-height: 25px !important; color: #0b0c0c !important; padding: 5px !important;
}
[data-testid="stSelectbox"] [role="group"]:focus-within, [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stNumberInputContainer"]:focus-within {
  outline: 3px solid #ffdd00 !important; outline-offset: 0; box-shadow: inset 0 0 0 2px #0b0c0c !important;
}
[data-testid="stNumberInput"] button { border-radius: 0 !important; }
[role="listbox"] { border-radius: 0 !important; }
[role="listbox"] [role="option"] { font-size: 19px !important; line-height: 25px !important; min-height: 44px; }

/* Radios: govuk-radios (40px circle, 2px black border, 20px black dot, 19px label) */
[data-testid="stRadioGroup"] { gap: 0 !important; }
[data-testid="stRadioGroup"][aria-orientation="horizontal"] { flex-wrap: wrap; }
[data-testid="stRadioOption"] { min-height: 44px; margin: 0 20px 10px 0 !important; padding: 0 !important; align-items: center; }
[data-testid="stRadioGroup"][aria-orientation="vertical"] [data-testid="stRadioOption"] { margin-right: 0 !important; }
[data-testid="stRadioOption"] > div > div:not([data-testid]) {
  width: 40px !important; height: 40px !important; box-sizing: border-box; margin: 2px 0 2px 2px !important;
  border: 2px solid #0b0c0c !important; background: #ffffff !important; border-radius: 50% !important;
  display: grid !important; place-items: center; flex: 0 0 auto;
}
[data-testid="stRadioOption"] > div > div:not([data-testid]) > div { width: 0 !important; height: 0 !important; background: #0b0c0c !important; }
[data-testid="stRadioOption"][data-selected="true"] > div > div:not([data-testid]) > div { width: 20px !important; height: 20px !important; }
[data-testid="stRadioOption"]:has(input:focus-visible) > div > div:not([data-testid]) { border-width: 4px !important; box-shadow: 0 0 0 4px #ffdd00; }
[data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] { padding: 7px 15px !important; }
[data-testid="stRadioOption"] p { font-size: 19px !important; line-height: 25px !important; color: #0b0c0c !important; font-weight: 400 !important; }

/* Toggle and slider labels */
[data-testid="stCheckbox"] p, [data-testid="stToggle"] p { font-size: 19px !important; line-height: 25px !important; }
[data-testid="stSliderTickBar"], [data-testid="stSliderThumbValue"], [data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"] {
  font-size: 16px !important; color: #0b0c0c !important;
}

/* =====================================================================
   Buttons: govuk-button (green) and govuk-button--secondary
   ===================================================================== */
.stButton button, .stFormSubmitButton button, .stDownloadButton button {
  border-radius: 0 !important; border: 2px solid transparent !important; padding: 8px 10px 7px !important;
  min-height: 0 !important; height: auto; font-size: 19px !important; line-height: 19px !important; font-weight: 400 !important;
}
.stButton button p, .stFormSubmitButton button p, .stDownloadButton button p {
  font-size: 19px !important; line-height: 19px !important; font-weight: 400 !important; color: inherit !important;
}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
  background: #0f7a52 !important; color: #ffffff !important; box-shadow: 0 2px 0 #083d29 !important;
}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover { background: #0c6242 !important; }
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"] {
  background: #f3f3f3 !important; color: #0b0c0c !important; box-shadow: 0 2px 0 #858686 !important;
}
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover { background: #dbdbdb !important; }
.stButton button:active, .stDownloadButton button:active { top: 2px; box-shadow: none !important; }
.stButton button:focus-visible, .stFormSubmitButton button:focus-visible, .stDownloadButton button:focus-visible {
  outline: 3px solid transparent !important; background: #ffdd00 !important; color: #0b0c0c !important;
  box-shadow: 0 2px 0 #0b0c0c !important; border-color: #ffdd00 !important;
}

/* Start button: a page link inside st.container(key="start"), govuk-button--start */
.st-key-start [data-testid="stPageLink"] a {
  display: inline-flex !important; align-items: center; background: #0f7a52 !important; box-shadow: 0 2px 0 #083d29;
  padding: 8px 10px 7px !important; border: 2px solid transparent; border-radius: 0 !important; text-decoration: none !important;
}
.st-key-start [data-testid="stPageLink"] a p, .st-key-start [data-testid="stPageLink"] a span {
  color: #ffffff !important; font-size: 24px !important; line-height: 24px !important; font-weight: 700 !important; text-decoration: none !important;
}
.st-key-start [data-testid="stPageLink"] a:hover { background: #0c6242 !important; }

/* Link lists on the overview: page links inside st.container(key="card_..."), like a GOV.UK topic list */
[class*="st-key-card"] { border-top: 1px solid #cecece; padding: 15px 0 5px; }
[class*="st-key-card"] [data-testid="stPageLink"] a { padding: 0 !important; background: transparent !important; }
[class*="st-key-card"] [data-testid="stPageLink"] p, [class*="st-key-card"] [data-testid="stPageLink"] span {
  color: #1a65a6 !important; font-size: 19px !important; line-height: 25px !important; font-weight: 700 !important; text-decoration: underline;
}
[class*="st-key-card"] [data-testid="stPageLink"] a:hover p { color: #0f385c !important; text-decoration-thickness: 3px; }
[data-testid="stPageLink"] [data-testid="stIconEmoji"] { display: none !important; }

/* =====================================================================
   Notices
   st.info    -> govuk-inset-text (10px grey left border)
   st.success -> govuk-notification-banner--success (5px green border)
   st.warning -> govuk-warning-text (bold, black "!" circle)
   st.error   -> govuk-error-summary (5px red border)
   ===================================================================== */
[data-testid="stAlertContainer"] { border-radius: 0 !important; background: #ffffff !important; color: #0b0c0c !important; padding: 0 !important; }
[data-testid="stAlertContainer"] [data-testid="stIconEmoji"], [data-testid="stAlertContainer"] [data-testid="stIconMaterial"],
[data-testid="stAlertDynamicIcon"] { display: none !important; }
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] li { font-size: 19px !important; line-height: 25px !important; color: #0b0c0c !important; }
[data-testid="stAlertContainer"] p:last-child { margin-bottom: 0; }
[data-testid="stAlertContentInfo"] { padding: 15px !important; border-left: 10px solid #cecece; margin: 10px 0; }
[data-testid="stAlertContentSuccess"] { padding: 20px !important; border: 5px solid #0f7a52; }
[data-testid="stAlertContentError"] { padding: 20px !important; border: 5px solid #ca3535; }
[data-testid="stAlertContentWarning"] { padding: 10px 0 10px 45px !important; position: relative; }
[data-testid="stAlertContentWarning"] p { font-weight: 700; }
[data-testid="stAlertContentWarning"]::before {
  content: "!"; position: absolute; left: 0; top: 5px; width: 35px; height: 35px; box-sizing: border-box; border: 3px solid #0b0c0c;
  border-radius: 50%; background: #0b0c0c; color: #ffffff; font: 700 30px/29px Arial, sans-serif; text-align: center;
}
[data-testid="stAlertContentInfo"] > div, [data-testid="stAlertContentSuccess"] > div, [data-testid="stAlertContentError"] > div,
[data-testid="stAlertContentWarning"] > div { gap: 0 !important; }

/* Details (st.expander): govuk-details */
[data-testid="stExpander"] details { border: 0 !important; border-radius: 0 !important; background: transparent !important; }
[data-testid="stExpander"] summary { padding: 0 !important; min-height: 0; display: inline-flex; }
[data-testid="stExpander"] summary:hover { background: transparent !important; }
[data-testid="stExpander"] summary p { color: #1a65a6 !important; font-size: 19px !important; line-height: 25px !important;
  text-decoration: underline; text-underline-offset: .1578em; }
[data-testid="stExpander"] summary:hover p { color: #0f385c !important; text-decoration-thickness: 3px; }
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] { color: #1a65a6 !important; }
[data-testid="stExpanderDetails"] { border-left: 5px solid #cecece; padding: 15px 0 15px 20px !important; margin-top: 10px; }

/* Summary boxes (st.metric) */
[data-testid="stMetric"] { background: #f4f8fb; border-top: 5px solid #1d70b8; padding: 15px 20px !important; }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p { font-size: 19px !important; line-height: 25px !important; font-weight: 700 !important; color: #0b0c0c !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div { font-size: 36px !important; line-height: 40px !important; font-weight: 700 !important; color: #0b0c0c !important; }
[data-testid="stMetricDelta"], [data-testid="stMetricDelta"] div { font-size: 16px !important; line-height: 20px !important; }
[data-testid="stMetric"] *, [data-testid="stMetric"] .stMarkdownEllipsis { white-space: normal !important; overflow: visible !important; text-overflow: clip !important; word-break: normal !important; overflow-wrap: normal !important; }

/* Tables (st.table): govuk-table */
[data-testid="stTable"] { border: 0 !important; }
[data-testid="stTable"] table { border-collapse: collapse !important; width: 100%; border: 0 !important; }
[data-testid="stTable"] th, [data-testid="stTable"] td {
  font-size: 19px !important; line-height: 25px !important; padding: 10px 20px 10px 0 !important; text-align: left !important;
  border: 0 !important; border-bottom: 1px solid #cecece !important; background: transparent !important; color: #0b0c0c !important;
  vertical-align: top;
}
[data-testid="stTable"] th { font-weight: 700 !important; }
[data-testid="stTable"] td:last-child, [data-testid="stTable"] th:last-child { padding-right: 0 !important; }

/* Tabs (st.tabs): govuk-tabs */
[role="tablist"] { border-bottom: 1px solid #cecece; gap: 5px; }
[data-testid="stTab"] { background: #f3f3f3 !important; padding: 10px 20px !important; margin-bottom: 0; border-radius: 0 !important; }
[data-testid="stTab"] p { font-size: 19px !important; line-height: 25px !important; color: #1a65a6 !important; text-decoration: underline; }
[data-testid="stTab"][aria-selected="true"] { background: #ffffff !important; border: 1px solid #cecece; border-bottom: 0;
  padding: 14px 19px 16px !important; margin: -5px 0 -1px; }
[data-testid="stTab"][aria-selected="true"] p { color: #0b0c0c !important; text-decoration: none; }
[data-testid="stTabPanel"] { border: 1px solid #cecece; border-top: 0; padding: 30px 20px !important; }

/* Progress bar: brand blue on light blue */
[data-testid="stProgress"] [role="progressbar"] > div { border-radius: 0 !important; }

/* =====================================================================
   Mobile (below GOV.UK's 641px tablet breakpoint), as measured at 375px
   ===================================================================== */
@media (max-width: 640.98px) {
  [data-testid="stMainBlockContainer"], .block-container { padding: 120px 15px 0 !important; }
  [data-testid="stHeader"]::before { background-position: 15px 14px; padding-left: 57px; font-size: 21px; }
  [data-testid="stToolbar"] { padding: 0 15px !important; }
  [data-testid="stHeader"] [data-testid="stTopNavLink"], [data-testid="stHeader"] [data-testid="stTopNavSection"] { margin-right: 20px !important; }
  .gov-phase { margin-bottom: 1px; }
  .gov-phase .gov-tag { margin-right: 15px; }
  h1 { font-size: 32px !important; line-height: 35px !important; padding-bottom: 10px !important; }
  h2 { font-size: 27px !important; line-height: 30px !important; }
  h3 { font-size: 21px !important; line-height: 25px !important; }
  .gov-lead { font-size: 21px !important; line-height: 25px !important; }
  .stMarkdown p { margin-bottom: 15px; }
  hr { margin: 20px 0 !important; }
  [data-testid="stMetricValue"], [data-testid="stMetricValue"] div { font-size: 27px !important; line-height: 30px !important; }
  /* govuk-button is full width on mobile */
  [data-testid="stElementContainer"]:has(.stButton), [data-testid="stElementContainer"]:has(.stDownloadButton),
  .stButton, .stDownloadButton, .stButton button, .stDownloadButton button { width: 100% !important; max-width: 100% !important; }
  .st-key-start [data-testid="stPageLink"] a p, .st-key-start [data-testid="stPageLink"] a span { font-size: 21px !important; line-height: 21px !important; }
  [data-testid="stAlertContentSuccess"], [data-testid="stAlertContentError"] { padding: 15px !important; }
  [data-testid="stTabPanel"] { padding: 20px 15px !important; }
  [data-testid="stTable"] { overflow-x: auto; }
  [data-testid="stTable"] th, [data-testid="stTable"] td { padding-right: 10px !important; }
  [data-testid="stTable"] tbody th { min-width: 150px; }
  .gov-footer { padding: 25px 0 15px; margin-top: 30px; }
  .gov-footer .inner { padding: 0 15px; }
  .gov-footer .cols { grid-template-columns: 1fr; gap: 0; }
  .gov-footer h2 { font-size: 21px !important; line-height: 25px !important; padding-bottom: 10px !important; margin-bottom: 20px !important; }
  .gov-footer .cols > div { margin-bottom: 30px; }
}
</style>
""".replace("__MARK__", _MARK).replace("__GUTTER__", _GUTTER)


def tag(text: str, colour: str = "blue") -> str:
    """HTML for a GOV.UK-style tag (green, blue, orange, red or grey)."""
    return f'<strong class="gov-tag gov-tag--{colour}">{text}</strong>'


def header() -> None:
    """Inject the CSS and the prototype phase banner (the header bar itself is drawn by CSS)."""
    st.html(CSS)
    st.html(
        f"""
<div class="gov-phase">
  {tag("Prototype")}
  <span>This is a student hackathon prototype for GP practices, <strong>not an official government or Health and
  Social Care (HSC) service</strong>. All patient data is synthetic. Do not enter real patient details.</span>
</div>
"""
    )


def footer() -> None:
    """govuk-footer: clinical-safety notes, prototype notes and support links."""
    st.html(
        f"""
<footer class="gov-footer" role="contentinfo">
  <div class="inner">
    <div class="cols">
      <div>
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
        <ul>
          <li><a href="{SOURCE_URL}" target="_blank" rel="noopener">Source code on GitHub</a></li>
          <li><a href="{SOURCE_URL}/blob/main/docs/health_check.md" target="_blank" rel="noopener">How the health check works</a></li>
          <li><a href="{SOURCE_URL}/blob/main/docs/flagging_logic.md" target="_blank" rel="noopener">How flagging works</a></li>
          <li><a href="{SOURCE_URL}/blob/main/docs/assumptions.md" target="_blank" rel="noopener">Assumptions and placeholders</a></li>
        </ul>
      </div>
    </div>
    <div class="break"></div>
    <p class="meta">Not an official government website. {SERVICE_NAME} is a student prototype, released under the MIT
    licence.</p>
  </div>
</footer>
"""
    )
