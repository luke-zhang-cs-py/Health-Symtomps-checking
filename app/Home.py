"""WaitWatch NI entry point: the navigation bar with one tab for patients and one for GPs.

Run with `streamlit run app/Home.py`. Each page lives in its own file; this
file only decides which pages exist and how they're grouped.
"""

import streamlit as st

pages = {
    "": [st.Page("overview.py", title="Overview", icon="🏠", default=True)],
    "For patients": [
        st.Page("pages/0_Health_Check.py", title="Health check", icon="📝"),
        st.Page("pages/1_Patient_Checkin.py", title="Waiting-list check-in", icon="📱"),
    ],
    "For GPs": [
        st.Page("pages/5_Health_Check_Reports.py", title="Health check reports", icon="📋"),
        st.Page("pages/2_GP_Summary.py", title="Waiting-list flags", icon="🩺"),
        st.Page("pages/3_Equity_Dashboard.py", title="Equity dashboard", icon="📊"),
        st.Page("pages/4_Simulation.py", title="Simulation", icon="🔁"),
    ],
}

st.navigation(pages, position="top").run()
