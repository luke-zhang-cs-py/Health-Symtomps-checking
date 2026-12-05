"""WaitWatch NI practice dashboard: the GP site's start page (the default page in app/Home.py).

Shows what is waiting for the practice (health checks and waiting-list
flags) and links to each tool. All figures are synthetic.
"""

import common
import streamlit as st

from waitwatch import scoring as sc

common.page_header(
    "Practice dashboard",
    "What is waiting for your practice today: patient health checks to triage, and patients on hospital waiting "
    "lists whose check-ins suggest they are getting worse.",
)

s = common.settings()
data = common.current_data()
health = common.health_reports()
decided = st.session_state.get("health_decisions", {})
to_review = [x for x in health if decided.get(x["ref"], "Not reviewed") == "Not reviewed"]
queue = common.gp_queue(data)  # currently flagged, review pending, in deterioration-then-wait order
latest = common.latest_classifications(data)
urgent = latest[latest["status"] == sc.URGENT_SELF_REFER]

st.caption(f"{common.SYNTHETIC_LABEL} · as of {common.today():%d %B %Y}")
c = st.columns(4)
c[0].metric("Health checks to review", len(to_review))
c[1].metric("Red flags to review", sum(1 for x in to_review if x["report"].red_flags))
c[2].metric("Waiting-list flags to review", len(queue))
c[3].metric("Patients on waiting lists", f"{len(data['patients']):,}")

reds = [x for x in to_review if x["report"].red_flags]
if reds:
    st.error(
        f"**{len(reds)} health check{'s' if len(reds) > 1 else ''} with red-flag symptoms not yet reviewed:** "
        + "; ".join(f"{x['ref']} ({', '.join(x['report'].red_flags).lower()})" for x in reds),
        icon="🚨",
    )
if len(urgent):
    st.error(
        f"**{len(urgent)} waiting-list patient{'s' if len(urgent) > 1 else ''} reported a red flag** and "
        f"{'were' if len(urgent) > 1 else 'was'} told: *“{sc.URGENT_MESSAGE}”* "
        + "; ".join(f"{r.patient_id} ({r.red_flags})" for r in urgent.itertuples(index=False)),
        icon="🚨",
    )

st.markdown("## Your tools")
left, right = st.columns(2, gap="large")
with left:
    with st.container(key="card_reports"):
        st.page_link("pages/5_Health_Check_Reports.py", label="Health check reports")
        st.caption(
            "Patients' health checks, red flags first. Each report has a severity score out of 100, a suggested "
            "action and the top 3 possible conditions to consider."
        )
    with st.container(key="card_equity"):
        st.page_link("pages/3_Equity_Dashboard.py", label="Equity dashboard")
        st.caption("Check-ins, classifications and GP confirmations by deprivation quintile and specialty.")
with right:
    with st.container(key="card_gp"):
        st.page_link("pages/2_GP_Summary.py", label="Waiting-list flags")
        st.caption(
            "Your ranked review queue of patients on hospital waiting lists whose check-ins show meaningful "
            "decline: the reasons, reliable change and trend for each. Confirm or reject each flag."
        )
    with st.container(key="card_sim"):
        st.page_link("pages/4_Simulation.py", label="Service simulation")
        st.caption(
            f"{s['simulation']['n_patients']:,} synthetic orthopaedic patients over {s['simulation']['weeks']} "
            "weeks, with check-ins on and off (original 0–48 rules)."
        )

st.markdown(
    f"""
## How the scores work

**Health check severity (0–100).** Pain (up to 30 points), symptoms (25), effect on daily life (20), duration (10)
and risk factors such as age, BMI, prior conditions and smoking (15). Red-flag symptoms, such as chest pain or
stroke signs, raise the score to at least {s['health_check']['red_flag_floor']} and are listed first. Possible
conditions come from a published lookup table of symptoms, not a diagnosis.

**Waiting-list flags.** Patients answer a short core questionnaire plus questions for their specialty. Each area
is scored 0–100 (higher = worse) and compared with their first check-in; a change bigger than everyday ups and downs
(reliable change index ≥ {common.scoring_rules().rci_threshold:g}), the trend and the effect on daily life combine into
a deterioration index. At **{common.scoring_rules().flag_index:.0f} or more** the patient joins your review queue.
Red-flag answers skip all of this and tell the patient to seek care today. Unusual answers go to a member of staff
first. **A flag never changes anyone's place on the waiting list.**

No artificial intelligence (AI) is used. Every rule is published in plain English, and every number is a
placeholder until a clinician has reviewed it.
"""
)

common.page_footer()
