"""Health check reports: the GP's view of submitted patient health checks.

Lists every health check from the patient survey (this browser session plus
three synthetic examples), most severe first, and opens any one as a full
report. Nothing is saved or sent anywhere.
"""

import common
import pandas as pd
import streamlit as st

from waitwatch import health_check as hc

common.page_header(
    "Health check reports",
    "Health checks sent in by patients, most severe first. Red flags are listed so they can be seen to first.",
    notice="**Prototype.** The three example reports are synthetic. Any health check you fill in on the patient side "
    "is kept only in this browser tab: it isn't saved or sent anywhere.",
)

reports = common.health_reports()
reports.sort(key=lambda x: (not x["report"].red_flags, -x["report"].score))

DECISIONS = ["Not reviewed", "Pharmacy advice is enough", "Routine appointment", "Same-day appointment",
             "Advised to call 999"]
decisions = st.session_state.setdefault("health_decisions", {})

table = pd.DataFrame(
    [
        {
            "Patient": x["who"],
            "Score": x["report"].score,
            "Severity": hc.BAND_LABELS[x["report"].band],
            "Red flags": ", ".join(x["report"].red_flags) or "—",
            "Top possible condition": x["report"].conditions[0].name if x["report"].conditions else "—",
            "Pain": f"{x['report'].answers.pain}/10",
            "How long": hc.DURATION[x["report"].answers.duration],
            "Age": x["report"].answers.age,
            "Decision": decisions.get(x["who"], DECISIONS[0]),
        }
        for x in reports
    ]
)
st.dataframe(
    table,
    hide_index=True,
    width="stretch",
    column_config={"Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d")},
)
if not any(x["live"] for x in reports):
    st.caption("Only the synthetic examples so far. Fill in the patient **Health check** to see yours appear here.")

who = st.selectbox("Open a report", [x["who"] for x in reports])
chosen = next(x for x in reports if x["who"] == who)

st.divider()
st.subheader(who)
if not chosen["live"]:
    st.caption("Synthetic example: made-up answers that describe no real person.")


def _save_decision(who: str) -> None:
    # Runs before the rerun, so the table above shows the new decision straight away.
    decisions[who] = st.session_state[f"decision_{who}"]


st.radio(
    "Your decision", DECISIONS, index=DECISIONS.index(decisions.get(who, DECISIONS[0])), horizontal=True,
    key=f"decision_{who}", on_change=_save_decision, args=(who,),
)
common.show_health_report(chosen["report"], key=f"gp_{who}")

common.page_footer()
