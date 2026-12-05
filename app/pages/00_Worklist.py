"""GP worklist: the portal's home page. Everyone who needs the GP's attention, most urgent first.

Click a row (or "Start reviewing") to open the patient review page. The order
never uses deprivation, and nothing here changes anyone's place on the
hospital waiting list.
"""

import common
import streamlit as st

common.page_header(
    "Your worklist",
    "Patients from your practice who are waiting for hospital treatment and need your attention, most urgent "
    "first. Click a patient to see the evidence, record a decision, or ask the hospital to review their priority.",
)
practice, _ = common.gp_context()
data = common.current_data()
bank = common.bank()

# --- filters -----------------------------------------------------------------
f1, f2, f3 = st.columns([2, 1, 1])
specs = f1.multiselect(
    "Specialty", list(bank.specialties), format_func=lambda k: bank.specialties[k].label["en"].split(" (")[0],
    placeholder="All specialties",
)
include_monitor = f2.toggle("Include 'monitor'", value=False, help="Patients showing early signs of change.")
include_done = f3.toggle("Show completed", value=False, help="Patients you've already acted on.")

full = common.worklist(data, practice, include_monitor=True, include_done=True)
wl = common.worklist(data, practice, include_monitor=include_monitor, include_done=include_done)
if specs and not wl.empty:
    labels = {bank.specialties[k].label["en"].split(" (")[0] for k in specs}
    wl = wl[wl["Specialty"].isin(labels)].reset_index(drop=True)

# --- at a glance ---------------------------------------------------------------
todo = full[full["Your status"] == "To do"] if not full.empty else full
count = (lambda label: int((todo["Priority"] == label).sum())) if not todo.empty else (lambda label: 0)
reports = common.health_reports()
decisions = st.session_state.get("health_decisions", {})
urgent_reports = [r for r in reports if r["report"].red_flags and decisions.get(r["who"], "Not reviewed") == "Not reviewed"]

k = st.columns(5)
k[0].metric("Red flags", count("Urgent: red flag"), help="Told to seek care today. Check they've been seen.")
k[1].metric("To review", count("Review: deteriorating"), help="Meaningful deterioration while waiting.")
k[2].metric("Answers to check", count("Check answers"), help="Answers that look unreliable: a quick call usually settles it.")
k[3].metric("Health checks", len(urgent_reports), help="Health check reports with red-flag symptoms, not yet reviewed.")
k[4].metric("Done this session", len({a["patient_id"] for a in common.gp_actions()}))

if urgent_reports:
    st.warning(
        f"**{len(urgent_reports)} health check report(s) with red-flag symptoms** are waiting for you.", icon="🚨"
    )
    st.page_link("pages/5_Health_Check_Reports.py", label="Open health check reports  →")

# --- the list ------------------------------------------------------------------
st.markdown(f"### {len(wl)} patient{'s' if len(wl) != 1 else ''} · {practice}")
st.caption(
    "Order: red flags first, then patients who have deteriorated most and waited longest, then answers to check. "
    "**Deprivation, age, sex and Trust are never used for ordering.** This list only sets the order you work in; "
    "it does not change anyone's place on the hospital waiting list."
)

if wl.empty:
    st.success("Nothing waiting for you. Turn on *Include 'monitor'* to see patients showing early signs of change.")
else:
    with st.container(key="start"):
        if st.button("Start reviewing  →", key="start_reviewing"):
            st.session_state["review_scope"] = list(wl["patient_id"])
            common.open_patient(wl.iloc[0]["patient_id"])
    shown = wl.drop(columns=["patient_id", "Practice"] if practice != common.ALL_PRACTICES else ["patient_id"])
    event = st.dataframe(
        shown,
        hide_index=True,
        width="stretch",
        height=min(640, 38 + 35 * len(shown)),
        on_select="rerun",
        selection_mode="single-row",
        key="worklist_table",
        column_config={
            "Index": st.column_config.ProgressColumn(
                "Deterioration", min_value=0, max_value=100, format="%d",
                help="Deterioration index (0–100). Flagged for review at 50 or more."),
            "Change": st.column_config.NumberColumn(
                "Since last", format="%+d", help="Change in overall score since the previous check-in (higher = worse)."),
            "Last check-in": st.column_config.DateColumn(format="D MMM YYYY"),
            "Why": st.column_config.TextColumn(width="large"),
        },
    )
    rows = event.selection.rows if event and event.selection else []
    if rows:
        st.session_state["review_scope"] = list(wl["patient_id"])
        common.open_patient(wl.iloc[rows[0]]["patient_id"])

st.caption(common.SYNTHETIC_LABEL)
common.page_footer()
