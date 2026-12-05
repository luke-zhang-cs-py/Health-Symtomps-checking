"""WaitWatch NI GP portal: the entry point and navigation bar.

Run with `streamlit run app/Home.py`. Each page lives in its own file; this
file only decides which pages exist and how they're grouped.

The portal is for GPs. The patient-side pages are kept under "Demo tools" so
a demo can send a check-in and watch it reach the GP worklist.
"""

import streamlit as st

pages = {
    "": [
        st.Page("pages/00_Worklist.py", title="Worklist", icon="📥", default=True),
    ],
    "Patients": [
        st.Page("pages/2_GP_Summary.py", title="Patient review", icon="🩺"),
        st.Page("pages/5_Health_Check_Reports.py", title="Health check reports", icon="📋"),
        st.Page("pages/6_Activity_Log.py", title="Your activity", icon="🗂️"),
    ],
    "Practice insights": [
        st.Page("pages/3_Equity_Dashboard.py", title="Equity dashboard", icon="📊"),
        st.Page("pages/4_Simulation.py", title="Service simulation", icon="🔁"),
        st.Page("overview.py", title="How this portal works", icon="ℹ️"),
    ],
    "Demo tools": [
        st.Page("pages/1_Patient_Checkin.py", title="Send a patient check-in", icon="📱"),
        st.Page("pages/0_Health_Check.py", title="Fill in a patient health check", icon="📝"),
    ],
}

st.navigation(pages, position="top").run()
