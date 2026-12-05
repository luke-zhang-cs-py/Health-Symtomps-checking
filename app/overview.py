"""WaitWatch NI overview page, laid out like a public health-service start page (the default page in app/Home.py)."""

import common
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import scoring as sc

common.page_header(
    "Tell us how you are, and get advice on what to do next",
    "Check your symptoms and get a simple report you can take to a pharmacist or your GP. If you are on a "
    "Northern Ireland hospital waiting list for planned treatment, such as a hip or knee replacement, cataract "
    "surgery or a gynaecology, ENT or bowel procedure, you can also tell us how you are while you wait.",
)

s = common.settings()
bank = common.bank()
data = common.current_data()
interval = s["synthetic_v2"]["checkin_interval_weeks"]
specialties = ", ".join(m.label["en"].split(" (")[0].lower() for m in bank.specialties.values())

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

- answer a few short questions about your daily life and your condition, every {interval} weeks
- tell us straight away about warning signs, such as sudden loss of vision or a new lump
- check in online or by text message, in English or Polish

It covers {specialties}.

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
st.markdown("## The waiting-list service at a glance")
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

**Health check.** Your answers add up to a severity score out of 100: pain (up to 30 points), symptoms (25),
effect on daily life (20), how long (10) and risk factors such as age and smoking (15). Some symptoms, such as
chest pain, are red flags: they raise the score and tell you to get urgent help. Possible conditions come from a
published table of symptoms.

**Waiting-list check-in.**

1. **Warning signs come first.** If you answer yes to any of them, we tell you straight away:
   *"{sc.URGENT_MESSAGE}"*
2. Your other answers give scores from 0 to 100 for pain, daily life, sleep, mood and your condition's own
   symptoms. A higher score means your symptoms affect you more.
3. We compare them with your first check-in, and look at the trend over your last few check-ins. If you have
   got worse by more than everyday ups and downs, we ask your GP practice to review you.
4. If some answers look unusual, a member of staff checks them with you first.
5. GPs see the patients who have got worse most, and waited longest, first. Where you live does not affect this.

No artificial intelligence (AI) is used. Every rule is published in plain English.
"""
)

common.page_footer()
