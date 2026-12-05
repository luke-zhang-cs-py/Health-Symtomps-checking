"""Health check reports: the practice's inbox of patient health checks.

Every health check is scored by waitwatch/health_check.py: a severity score
out of 100, a suggested action, and the top 3 possible conditions. The inbox
lists red flags first, then by score, and opens any report in full. In this
prototype every report is synthetic. GP decisions live in this browser
session only.
"""

import common
import pandas as pd
import streamlit as st

from waitwatch import health_check as hc

common.page_header(
    "Health check reports",
    "Health checks sent in by patients, red flags first, then most severe. Open one to see the full report and "
    "record what the practice will do.",
    notice="**Synthetic data.** Every report here is made up and describes no real person, apart from any you send "
    "from the patient health check in this browser tab (refs starting HC-S). Decisions you record are kept only in "
    "this browser tab.",
)

DECISIONS = ["Not reviewed", "Pharmacy advice is enough", "Routine appointment", "Same-day appointment",
             "Advised to call 999"]
decisions = st.session_state.setdefault("health_decisions", {})

reports = sorted(common.health_reports(), key=lambda x: (not x["report"].red_flags, -x["report"].score))

# --- summary --------------------------------------------------------------
not_reviewed = [x for x in reports if decisions.get(x["ref"], DECISIONS[0]) == DECISIONS[0]]
m = st.columns(4)
m[0].metric("To review", len(not_reviewed))
m[1].metric("Red flags to review", sum(1 for x in not_reviewed if x["report"].red_flags))
m[2].metric("Severe (75+) to review", sum(1 for x in not_reviewed if x["report"].band == "severe"))
m[3].metric("Received, last 14 days", len(reports))

# --- filters --------------------------------------------------------------
f = st.columns([2, 1, 1])
bands = f[0].multiselect(
    "Severity", list(hc.BAND_LABELS.values()), default=list(hc.BAND_LABELS.values()), key="hc_filter_bands"
)
red_only = f[1].toggle("Red flags only", key="hc_filter_red")
hide_done = f[2].toggle("Hide reviewed", key="hc_filter_done")
shown = [
    x for x in reports
    if hc.BAND_LABELS[x["report"].band] in bands
    and (x["report"].red_flags or not red_only)
    and (decisions.get(x["ref"], DECISIONS[0]) == DECISIONS[0] or not hide_done)
]

if not shown:
    st.info("No reports match these filters.")
    common.page_footer()
    st.stop()

table = pd.DataFrame(
    [
        {
            "Ref": x["ref"],
            "Received": x["received"],
            "Score": x["report"].score,
            "Severity": hc.BAND_LABELS[x["report"].band],
            "Red flags": ", ".join(x["report"].red_flags) or "—",
            "Top possible condition": x["report"].conditions[0].name if x["report"].conditions else "—",
            "Pain": f"{x['report'].answers.pain}/10",
            "How long": hc.DURATION[x["report"].answers.duration],
            "Age": x["report"].answers.age,
            "Decision": decisions.get(x["ref"], DECISIONS[0]),
        }
        for x in shown
    ]
)
st.dataframe(
    table,
    hide_index=True,
    width="stretch",
    column_config={
        "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d"),
        "Received": st.column_config.DateColumn("Received", format="D MMM"),
    },
)

ref = st.selectbox("Open a report", [x["ref"] for x in shown], key="hc_open")
chosen = next(x for x in shown if x["ref"] == ref)
r = chosen["report"]

st.divider()
st.subheader(f"{ref} · received {chosen['received']:%d %b %Y}")
who = "Sent from the patient health check in this browser session" if chosen.get("live") else "Synthetic patient"
st.caption(f"{who} · {r.answers.age}, {r.answers.gender.lower()}")


def _save_decision(ref: str) -> None:
    # Runs before the rerun, so the table and counts above show the new decision straight away.
    decisions[ref] = st.session_state[f"decision_{ref}"]


st.radio(
    "Practice decision", DECISIONS, index=DECISIONS.index(decisions.get(ref, DECISIONS[0])), horizontal=True,
    key=f"decision_{ref}", on_change=_save_decision, args=(ref,),
)
common.show_health_report(r, key=f"gp_{ref}")

common.page_footer()
