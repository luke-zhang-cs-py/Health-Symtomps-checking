"""How this portal works: a short explainer for GPs (and for anyone judging the prototype)."""

import common
import streamlit as st

from waitwatch import scoring as sc

common.page_header(
    "How this portal works",
    "WaitWatch NI keeps watch over your patients while they wait for hospital treatment, and gives you the "
    "evidence to act when they get worse.",
)
common.gp_context()
s = common.settings()
bank = common.bank()
rules = common.scoring_rules()
interval = s["synthetic_v2"]["checkin_interval_weeks"]
specialties = ", ".join(m.label["en"].split(" (")[0].lower() for m in bank.specialties.values())

main, side = st.columns([2, 1], gap="large")
with main:
    st.markdown(
        f"""
## What your patients do

Patients on a hospital waiting list ({specialties}) check in every {interval} weeks by web, text message,
phone or community pharmacy, in English or Polish. They answer a few questions about pain, daily life, sleep,
mood and their condition's own symptoms. Warning-sign questions come first.

## What you see

Your **worklist** puts the patients who need you at the top:

| Priority | What it means | What you usually do |
|---|---|---|
| **Urgent: red flag** | The patient reported a warning sign and was told *"{sc.URGENT_MESSAGE}"* | Check they have been seen; record that you contacted them |
| **Review: deteriorating** | Meaningful deterioration since joining the list | Confirm or not; ask the hospital to review their priority if needed |
| **Check answers** | Answers that contradict themselves, or an unbelievably sudden change | A quick call to check |
| **Monitor** | Early signs of change | Nothing yet (hidden by default) |

Within each group, patients who have deteriorated most and waited longest come first. **Deprivation, age, sex
and Trust are never used for ordering.**

## Advocating for a patient

On each patient's page you get the evidence in one place, and a **drafted letter asking the hospital team to
review the patient's clinical priority**. It quotes the change in their scores, which areas have worsened beyond
measurement error, the trend, and the effect on daily life. You edit it, then download or copy it. There is also
a short **note for your clinical record**. The hospital clinicians decide: nothing in this portal changes anyone's
place on the waiting list.
"""
    )
    with st.container(key="start"):
        st.page_link("pages/00_Worklist.py", label="Go to your worklist  →")

with side:
    st.markdown("### How the scores work")
    st.markdown(
        f"""
- Each area is scored 0–100 (higher = worse) and compared with the patient's first check-in.
- A change counts as **reliable** when it is bigger than everyday ups and downs (RCI ≥ {rules.rci_threshold:g}).
- The **trend** is the line of best fit over the last 3–5 check-ins.
- These combine into a **deterioration index**. At {rules.flag_index:.0f} or more, the patient is flagged for you.
- No artificial intelligence (AI). Every rule is published in plain English.
"""
    )
    st.markdown("### Health check reports")
    st.markdown(
        "Anyone can fill in a short symptom health check. Reports with red-flag symptoms are shown on your worklist "
        "and listed first in **Health check reports**."
    )
    st.markdown("### About the data")
    st.markdown("Every patient here is **synthetic**. Thresholds and population figures are placeholders.")

common.page_footer()
