"""Patient check-in: web form and a simulated SMS conversation, in English or Polish.

The questions come from config/questionnaire.yaml: red flags first, then the
core module, then the patient's specialty module. Submitting runs the v2
scoring engine on the patient's full history. A red flag "yes" always shows
the urgent message and skips everything else. Nothing here changes anyone's
place on the waiting list.
"""

from datetime import timedelta

import common
import streamlit as st

from waitwatch import scoring as sc
from waitwatch.question_bank import Item

common.page_header(
    "Patient check-in",
    "What a patient sees. Check-ins submitted here feed the GP Summary and Equity pages for this session.",
)

bank = common.bank()
base = common.base_data()
patients = base["patients"]
interval = common.settings()["synthetic_v2"]["checkin_interval_weeks"]

# --- controls --------------------------------------------------------------
c1, c2, c3 = st.columns([1, 1, 2])
lang = "en" if c1.radio("Language / Język", ["English", "Polski"], horizontal=True) == "English" else "pl"
t = common.T[lang]
specialty = c2.selectbox(
    t["specialty"], list(bank.specialties), format_func=lambda k: bank.specialties[k].label[lang]
)
# Suggest patients who are currently stable, so a change is visible when it happens.
latest = base["classifications"].groupby("patient_id").tail(1).set_index("patient_id")["status"]
pool = patients[patients["specialty"] == specialty]
pool = pool.assign(_order=pool["patient_id"].map(latest).ne(sc.STABLE)).sort_values(["_order", "patient_id"], kind="stable")
patient_id = c3.selectbox(t["patient"], list(pool["patient_id"]))
patient = patients.set_index("patient_id").loc[patient_id]

with st.expander("Demo info (staff only, not shown to patients)"):
    st.write(
        f"**{bank.specialties[specialty].label['en']}** · waited **{patient['weeks_waited']} weeks** · "
        f"checks in by **{patient['channel']}** · quintile **{patient['deprivation_quintile']}** · "
        f"latest status **{common.STATUS_LABELS.get(latest.get(patient_id), 'no check-ins yet')}**."
    )
    st.caption(
        "To see a flag, answer much worse than before on most questions, twice (a very sudden change goes to a "
        "human check first). To see the urgent path, answer Yes to a red flag question."
    )


def submit(responses: dict[str, int], red_flags: dict[str, bool]) -> sc.Classification | None:
    """Store the check-in for this session and return the engine's decision on it."""
    common.add_live_checkin(patient_id, responses, red_flags, patient["channel"])
    data = common.current_data()
    mine = data["classifications"][(data["classifications"]["patient_id"] == patient_id) & data["classifications"]["live"]]
    if mine.empty:
        return None
    row = mine.iloc[-1]
    return sc.Classification(row["status"], tuple(row["reasons"].split(" | ")))


def patient_message(status: str) -> str:
    """The wording shown to the patient for each outcome."""
    nxt = (common.today() + timedelta(weeks=interval)).strftime("%d %b %Y")
    return t[status].format(next=nxt)


def show_urgent() -> None:
    """The red-flag message. Always shown in English exactly; in Polish too when Polish is chosen."""
    text = f"### {t['urgent_title']}\n\n**{sc.URGENT_MESSAGE}**"
    if lang == "pl":
        text += f"\n\n**{common.URGENT_MESSAGE_PL}**"
    st.error(text, icon="🚨")


def show_result(result: sc.Classification | None) -> None:
    """Show the patient message, plus a staff-only look at the engine's reasons."""
    if result is None:
        st.success(patient_message(sc.STABLE))
        return
    if result.status == sc.URGENT_SELF_REFER:
        show_urgent()
    else:
        {sc.FLAG_FOR_REVIEW: st.warning, sc.HUMAN_CHECK: st.info, sc.MONITOR: st.info}.get(result.status, st.success)(
            patient_message(result.status)
        )
        st.caption(t["safety"])
    with st.expander("Staff view: what the scoring engine decided"):
        st.write(f"Status: **{result.status}**")
        for r in result.reasons:
            st.write(f"- {r}")
        if result.status == sc.FLAG_FOR_REVIEW:
            st.write("The patient is now in the GP review queue. Open the GP Summary page to see them.")


def item_widget(item: Item, key: str):
    """Draw one question from the YAML and return the chosen value (or None if unanswered)."""
    values = list(range(item.min, item.max + 1))
    label = item.text[lang]
    if item.anchors:
        label += f"  \n*{item.min} = {item.anchors['min'][lang]}, {item.max} = {item.anchors['max'][lang]}*"
    fmt = (lambda v: item.label_for(v, lang)) if item.value_labels else str
    return st.radio(label, values, index=None, horizontal=True, format_func=fmt, key=key)


web_tab, sms_tab = st.tabs([t["web_tab"], t["sms_tab"]])

# --- web form --------------------------------------------------------------
with web_tab:
    flags = bank.red_flags_for(specialty)
    st.markdown(f"#### {t['red_flags_title']}")
    flag_answers = {}
    for rf in flags:
        choice = st.radio(rf.text[lang], [t["no"], t["yes"]], index=None, horizontal=True, key=f"{patient_id}_{rf.id}")
        flag_answers[rf.id] = None if choice is None else choice == t["yes"]

    if any(flag_answers.values()):
        # Red flag: tell them now and skip the rest of the questionnaire.
        show_urgent()
        if st.button(t["send_urgent"], type="primary", key=f"urgent_{patient_id}"):
            show_result(submit({}, {k: bool(v) for k, v in flag_answers.items()}))
    else:
        with st.form(f"web_{patient_id}"):
            st.markdown(f"#### {t['questions_title']}")
            answers = {it.id: item_widget(it, f"{patient_id}_{it.id}") for it in bank.items_for(specialty)}
            sent = st.form_submit_button(t["submit"], type="primary")
        if sent:
            if any(v is None for v in [*answers.values(), *flag_answers.values()]):
                st.error(t["unanswered"])
            else:
                show_result(submit(answers, {k: bool(v) for k, v in flag_answers.items()}))

# --- simulated SMS ---------------------------------------------------------
with sms_tab:
    key = f"sms_{patient_id}_{lang}"
    # The questions in order: red flags first, then core + specialty items.
    steps = [("flag", rf) for rf in bank.red_flags_for(specialty)] + [("item", it) for it in bank.items_for(specialty)]
    if key not in st.session_state:
        st.session_state[key] = {"messages": [("assistant", t["sms_intro"])], "step": 0, "answers": {}, "flags": {}, "done": False}
    convo = st.session_state[key]

    def hint(kind, obj) -> str:
        if kind == "flag" or obj.type == "yes_no":
            return t["sms_yes_no"]
        if obj.value_labels:
            return " · ".join(f"{v} = {obj.label_for(v, lang)}" for v in range(obj.min, obj.max + 1))
        return t["sms_range"].format(lo=obj.min, hi=obj.max) + (
            f" ({obj.min} = {obj.anchors['min'][lang]}, {obj.max} = {obj.anchors['max'][lang]})" if obj.anchors else ""
        )

    def parse(kind, obj, text):
        text = text.strip().upper()
        if kind == "flag" or obj.type == "yes_no":
            yes, no = {"Y", "YES", "T", "TAK"}, {"N", "NO", "NIE"}
            value = True if text in yes else False if text in no else None
            return value if kind == "flag" else (None if value is None else int(value))
        return int(text) if text.lstrip("-").isdigit() and obj.min <= int(text) <= obj.max else None

    def ask() -> None:
        kind, obj = steps[convo["step"]]
        n, total = convo["step"] + 1, len(steps)
        convo["messages"].append(("assistant", f"{n}/{total}: {obj.text[lang]}\n\n{hint(kind, obj)}"))

    if len(convo["messages"]) == 1:
        ask()

    phone = st.container(height=480, border=True, autoscroll=True)  # created first so it sits above the reply box
    reply = st.chat_input(t["sms_placeholder"], key=f"in_{key}", disabled=convo["done"])
    if reply is not None and not convo["done"]:
        convo["messages"].append(("user", reply))
        kind, obj = steps[convo["step"]]
        value = parse(kind, obj, reply)
        if reply.strip().upper() == "STOP":
            convo["messages"].append(("assistant", t["sms_stop"]))
            convo["done"] = True
        elif value is None:
            convo["messages"].append(("assistant", t["sms_invalid"].format(hint=hint(kind, obj))))
        else:
            (convo["flags"] if kind == "flag" else convo["answers"])[obj.id] = value
            convo["step"] += 1
            red_flag_hit = kind == "flag" and value
            if red_flag_hit or convo["step"] == len(steps):
                # A red flag ends the conversation at once; otherwise this was the last question.
                result = submit({} if red_flag_hit else convo["answers"], convo["flags"])
                status = result.status if result else sc.STABLE
                if status == sc.URGENT_SELF_REFER:
                    msg = sc.URGENT_MESSAGE + (f"\n\n{common.URGENT_MESSAGE_PL}" if lang == "pl" else "")
                else:
                    msg = patient_message(status).replace("**", "")
                convo["messages"].append(("assistant", "WaitWatch NI: " + msg))
                if status != sc.URGENT_SELF_REFER:
                    convo["messages"].append(("assistant", t["safety"]))
                convo["result"] = result
                convo["done"] = True
                st.rerun()  # redraw with the reply box disabled
            else:
                ask()

    for role, text in convo["messages"]:
        phone.chat_message(role, avatar="📱" if role == "assistant" else "🙂").write(text)
    if convo.get("result"):
        with st.expander("Staff view: what the scoring engine decided"):
            st.write(f"Status: **{convo['result'].status}**")
            for r in convo["result"].reasons:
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
