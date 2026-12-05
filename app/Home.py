"""WaitWatch NI landing page: the pitch story and a way into each page."""

import common
import streamlit as st

from waitwatch import flagging as fl

common.page_header("WaitWatch NI", "Keeping watch over patients while they wait for hospital treatment.")

s = common.settings()
data = common.current_data()

st.markdown(
    """
### The problem
Many people in Northern Ireland wait a long time for planned hospital treatment such as a hip or knee
replacement. While they wait, some get much worse: they lose mobility, sleep and independence. Nobody routinely
asks them how they are doing, so that decline is often noticed late, or not at all.

### What WaitWatch NI does
1. **Patients check in** every few weeks by web, SMS, phone or pharmacy, in English or Polish. It takes a
   12-question function questionnaire. They can also send one extra *"I'm getting worse"* report a month.
2. **Simple, transparent rules flag meaningful decline.** That means a big enough fall from the patient's own
   baseline, or a score below a floor. Answers that look unreliable go to a person to check, not straight to a flag.
3. **Their GP gets a one-page summary** and records whether they confirm the deterioration.
4. **An equity dashboard** shows who checks in, who gets flagged and how often GPs confirm, by deprivation
   quintile, so nobody is left out quietly.
"""
)

st.success(
    "**A flag never changes anyone's place in the queue.** It creates a GP review item marked pending, "
    "confirmed or not confirmed. Clinical prioritisation stays with clinicians.",
    icon="⚖️",
)

c = st.columns(4)
c[0].metric("Synthetic patients", f"{len(data['patients']):,}")
c[1].metric("Check-ins answered", f"{int(data['checkins']['answered'].sum()):,}")
c[2].metric("Flagged for GP review", f"{len(data['reviews']):,}")
c[3].metric("Pending review", f"{int((data['reviews']['status'] == fl.REVIEW_PENDING).sum()):,}")

st.markdown("### Try it")
p = st.columns(4)
p[0].page_link("pages/1_Patient_Checkin.py", label="**Patient check-in**", icon="📱")
p[0].caption("Web form and a simulated SMS conversation, in English or Polish.")
p[1].page_link("pages/2_GP_Summary.py", label="**GP summary**", icon="🩺")
p[1].caption("One page per flagged patient: trend, change from baseline, weeks waited.")
p[2].page_link("pages/3_Equity_Dashboard.py", label="**Equity dashboard**", icon="📊")
p[2].caption("Flags and GP confirmation rate by deprivation quintile.")
p[3].page_link("pages/4_Simulation.py", label="**Simulation**", icon="🔁")
p[3].caption(f"{s['simulation']['n_patients']:,} synthetic patients over {s['simulation']['weeks']} weeks, ON vs OFF.")

st.markdown(
    f"""
### Guardrails
- **Synthetic data only.** No real patient data is used or requested.
- **Rule-based flagging, no AI.** Every rule fits in one sentence (see `docs/flagging_logic.md`). Current
  thresholds: a fall of **{s['flagging']['drop_threshold']}+** points from baseline, or a score below
  **{s['flagging']['absolute_threshold']}** out of 48.
- **Placeholder questionnaire.** It is not the Oxford Hip/Knee Score, which is licensed, and is easy to swap.
- **Every number is a placeholder** until sourced: see `config/settings.yaml` and `docs/assumptions.md`.
"""
)
