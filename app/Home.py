"""WaitWatch NI landing page: the pitch story and a way into each page."""

import common
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import scoring as sc

common.page_header("WaitWatch NI", "Keeping watch over patients while they wait for hospital treatment.")

s = common.settings()
bank = common.bank()
data = common.current_data()
specialties = ", ".join(m.label["en"].split(" (")[0] for m in bank.specialties.values())

st.markdown(
    f"""
### The problem
Many people in Northern Ireland wait a long time for planned hospital treatment. While they wait, some get much
worse: more pain, worse sleep and mood, less independence. Nobody routinely asks them how they are doing, so
that decline is often noticed late, or not at all.

### What WaitWatch NI does
1. **Patients check in** every few weeks by web, SMS, phone or pharmacy, in English or Polish. They answer a
   short core questionnaire (pain, daily activity, sleep, mood, work or caring, medication) plus a few questions
   for their specialty: {specialties}.
2. **Warning signs come first.** Each specialty has red-flag questions (examples awaiting clinical sign-off). Any
   "yes" tells the patient at once: *"{sc.URGENT_MESSAGE}"*
3. **A transparent scoring engine spots meaningful decline.** It looks for change beyond measurement noise
   (reliable change index), a worsening trend, and the impact on daily life. Answers that look unreliable go to a
   person first. No AI.
4. **GPs get a ranked review queue** with the reasons for every flag, and record whether they confirm it.
5. **An equity dashboard** shows who checks in, how they are classified and how often GPs confirm, by
   deprivation quintile and specialty, so nobody is left out quietly.
"""
)

st.success(
    "**A flag never changes anyone's place on the hospital waiting list.** It puts the patient on their GP's "
    "review list, ranked by how much they have deteriorated and how long they have waited. Deprivation is never "
    "used for ranking. Clinical prioritisation stays with clinicians.",
    icon="⚖️",
)

latest = common.latest_classifications(data)
c = st.columns(4)
c[0].metric("Synthetic patients", f"{len(data['patients']):,}")
c[1].metric("Check-ins answered", f"{int(data['checkins']['answered'].sum()):,}")
c[2].metric("Currently flagged for GP review", f"{int((latest['status'] == sc.FLAG_FOR_REVIEW).sum()):,}")
c[3].metric("GP reviews pending", f"{int((data['reviews']['status'] == fl.REVIEW_PENDING).sum()):,}")

st.markdown("### Try it")
p = st.columns(4)
p[0].page_link("pages/1_Patient_Checkin.py", label="**Patient check-in**", icon="📱")
p[0].caption("Web form and simulated SMS, in English or Polish, for any of the five specialties.")
p[1].page_link("pages/2_GP_Summary.py", label="**GP summary**", icon="🩺")
p[1].caption("Ranked review queue, the reasons behind each decision, reliable change and trend.")
p[2].page_link("pages/3_Equity_Dashboard.py", label="**Equity dashboard**", icon="📊")
p[2].caption("Classifications and GP confirmation rate by deprivation quintile and specialty.")
p[3].page_link("pages/4_Simulation.py", label="**Simulation**", icon="🔁")
p[3].caption(
    f"{s['simulation']['n_patients']:,} synthetic orthopaedic patients over {s['simulation']['weeks']} weeks, "
    "check-ins ON vs OFF (original rules)."
)

st.markdown(
    """
### Guardrails
- **Synthetic data only.** No real patient data is used or requested.
- **Deterministic scoring, no AI.** Every step is explained in plain English in `docs/scoring_algorithm.md`.
- **Placeholder questions**, modelled on published instruments but in our own words and not validated. See
  `docs/questionnaire_design.md`.
- **Red flags are examples** that need clinical sign-off before any real use.
- **Every number is a placeholder** until sourced: see `config/` and `docs/assumptions.md`.
"""
)
