"""WaitWatch NI overview page, laid out like a public health-service start page (the default page in app/Home.py)."""

import common
import streamlit as st

from waitwatch import flagging as fl

common.page_header(
    "Tell us how you are, and get advice on what to do next",
    "Check your symptoms and get a simple report you can take to a pharmacist or your GP. If you are on a "
    "Northern Ireland hospital waiting list for planned treatment, such as a hip or knee replacement, you can "
    "also tell us how you are while you wait.",
)

s = common.settings()
data = common.current_data()
interval = s["checkins"]["interval_weeks"]

main, side = st.columns([2, 1], gap="large")

with main:
    st.markdown("## For patients")
    st.markdown(
        """
### Check your symptoms

Answer a few questions about your pain, your symptoms, your lifestyle and how long you've felt this way.
You get a simple report with a **severity score out of 100**, what to do next, and the **top 3 possible
conditions** to ask about.

It takes about 3 minutes.
"""
    )
    with st.container(key="start"):
        st.page_link("pages/0_Health_Check.py", label="Start health check  →")
    st.info(
        "**This is not a diagnosis.** The report comes from simple, published rules, not from a clinician. "
        "If you are worried, contact your GP practice. In an emergency, call 999."
    )

    st.markdown(
        f"""
### On a hospital waiting list?

- answer 12 short questions about your daily life, every {interval} weeks
- tell us once a month, between check-ins, if you feel you are getting worse
- check in online or by text message, in English or Polish

**Checking in does not change your place on the waiting list.** If your answers show you are getting worse,
your GP practice reviews them and decides what to do.
"""
    )
    st.page_link("pages/1_Patient_Checkin.py", label="Start a waiting-list check-in  →")
    st.markdown(
        """
In this prototype, you choose a **synthetic demo patient** instead of entering a waiting list reference.
You can also check in by phone, or at your local community pharmacy.
"""
    )

with side:
    st.markdown("## For GPs")
    with st.container(key="card_reports"):
        st.page_link("pages/5_Health_Check_Reports.py", label="Health check reports")
        st.caption("Every health check sent in, most severe first, with red flags at the top.")
    with st.container(key="card_gp"):
        st.page_link("pages/2_GP_Summary.py", label="Waiting-list flags")
        st.caption("One page for each flagged patient: score trend, change from baseline and weeks waited.")
    with st.container(key="card_equity"):
        st.page_link("pages/3_Equity_Dashboard.py", label="Equity dashboard")
        st.caption("Check-ins, flags and GP confirmations by deprivation quintile.")
    with st.container(key="card_sim"):
        st.page_link("pages/4_Simulation.py", label="Service simulation")
        st.caption(
            f"{s['simulation']['n_patients']:,} synthetic patients over {s['simulation']['weeks']} weeks, "
            "with check-ins on and off."
        )

st.divider()
st.markdown("## The waiting-list service at a glance")
st.caption(common.SYNTHETIC_LABEL)
c = st.columns(4)
c[0].metric("Patients on the list", f"{len(data['patients']):,}")
c[1].metric("Check-ins answered", f"{int(data['checkins']['answered'].sum()):,}")
c[2].metric("Referred for GP review", f"{len(data['reviews']):,}")
c[3].metric("Waiting for GP review", f"{int((data['reviews']['status'] == fl.REVIEW_PENDING).sum()):,}")

st.markdown(
    f"""
## How your answers are used

**Health check.** Your answers add up to a severity score out of 100: pain (up to 30 points), symptoms (25),
effect on daily life (20), how long (10) and risk factors such as age and smoking (15). Some symptoms, such as
chest pain, are red flags: they raise the score and tell you to get urgent help. Possible conditions come from a
published table of symptoms.

**Waiting-list check-in.**

1. Your answers give a score out of 48. A higher score means your symptoms affect you less.
2. We compare it with your first score, taken when you joined the list. If it has fallen by
   **{s['flagging']['drop_threshold']} points or more**, or is below **{s['flagging']['absolute_threshold']}**,
   we ask your GP practice to review it.
3. If an answer looks unusual, a member of staff checks it with you first.

No artificial intelligence (AI) is used. Every rule is published in plain English.
"""
)

common.page_footer()
