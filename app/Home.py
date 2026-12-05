"""WaitWatch NI landing page, laid out like a public health-service start page."""

import common
import streamlit as st

from waitwatch import flagging as fl

common.page_header(
    "Tell us how you are while you wait for hospital treatment",
    "If you are on a Northern Ireland hospital waiting list for planned treatment, such as a hip or knee "
    "replacement, you can tell us how your symptoms are affecting you. If you are getting worse, we will ask "
    "your GP practice to review you.",
)

s = common.settings()
data = common.current_data()
interval = s["checkins"]["interval_weeks"]

main, side = st.columns([2, 1], gap="large")

with main:
    st.markdown(
        f"""
Use this service to:

- answer 12 short questions about your daily life, every {interval} weeks
- tell us once a month, between check-ins, if you feel you are getting worse
- check in online or by text message, in English or Polish

It takes about 5 minutes.
"""
    )
    st.info(
        "**Checking in does not change your place on the waiting list.** If your answers show you are getting "
        "worse, your GP practice reviews them and decides what to do. Clinical decisions stay with clinicians."
    )
    with st.container(key="start"):
        st.page_link("pages/1_Patient_Checkin.py", label="Start now  →")

    st.markdown(
        """
## Before you start

You will need your waiting list reference. In this prototype, you choose a **synthetic demo patient**
instead, so you do not need any real details.

## Other ways to check in

You can also check in by phone, or at your local community pharmacy. Ask your pharmacist for help.
"""
    )

with side:
    st.markdown("### For health professionals")
    with st.container(key="card_gp"):
        st.page_link("pages/2_GP_Summary.py", label="GP summary")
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
st.markdown("## The service at a glance")
st.caption(common.SYNTHETIC_LABEL)
c = st.columns(4)
c[0].metric("Patients on the list", f"{len(data['patients']):,}")
c[1].metric("Check-ins answered", f"{int(data['checkins']['answered'].sum()):,}")
c[2].metric("Referred for GP review", f"{len(data['reviews']):,}")
c[3].metric("Waiting for GP review", f"{int((data['reviews']['status'] == fl.REVIEW_PENDING).sum()):,}")

st.markdown(
    f"""
## How your answers are used

1. Your answers give a score out of 48. A higher score means your symptoms affect you less.
2. We compare it with your first score, taken when you joined the list. If it has fallen by
   **{s['flagging']['drop_threshold']} points or more**, or is below **{s['flagging']['absolute_threshold']}**,
   we ask your GP practice to review it.
3. If an answer looks unusual, a member of staff checks it with you first.
4. No artificial intelligence (AI) is used. Every rule is published in plain English.
"""
)

common.page_footer()
