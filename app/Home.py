"""WaitWatch NI entry point: the navigation bar for the GP-facing site.

Run with `streamlit run app/Home.py`. Every page is for GP practice staff.
Each page lives in its own file; this file only decides which pages exist
and how they're grouped. The practice dashboard is home; the waiting-list
worklist, patient review and activity log sit behind it.
"""

import streamlit as st

pages = {
    "": [
        st.Page("overview.py", title="Practice dashboard", icon="🏠", default=True),
        st.Page("pages/5_Health_Check_Reports.py", title="Health check reports", icon="📋"),
    ],
    "Waiting lists": [
        st.Page("pages/00_Worklist.py", title="Worklist", icon="📥"),
        st.Page("pages/2_GP_Summary.py", title="Patient review", icon="🩺"),
        st.Page("pages/6_Activity_Log.py", title="Your activity", icon="🗂️"),
    ],
    "Insights": [
        st.Page("pages/3_Equity_Dashboard.py", title="Equity dashboard", icon="📊"),
        st.Page("pages/4_Simulation.py", title="Simulation", icon="🔁"),
    ],
}

st.navigation(pages, position="top").run()
