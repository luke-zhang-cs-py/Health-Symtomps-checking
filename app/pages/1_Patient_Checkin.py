"""Patient check-in: web form and a simulated SMS conversation, in English or Polish.

Submitting runs the flagging rules on the patient's full history. A flag
creates a pending GP review item (see the GP Summary page). It never
changes queue position.
"""

from datetime import timedelta

import common
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import questionnaire as q
from waitwatch.synthetic import checkins_for_patient

common.page_header(
    "Patient check-in",
    "What a patient sees. Check-ins submitted here feed the GP Summary and Equity pages for this session.",
)

data = common.current_data()
patients = data["patients"]
s = common.settings()
interval = s["checkins"]["interval_weeks"]
window_days = s["flagging"]["extra_reports"]["window_days"]

# --- controls --------------------------------------------------------------
c1, c2, c3 = st.columns([1, 2, 2])
lang_label = c1.radio("Language / Język", ["English", "Polski"], horizontal=True)
lang = "en" if lang_label == "English" else "pl"
t = common.T[lang]

# Suggest patients who have a history but no flag yet, so a flag is visible when it happens.
# Uses the base sample (not this session's changes) so the list order stays put after a flag.
base = common.base_data()
answered_counts = base["checkins"][base["checkins"]["answered"]].groupby("patient_id").size()
not_flagged = patients[~patients["patient_id"].isin(base["reviews"]["patient_id"])]
candidates = not_flagged[not_flagged["patient_id"].map(answered_counts).fillna(0) >= 2]
options = list(candidates["patient_id"]) + [p for p in patients["patient_id"] if p not in set(candidates["patient_id"])]
patient_id = c2.selectbox(t["patient"], options, index=0)
kind = c3.radio(t["type"], [t["scheduled"], t["extra"]], horizontal=False)
scheduled = kind == t["scheduled"]

patient = patients.set_index("patient_id").loc[patient_id]
history = data["checkins"][data["checkins"]["patient_id"] == patient_id].sort_values("date", kind="stable")
answered = history[history["answered"]]
with st.expander("Demo info (staff only, not shown to patients)"):
    last = int(answered["score"].iloc[-1]) if len(answered) else None
    st.write(
        f"Baseline score **{patient['baseline_score']}/48** · last answered check-in "
        f"**{last if last is not None else '—'}/48** · channel **{patient['channel']}** · "
        f"quintile **{patient['deprivation_quintile']}** · waited **{patient['weeks_waited']} weeks**."
    )
    st.caption(
        f"Flag rules: a fall of {s['flagging']['drop_threshold']}+ points from baseline, or a score below "
        f"{s['flagging']['absolute_threshold']}. To see a flag, answer mostly “A lot”."
    )


def submit(items: dict[str, int]) -> fl.Decision:
    """Store the check-in for this session and return the rules' decision on it."""
    when = common.today()
    common.add_live_checkin(patient_id, when, items, scheduled, patient["channel"])
    updated = common.current_data()["checkins"]
    rows = updated[updated["patient_id"] == patient_id].sort_values("date", kind="stable")
    decisions = fl.evaluate_history(int(patient["baseline_score"]), checkins_for_patient(rows), common.rules())
    return decisions[-1]  # the one just submitted (stable sort keeps it last on its date)


def patient_message(decision: fl.Decision) -> str:
    """The wording shown to the patient for each outcome."""
    nxt = (common.today() + timedelta(weeks=interval)).strftime("%d %b %Y")
    return t[decision.outcome].format(days=window_days, next=nxt)


def show_result(decision: fl.Decision) -> None:
    """Show the patient message, plus a staff-only look at the rule result."""
    {fl.FLAG: st.warning, fl.HUMAN_REVIEW: st.info, fl.REJECTED_EXTRA: st.error}.get(decision.outcome, st.success)(
        patient_message(decision)
    )
    st.caption(t["safety"])
    with st.expander("Staff view: what the rules decided"):
        st.write(f"Outcome: **{decision.outcome}**")
        for r in decision.reason_text:
            st.write(f"- {r}")
        if decision.outcome == fl.FLAG:
            st.write("A **pending** GP review item was created. Open the GP Summary page to see it.")


web_tab, sms_tab = st.tabs([t["web_tab"], t["sms_tab"]])

# --- web form --------------------------------------------------------------
with web_tab:
    labels = [text[lang] for _, text in q.RESPONSE_OPTIONS]
    value_of = {text[lang]: v for v, text in q.RESPONSE_OPTIONS}
    with st.form(f"web_{patient_id}", clear_on_submit=False):
        st.markdown(f"**{q.STEM[lang]}**")
        answers = {}
        for i, item in enumerate(q.ITEMS, start=1):
            answers[item.key] = st.radio(
                f"{i}. {item.text[lang]}", labels, index=None, horizontal=True, key=f"{patient_id}_{item.key}"
            )
        sent = st.form_submit_button(t["submit"], type="primary")
    if sent:
        if any(a is None for a in answers.values()):
            st.error(t["unanswered"])
        else:
            show_result(submit({k: value_of[a] for k, a in answers.items()}))

# --- simulated SMS ---------------------------------------------------------
with sms_tab:
    key = f"sms_{patient_id}_{lang}"
    if key not in st.session_state:
        st.session_state[key] = {"messages": [("assistant", t["sms_intro"])], "answers": {}, "done": False}
    convo = st.session_state[key]

    def ask_next() -> None:
        n = len(convo["answers"])
        if n < len(q.ITEMS):
            convo["messages"].append(("assistant", t["sms_question"].format(n=n + 1, text=q.ITEMS[n].text[lang])))

    if len(convo["messages"]) == 1:
        ask_next()

    phone = st.container(height=460, border=True, autoscroll=True)  # created first so it sits above the reply box
    reply = st.chat_input(t["sms_placeholder"], key=f"in_{key}", disabled=convo["done"])
    if reply is not None and not convo["done"]:
        reply = reply.strip()
        convo["messages"].append(("user", reply))
        if reply.upper() == "STOP":
            convo["messages"].append(("assistant", t["sms_stop"]))
            convo["done"] = True
        elif reply in {"0", "1", "2", "3", "4"}:
            convo["answers"][q.ITEMS[len(convo["answers"])].key] = int(reply)
            if len(convo["answers"]) == len(q.ITEMS):
                decision = submit(convo["answers"])
                convo["messages"].append(("assistant", "WaitWatch NI: " + patient_message(decision).replace("**", "")))
                convo["messages"].append(("assistant", t["safety"]))
                convo["decision"] = decision
                convo["done"] = True
                st.rerun()  # redraw with the reply box disabled
            else:
                ask_next()
        else:
            convo["messages"].append(("assistant", t["sms_invalid"]))

    for role, text in convo["messages"]:
        phone.chat_message(role, avatar="📱" if role == "assistant" else "🙂").write(text)
    if convo.get("decision"):
        with st.expander("Staff view: what the rules decided"):
            st.write(f"Outcome: **{convo['decision'].outcome}**")
            for r in convo["decision"].reason_text:
                st.write(f"- {r}")
    if st.button(t["sms_restart"], key=f"restart_{key}"):
        del st.session_state[key]
        st.rerun()

st.divider()
if st.button("Reset demo (forget everything submitted in this session)"):
    common.reset_demo()
    for k in [k for k in st.session_state if str(k).startswith("sms_")]:
        del st.session_state[k]
    st.rerun()

common.page_footer()
