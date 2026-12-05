"""GP Summary: the ranked review queue, then one page per patient.

The queue is ordered by review_queue_rank(): deterioration index, then weeks
waited. Deprivation is never an input. For each patient it shows the scoring
engine's reasons, the reliable change index (RCI) per domain and the composite
score trend. A GP decision updates the review item only: nothing here changes
anyone's position on the hospital waiting list.
"""

import common
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import scoring as sc

common.page_header(
    "Waiting-list flags",
    "Your review queue, then one page per flagged patient on a hospital waiting list. Your decision updates the "
    "review item only. It never changes anyone's place on the hospital waiting list.",
)

bank = common.bank()
rules = common.scoring_rules()
data = common.current_data()
patients = data["patients"].set_index("patient_id")
latest = common.latest_classifications(data).set_index("patient_id")
reviews = data["reviews"].set_index("patient_id")

# --- the queue -------------------------------------------------------------
queue = common.gp_queue(data)
st.subheader(f"Review queue ({len(queue)} pending)")
st.caption(
    "Ranked by deterioration index, then weeks waited. **Deprivation, age, sex and Trust are never used for "
    "ranking.** This order is only the order you review in; it does not change the hospital waiting list."
)
live_ids = set(data["classifications"].loc[data["classifications"]["live"], "patient_id"])
queue_table = pd.DataFrame(
    [
        {
            "Rank": i,
            "Patient": e.patient_id + (" (new)" if e.patient_id in live_ids else ""),
            "Specialty": bank.specialties[patients.at[e.patient_id, "specialty"]].label["en"],
            "Deterioration index": round(e.deterioration_index),
            "Weeks waited": e.weeks_waited,
            # The first reason is the threshold sentence (same on every row); the next one is the clinical signal.
            "Main signal": (latest.at[e.patient_id, "reasons"].split(" | ") + [""])[1],
        }
        for i, e in enumerate(queue, start=1)
    ]
)
if queue_table.empty:
    st.write("No pending reviews.")
else:
    st.dataframe(
        queue_table, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(queue_table)),
        column_config={"Deterioration index": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d")},
    )

urgent = latest[latest["status"] == sc.URGENT_SELF_REFER]
if len(urgent):
    with st.expander(f"🚨 {len(urgent)} patient(s) reported a red flag and were told to seek care today"):
        st.write("These patients were shown: *“" + sc.URGENT_MESSAGE + "”* They are not in the queue above.")
        st.dataframe(
            urgent.reset_index()[["patient_id", "specialty", "date", "red_flags"]].rename(
                columns={"patient_id": "Patient", "specialty": "Specialty", "date": "Reported", "red_flags": "Red flag"}
            ),
            hide_index=True, width="stretch",
        )

# --- choose a patient --------------------------------------------------------
st.divider()
interesting = latest[latest["status"].isin([sc.FLAG_FOR_REVIEW, sc.HUMAN_CHECK, sc.URGENT_SELF_REFER, sc.MONITOR])]
order = [e.patient_id for e in queue] + [p for p in interesting.index if p not in {e.patient_id for e in queue}]


def option_label(pid: str) -> str:
    status = common.STATUS_LABELS[latest.at[pid, "status"]]
    rev = f" · review {reviews.at[pid, 'status']}" if pid in reviews.index else ""
    return f"{pid} · {bank.specialties[patients.at[pid, 'specialty']].label['en']} · {status}{rev}"


pid = st.selectbox("Patient (queue first, then others needing attention)", order, format_func=option_label)
p, cur = patients.loc[pid], latest.loc[pid]
hist = data["classifications"][data["classifications"]["patient_id"] == pid].sort_values("week", kind="stable")

st.subheader(f"Patient {pid}")
st.caption(
    f"{bank.specialties[p['specialty']].label['en']} · {p['trust']} Trust · {p['sex']}, {p['age']} · checks in by "
    f"{p['channel']} · joined the list {p['date_added']}"
)
m = st.columns(3) + st.columns(3)  # two rows of three, so every box has room
m[0].metric("Weeks waited", int(p["weeks_waited"]))
m[1].metric("Status", common.STATUS_SHORT[cur["status"]], help=common.STATUS_LABELS[cur["status"]])
m[2].metric("Deterioration index", "—" if pd.isna(cur["deterioration_index"]) else f"{cur['deterioration_index']:.0f}/100")
m[3].metric("Composite score", "—" if pd.isna(cur["composite"]) else f"{cur['composite']:.0f}/100")
m[4].metric("Trend (per 4 weeks)", "—" if pd.isna(cur["slope"]) else f"{cur['slope']:+.1f}", delta_color="off")
m[5].metric("GP review", reviews.at[pid, "status"] if pid in reviews.index else "—")

st.markdown("**Why (from the scoring engine):**")
st.markdown("\n".join(f"- {r}" for r in cur["reasons"].split(" | ")))

# --- RCI and trend -----------------------------------------------------------
rc_domains = [k for k, d in bank.domains.items() if d.reliable_change]
left, right = st.columns([1, 1], gap="large")
with left:
    rcis = [(bank.domains[d].label["en"], cur.get(f"rci_{d}")) for d in rc_domains]
    rcis = [(name, v) for name, v in rcis if pd.notna(v)]
    if rcis:
        names, values = zip(*rcis)
        colors = ["#d4351c" if v >= rules.rci_threshold else "#b1b4b6" for v in values]
        fig = go.Figure(go.Bar(x=values, y=names, orientation="h", marker_color=colors,
                               text=[f"{v:+.2f}" for v in values], textposition="outside", cliponaxis=False))
        fig.add_vline(x=rules.rci_threshold, line_dash="dash", line_color="#d4351c")
        lim = max(3.0, max(abs(v) for v in values) + 1.5)
        fig.update_xaxes(range=[-lim, lim], title="RCI vs baseline (positive = worse)")
        fig.update_yaxes(autorange="reversed")
        title = f"Reliable change by domain (red = reliably worse, dashed line = {rules.rci_threshold:g})"
        st.plotly_chart(common.label_chart(fig, title), width="stretch")
    else:
        st.info("No RCI: this check-in was a red flag, so other scoring was skipped.")

with right:
    pts = hist[hist["composite"].notna()]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pts["week"], y=pts["composite"], mode="lines", line=dict(color="#cbd5e1", width=2),
                             showlegend=False, hoverinfo="skip"))
    for status in sc.STATUSES:
        s_pts = pts[pts["status"] == status]
        if len(s_pts):
            fig.add_trace(go.Scatter(x=s_pts["week"], y=s_pts["composite"], mode="markers", name=common.STATUS_LABELS[status],
                                     marker=dict(size=10, color=common.STATUS_COLORS[status], line=dict(width=1, color="#475569"))))
    recent = pts.tail(rules.slope_max_checkins)
    if len(recent) >= rules.slope_min_checkins and recent["week"].nunique() > 1:
        k, b = np.polyfit(recent["week"].astype(float), recent["composite"].astype(float), 1)
        xs = np.array([recent["week"].min(), recent["week"].max()], dtype=float)
        fig.add_trace(go.Scatter(x=xs, y=k * xs + b, mode="lines", name=f"Trend: {4 * k:+.1f} per 4 weeks",
                                 line=dict(color="#0b0c0c", dash="dash")))
    fig.add_hline(y=rules.severe_composite, line_dash="dot", line_color="#7f1d1d",
                  annotation_text=f"Severe ({rules.severe_composite:.0f})", annotation_position="bottom left")
    fig.update_yaxes(range=[0, 100], title="Composite score (0–100, higher = worse)")
    fig.update_xaxes(title="Weeks since joining the list")
    st.plotly_chart(common.label_chart(fig, "Composite score over time"), width="stretch")

with st.expander("Domain scores: first scored check-in vs latest (0–100, higher = worse)"):
    first = hist[hist["composite"].notna()].head(1)
    table = pd.DataFrame({
        "Domain": [bank.domains[d].label["en"] for d in bank.domains],
        "First": [None if first.empty else first.iloc[0].get(f"domain_{d}") for d in bank.domains],
        "Latest": [cur.get(f"domain_{d}") for d in bank.domains],
    })
    st.dataframe(table.round(0), hide_index=True, width="stretch")

# --- decision --------------------------------------------------------------
st.divider()
st.markdown("### Your review")
if pid not in reviews.index:
    st.caption("This patient has no GP review item (they have not been flagged for review).")
else:
    st.caption("Recording a decision updates this review item only. **Hospital waiting-list position is never changed by WaitWatch.**")
    b1, b2, b3 = st.columns(3)
    if b1.button("Confirm deterioration", type="primary"):
        common.set_review_status(pid, fl.REVIEW_CONFIRMED)
        st.rerun()
    if b2.button("Not confirmed"):
        common.set_review_status(pid, fl.REVIEW_NOT_CONFIRMED)
        st.rerun()
    if b3.button("Reset to pending"):
        common.set_review_status(pid, fl.REVIEW_PENDING)
        st.rerun()

with st.expander("Full check-in log"):
    log = hist[["week", "date", "status", "composite", "slope", "deterioration_index", "reasons"]].copy()
    st.dataframe(log.round(1), hide_index=True, width="stretch")

common.page_footer()
