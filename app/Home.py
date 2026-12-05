"""WaitWatch NI landing page, laid out like a public health-service start page."""

import common
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import scoring as sc

common.page_header(
    "Tell us how you are while you wait for hospital treatment",
    "If you are on a Northern Ireland hospital waiting list for planned treatment, such as a hip or knee "
    "replacement, cataract surgery or a gynaecology, ENT or bowel procedure, you can tell us how your symptoms are "
    "affecting you. If you are getting worse, we will ask your GP practice to review you.",
)

s = common.settings()
bank = common.bank()
data = common.current_data()
interval = s["synthetic_v2"]["checkin_interval_weeks"]
specialties = ", ".join(m.label["en"].split(" (")[0].lower() for m in bank.specialties.values())

main, side = st.columns([2, 1], gap="large")

with main:
    st.markdown(
        f"""
Use this service to:

- answer a few short questions about your daily life and your condition, every {interval} weeks
- tell us straight away about warning signs, such as sudden loss of vision or a new lump
- check in online or by text message, in English or Polish

It takes about 5 minutes. It covers {specialties}.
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
        st.caption("Your ranked review queue, and the reasons, reliable change and trend for each patient.")
    with st.container(key="card_equity"):
        st.page_link("pages/3_Equity_Dashboard.py", label="Equity dashboard")
        st.caption("Check-ins, classifications and GP confirmations by deprivation quintile and specialty.")
    with st.container(key="card_sim"):
        st.page_link("pages/4_Simulation.py", label="Service simulation")
        st.caption(
            f"{s['simulation']['n_patients']:,} synthetic orthopaedic patients over {s['simulation']['weeks']} "
            "weeks, with check-ins on and off (original 0–48 rules)."
        )

st.divider()
st.markdown("## The service at a glance")
st.caption(common.SYNTHETIC_LABEL)
latest = common.latest_classifications(data)
c = st.columns(4)
c[0].metric("Patients on the list", f"{len(data['patients']):,}")
c[1].metric("Check-ins answered", f"{int(data['checkins']['answered'].sum()):,}")
c[2].metric("Currently referred for GP review", f"{int((latest['status'] == sc.FLAG_FOR_REVIEW).sum()):,}")
c[3].metric("Waiting for GP review", f"{int((data['reviews']['status'] == fl.REVIEW_PENDING).sum()):,}")

st.markdown(
    f"""
## How your answers are used

1. **Warning signs come first.** If you answer yes to any of them, we tell you straight away:
   *"{sc.URGENT_MESSAGE}"*
2. Your other answers give scores from 0 to 100 for pain, daily life, sleep, mood and your condition's own
   symptoms. A higher score means your symptoms affect you more.
3. We compare them with your first check-in, and look at the trend over your last few check-ins. If you have
   got worse by more than everyday ups and downs, we ask your GP practice to review you.
4. If some answers look unusual, a member of staff checks them with you first.
5. GPs see the patients who have got worse most, and waited longest, first. Where you live does not affect this.
6. No artificial intelligence (AI) is used. Every rule is published in plain English.
"""
)

common.page_footer()
