"""WaitWatch NI entry point: the navigation bar for the GP-facing site.

Run with `streamlit run app/Home.py`. Every page is for GP practice staff.
Each page lives in its own file; this file only decides which pages exist
and their order.
"""

import streamlit as st

pages = [
    st.Page("overview.py", title="Practice dashboard", icon="🏠", default=True),
    st.Page("pages/5_Health_Check_Reports.py", title="Health check reports", icon="📋"),
    st.Page("pages/2_GP_Summary.py", title="Waiting-list flags", icon="🩺"),
    st.Page("pages/3_Equity_Dashboard.py", title="Equity dashboard", icon="📊"),
    st.Page("pages/4_Simulation.py", title="Simulation", icon="🔁"),
]

st.navigation(pages, position="top").run()
