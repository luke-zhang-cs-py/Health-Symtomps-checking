"""Activity log: everything the GP recorded this session, ready to export."""

import common
import pandas as pd
import streamlit as st

from waitwatch import advocacy as adv

common.page_header(
    "Your activity",
    "Decisions, letters and notes you recorded this session. Export them for your records or a practice meeting.",
)
practice, _ = common.gp_context()
data = common.current_data()
bank = common.bank()
rules = common.scoring_rules()
acts = common.gp_actions()

if not acts:
    st.info("Nothing recorded yet. Open a patient from your worklist and record a decision.")
    st.page_link("pages/00_Worklist.py", label="Go to your worklist  →")
    common.page_footer()
    st.stop()

patients = data["patients"].set_index("patient_id")
table = pd.DataFrame([
    {
        "Time": a["time"],
        "Patient": a["patient_id"],
        "Specialty": bank.specialties[patients.at[a["patient_id"], "specialty"]].label["en"].split(" (")[0],
        "Weeks waited": int(patients.at[a["patient_id"], "weeks_waited"]),
        "Action": adv.GP_ACTIONS[a["action"]],
        "Note": a["note"],
    }
    for a in acts
])

k = st.columns(4)
k[0].metric("Patients reviewed", table["Patient"].nunique())
k[1].metric("Deterioration confirmed", sum(a["action"] == "confirmed" for a in acts))
k[2].metric("Priority reviews requested", sum(a["action"] == "priority_request" for a in acts))
k[3].metric("Patients contacted", sum(a["action"] == "contacted" for a in acts))

st.dataframe(table, hide_index=True, width="stretch")

# One record note per patient, for pasting into the clinical system in one go.
notes = []
for pid in dict.fromkeys(a["patient_id"] for a in acts):
    hist = data["classifications"][data["classifications"]["patient_id"] == pid]
    ev = adv.build_evidence({**patients.loc[pid].to_dict(), "patient_id": pid}, hist, bank, rules)
    mine = common.gp_actions(pid)
    notes.append(f"{pid}\n{adv.record_note(ev, rules, [a['action'] for a in mine], ' '.join(a['note'] for a in mine if a['note']))}")

c1, c2, _ = st.columns([1, 1, 2])
c1.download_button("Download as CSV", table.to_csv(index=False), file_name="waitwatch-activity.csv",
                   mime="text/csv", width="stretch")
c2.download_button("Download record notes", "\n\n".join(notes), file_name="waitwatch-record-notes.txt",
                   mime="text/plain", width="stretch")
st.caption("Session only: nothing is saved or sent anywhere. " + common.SYNTHETIC_LABEL + ".")
common.page_footer()
