"""Patient review: everything a GP needs to decide about one patient, and to advocate for them.

Opened from the worklist. Shows why the patient is on the list, the evidence
(trend, reliable change per domain, check-in history), a one-step decision
form with "Save and next", and a drafted letter asking the hospital to review
the patient's clinical priority. Nothing here changes anyone's place on the
hospital waiting list: the letter asks the hospital clinicians to review it.
"""

import common
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from waitwatch import advocacy as adv
from waitwatch import scoring as sc

common.page_header("Patient review")
practice, gp_name = common.gp_context()
bank = common.bank()
rules = common.scoring_rules()
data = common.current_data()
patients = data["patients"].set_index("patient_id")
latest = common.latest_classifications(data).set_index("patient_id")
reviews = data["reviews"].set_index("patient_id")

# --- which patient, and where they sit in the worklist ---------------------------
# Opened from the worklist, the scope is exactly what the GP saw there; opened from the menu, it is the
# default worklist (no "monitor", no completed), falling back to everything if that is empty.
pending = common.worklist(data, practice)
scope = [p for p in st.session_state.get("review_scope", []) if p in latest.index] or list(pending.get("patient_id", []))
if not scope:
    scope = list(common.worklist(data, practice, include_monitor=True, include_done=True).get("patient_id", []))
selected = st.session_state.get("selected_patient")
if selected not in latest.index:
    selected = scope[0] if scope else None
if selected is None:
    st.info("No patients to review for this practice.")
    st.page_link("pages/00_Worklist.py", label="← Back to your worklist")
    common.page_footer()
    st.stop()
if selected not in scope:
    scope = [selected, *scope]


def label(pid: str) -> str:
    r = latest.loc[pid]
    return f"{pid} · {bank.specialties[r['specialty']].label['en'].split(' (')[0]} · {common.STATUS_LABELS[r['status']]}"


def go_to(pid: str) -> None:
    st.session_state["selected_patient"] = pid
    st.rerun()


pos = scope.index(selected)
n1, n2, n3, n4 = st.columns([1, 1, 3, 1.3])
if n1.button("← Previous", disabled=pos == 0, width="stretch"):
    go_to(scope[pos - 1])
if n2.button("Next →", disabled=pos >= len(scope) - 1, width="stretch"):
    go_to(scope[pos + 1])
choice = n3.selectbox("Patient", scope, index=pos, format_func=label, label_visibility="collapsed")
if choice != selected:
    go_to(choice)
with n4:
    st.page_link("pages/00_Worklist.py", label="Back to worklist")
st.caption(f"Patient {pos + 1} of {len(scope)} in your list.")

pid = selected
p, cur = patients.loc[pid], latest.loc[pid]
hist = data["classifications"][data["classifications"]["patient_id"] == pid].sort_values("week", kind="stable")
ev = adv.build_evidence({**p.to_dict(), "patient_id": pid}, hist, bank, rules)
my_actions = common.gp_actions(pid)

# --- who, and why they're here ------------------------------------------------------
st.subheader(f"{pid} · {bank.specialties[p['specialty']].label['en']}")
st.caption(
    f"{p['sex'].capitalize()}, {p['age']} · {p['trust']} Trust · {p['gp_practice']} · on the waiting list since "
    f"{p['date_added']} · checks in by {p['channel']} · synthetic record"
)
m = st.columns(3) + st.columns(3)  # two rows of three, so every box has room at the larger text size
m[0].metric("Weeks waited", int(p["weeks_waited"]))
m[1].metric("Status", common.STATUS_SHORT[cur["status"]], help=common.STATUS_LABELS[cur["status"]])
m[2].metric("Deterioration", "—" if ev.deterioration_index is None else f"{ev.deterioration_index:.0f}/100")
m[3].metric("Overall score", "—" if ev.latest_composite is None else f"{ev.latest_composite:.0f}/100",
            delta=None if ev.composite_change is None else f"{ev.composite_change:+.0f} since first",
            delta_color="inverse")
m[4].metric("Trend (per 4 weeks)", "—" if ev.slope is None else f"{ev.slope:+.1f}", delta_color="off")
m[5].metric("GP review", reviews.at[pid, "status"].capitalize() if pid in reviews.index else "Not flagged")

if cur["status"] == sc.URGENT_SELF_REFER:
    st.error(
        f"**Red flag reported on {cur['date']}: {cur['red_flags']}.** The patient was told: *“{sc.URGENT_MESSAGE}”* "
        "Check they have been seen, then record that you contacted them.",
        icon="🚨",
    )
elif cur["status"] == sc.HUMAN_CHECK:
    st.warning("**These answers look unreliable.** A quick call to check them usually settles it.", icon="📞")

if my_actions:
    st.success("**Done this session:** " + "; ".join(f"{a['time']} {adv.GP_ACTIONS[a['action']].lower()}"
                                                     for a in my_actions))

left, right = st.columns([3, 2], gap="large")
with left:
    st.markdown("#### Why this patient is on your list")
    st.markdown("\n".join(f"- {r}" for r in cur["reasons"].split(" | ")))

# --- decision (kept beside the reasons so a GP can act without scrolling) ---------
with right:
    st.markdown("#### Your decision")
    flagged = cur["status"] == sc.FLAG_FOR_REVIEW or pid in reviews.index
    with st.form(f"decide_{pid}", clear_on_submit=True):
        options = ["confirmed", "not_confirmed"] if flagged else ["contacted", "not_confirmed"]
        decision = st.radio(
            "Outcome", options, index=None, format_func=lambda k: adv.GP_ACTIONS[k],
            help="Recording a decision never changes the hospital waiting list.",
        )
        extra = st.multiselect(
            "Also done", [k for k in adv.GP_ACTIONS if k not in ("confirmed", "not_confirmed", *options)],
            format_func=lambda k: adv.GP_ACTIONS[k], placeholder="Optional",
        )
        note = st.text_area("Note (optional)", height=80, placeholder="e.g. Spoke to patient; pain worse at night.")
        # Stacked full width so the labels fit at the larger text size; the usual action comes first.
        save_next = st.form_submit_button("Save and next →", type="primary", width="stretch")
        save = st.form_submit_button("Save and stay", width="stretch")
    if save or save_next:
        if decision is None and not extra:
            st.error("Choose an outcome, or something you've done, before saving.")
        else:
            for k in ([decision] if decision else []) + extra:
                common.record_gp_action(pid, k, note)
            nxt = scope[pos + 1] if save_next and pos < len(scope) - 1 else pid
            st.session_state["selected_patient"] = nxt
            st.toast(f"Saved for {pid}.")
            st.rerun()

# --- evidence ---------------------------------------------------------------------------
st.markdown("#### Evidence")
rc_domains = [k for k, d in bank.domains.items() if d.reliable_change]
c1, c2 = st.columns(2, gap="large")
with c1:
    pts = hist[hist["composite"].notna()]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pts["week"], y=pts["composite"], mode="lines", line=dict(color="#b1b4b6", width=2),
                             showlegend=False, hoverinfo="skip"))
    for status in sc.STATUSES:
        s_pts = pts[pts["status"] == status]
        if len(s_pts):
            fig.add_trace(go.Scatter(x=s_pts["week"], y=s_pts["composite"], mode="markers", name=common.STATUS_LABELS[status],
                                     marker=dict(size=10, color=common.STATUS_COLORS[status], line=dict(width=1, color="#505a5f"))))
    recent = pts.tail(rules.slope_max_checkins)
    if len(recent) >= rules.slope_min_checkins and recent["week"].nunique() > 1:
        k_, b_ = np.polyfit(recent["week"].astype(float), recent["composite"].astype(float), 1)
        xs = np.array([recent["week"].min(), recent["week"].max()], dtype=float)
        fig.add_trace(go.Scatter(x=xs, y=k_ * xs + b_, mode="lines", name=f"Trend: {4 * k_:+.1f} per 4 weeks",
                                 line=dict(color="#0b0c0c", dash="dash")))
    fig.add_hline(y=rules.severe_composite, line_dash="dot", line_color="#7f1d1d",
                  annotation_text=f"Severe ({rules.severe_composite:.0f})", annotation_position="bottom left")
    fig.update_yaxes(range=[0, 100], title="Overall score (0–100, higher = worse)")
    fig.update_xaxes(title="Weeks since joining the list")
    st.plotly_chart(common.label_chart(fig, "Overall score over time"), width="stretch")
with c2:
    rcis = [(bank.domains[d].label["en"], cur.get(f"rci_{d}")) for d in rc_domains]
    rcis = [(name, v) for name, v in rcis if pd.notna(v)]
    if rcis:
        names, values = zip(*rcis)
        colors = ["#d4351c" if v >= rules.rci_threshold else "#b1b4b6" for v in values]
        fig = go.Figure(go.Bar(x=values, y=names, orientation="h", marker_color=colors,
                               text=[f"{v:+.2f}" for v in values], textposition="outside", cliponaxis=False))
        fig.add_vline(x=rules.rci_threshold, line_dash="dash", line_color="#d4351c")
        lim = max(3.0, max(abs(v) for v in values) + 1.5)
        fig.update_xaxes(range=[-lim, lim], title="Change vs first check-in (RCI, positive = worse)")
        fig.update_yaxes(autorange="reversed")
        title = f"Reliable change by domain (red = beyond noise, line = {rules.rci_threshold:g})"
        st.plotly_chart(common.label_chart(fig, title), width="stretch")
    else:
        st.info("No reliable change figures: the latest check-in was a red flag, so other scoring was skipped.")

with st.expander("Domain scores: first vs latest, and every check-in"):
    first = hist[hist["composite"].notna()].head(1)
    table = pd.DataFrame({
        "Domain": [bank.domains[d].label["en"] for d in bank.domains],
        "First": [None if first.empty else first.iloc[0].get(f"domain_{d}") for d in bank.domains],
        "Latest": [cur.get(f"domain_{d}") for d in bank.domains],
    })
    table["Change"] = table["Latest"] - table["First"]
    st.dataframe(table.round(0), hide_index=True, width="stretch",
                 column_config={"Change": st.column_config.NumberColumn(format="%+d")})
    log = hist[["date", "status", "composite", "deterioration_index", "slope", "reasons"]].rename(columns={
        "date": "Date", "status": "Status", "composite": "Overall", "deterioration_index": "Index", "slope": "Trend",
        "reasons": "Reasons"})
    st.dataframe(log.round(1), hide_index=True, width="stretch")

# --- advocate -----------------------------------------------------------------------------
st.markdown("#### Advocate for this patient")
st.caption(
    "A drafted letter asking the hospital team to review this patient's clinical priority, filled in with the "
    "evidence above. Edit it, then download or copy it. The hospital clinicians decide; this portal never changes "
    "the waiting list."
)
confirmed = any(a["action"] == "confirmed" for a in my_actions) or (pid in reviews.index and reviews.at[pid, "status"] == "confirmed")
notes = " ".join(a["note"] for a in my_actions if a["note"])
draft = adv.hospital_letter(ev, {**p.to_dict(), "patient_id": pid}, rules, gp_name=gp_name,
                            practice="" if practice == common.ALL_PRACTICES else practice,
                            gp_note=notes, gp_confirmed=confirmed, today=common.today())
letter_tab, note_tab = st.tabs(["Letter to the hospital", "Note for your clinical record"])
with letter_tab:
    if not confirmed:
        st.caption("Tip: confirm the deterioration first, and the letter will say you agree it is meaningful.")
    key = f"letter_{pid}_{hash(draft)}"  # a new draft (e.g. after a decision) replaces the old text
    text = st.text_area("Letter", draft, height=420, key=key, label_visibility="collapsed")
    d1, d2, _ = st.columns([1.2, 1.4, 2])
    d1.download_button("Download letter", text, file_name=f"priority-review-{pid}.txt", mime="text/plain",
                       width="stretch")
    if d2.button("Mark as sent to hospital", width="stretch",
                 disabled=any(a["action"] == "priority_request" for a in my_actions)):
        common.record_gp_action(pid, "priority_request", "Priority review letter sent.")
        st.toast("Recorded: priority review requested.")
        st.rerun()
with note_tab:
    st.caption("Copy this into your clinical system (copy button at the top right).")
    st.code(adv.record_note(ev, rules, [a["action"] for a in my_actions], notes), language=None, wrap_lines=True)

common.page_footer()
