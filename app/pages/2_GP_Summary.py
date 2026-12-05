"""GP Summary: one page per flagged patient.

Shows the score trend, change from baseline and weeks waited, and lets the
GP mark the review item confirmed or not confirmed. A review NEVER changes
the patient's position on the waiting list.
"""

import common
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from waitwatch import flagging as fl
from waitwatch import questionnaire as q

common.page_header(
    "Waiting-list flags",
    "One page per flagged patient on a hospital waiting list. Your decision updates the review item only. It never changes queue position.",
)

data = common.current_data()
patients = data["patients"].set_index("patient_id")
reviews = data["reviews"]
s = common.settings()
drop, absolute = s["flagging"]["drop_threshold"], s["flagging"]["absolute_threshold"]

if reviews.empty:
    st.write("No flagged patients.")
    st.stop()

# --- choose a patient ------------------------------------------------------
f1, f2, f3 = st.columns([1, 1, 2])
status_filter = f1.selectbox("Review status", ["pending", "confirmed", "not confirmed", "all"])
trust_filter = f2.selectbox("Trust", ["All"] + sorted(patients["trust"].unique()))
shown = reviews if status_filter == "all" else reviews[reviews["status"] == status_filter]
if trust_filter != "All":
    shown = shown[shown["patient_id"].map(patients["trust"]) == trust_filter]
# Patients flagged in this session first, then most recent flags.
shown = shown.sort_values(["live", "created"], ascending=[False, False])
if shown.empty:
    st.write("No review items match these filters.")
    st.stop()


def option_label(pid: str) -> str:
    r = shown.set_index("patient_id").loc[pid]
    new = " · NEW this session" if r["live"] else ""
    return f"{pid} · flagged {r['created']} · {r['status']}{new}"


pid = f3.selectbox(f"Flagged patient ({len(shown)})", list(shown["patient_id"]), format_func=option_label)
review = reviews.set_index("patient_id").loc[pid]
p = patients.loc[pid]
hist = data["checkins"][data["checkins"]["patient_id"] == pid].sort_values("date", kind="stable")
dec = data["decisions"][data["decisions"]["patient_id"] == pid].sort_values("date", kind="stable")
answered = hist[hist["answered"]]
latest = answered.iloc[-1] if len(answered) else None
weeks_waited = (common.today() - p["date_added"]).days // 7

# --- headline ---------------------------------------------------------------
st.subheader(f"Patient {pid}")
st.caption(
    f"{p['specialty'].capitalize()} · {p['trust']} Trust · deprivation quintile {p['deprivation_quintile']} "
    f"(1 = most deprived) · checks in by {p['channel']}"
)
m = st.columns(6)
m[0].metric("Age", int(p["age"]))
m[1].metric("Weeks waited", weeks_waited)
m[2].metric("Baseline score", f"{p['baseline_score']}/48")
latest_score = int(latest["score"]) if latest is not None else None
m[3].metric("Latest score", f"{latest_score}/48" if latest_score is not None else "—")
change = latest_score - int(p["baseline_score"]) if latest_score is not None else None
m[4].metric("Change from baseline", f"{change:+d}" if change is not None else "—", delta_color="off")
m[5].metric("Review status", review["status"])

reasons = [fl.REASON_TEXT[r] for r in str(review["reasons"]).split(";") if r]
st.markdown("**Why flagged:** " + "; ".join(reasons) + f" (first flagged {review['created']}).")

# Plain-language summary, built from a fixed template (no AI).
n_offered = int(hist["scheduled"].sum())
n_missed = int((hist["scheduled"] & ~hist["answered"]).sum())
n_extra = int((~hist["scheduled"]).sum())
summary = (
    f"This patient joined the {p['specialty']} waiting list {weeks_waited} weeks ago with a function score of "
    f"{p['baseline_score']} out of 48 (higher is better). "
    + (f"Their latest score is {latest_score}, a change of {change:+d} points. " if latest_score is not None else "")
    + f"They were offered {n_offered} scheduled check-ins and missed {n_missed}"
    + (f", and sent {n_extra} extra report(s)" if n_extra else "")
    + ". Please review whether their condition has meaningfully worsened."
)
st.info(summary)

# --- score trend -----------------------------------------------------------
left, right = st.columns([3, 2])
with left:
    fig = go.Figure()
    base_date = p["date_added"]
    fig.add_trace(
        go.Scatter(
            x=[base_date] + list(answered["date"]),
            y=[p["baseline_score"]] + list(answered["score"].astype(int)),
            mode="lines",
            line=dict(color="#cbd5e1", width=2),
            showlegend=False,
            hoverinfo="skip",
        )
    )
    scored = dec[dec["score"].notna()]
    for outcome, label in [(fl.NO_ACTION, "No action"), (fl.HUMAN_REVIEW, "Human review"), (fl.FLAG, "Flag")]:
        pts = scored[scored["outcome"] == outcome]
        if len(pts):
            fig.add_trace(
                go.Scatter(
                    x=pts["date"],
                    y=pts["score"],
                    mode="markers",
                    name=label,
                    marker=dict(size=10, color=common.OUTCOME_COLORS[outcome]),
                )
            )
    fig.add_trace(
        go.Scatter(
            x=[base_date], y=[p["baseline_score"]], mode="markers", name="Baseline",
            marker=dict(size=12, symbol="diamond", color=common.OUTCOME_COLORS["baseline"]),
        )
    )
    fig.add_hline(y=p["baseline_score"] - drop, line_dash="dash", line_color="#d4351c",
                  annotation_text=f"Baseline − {drop}", annotation_position="bottom left")
    fig.add_hline(y=absolute, line_dash="dot", line_color="#7f1d1d",
                  annotation_text=f"Absolute threshold ({absolute})", annotation_position="bottom left")
    for d in dec[dec["outcome"] == fl.MISSING]["date"]:
        fig.add_vline(x=d, line_color="#e2e8f0", line_width=1)
    fig.update_yaxes(range=[0, 48], title="Function score (0–48, higher = better)")
    fig.update_xaxes(title=None)
    st.plotly_chart(common.label_chart(fig, "Score trend (faint vertical lines = missed check-ins)"), width="stretch")

with right:
    st.markdown("**Item answers: baseline vs latest** (4 = no difficulty)")
    if latest is not None:
        base_row = data["baselines"].set_index("patient_id").loc[pid]
        table = pd.DataFrame(
            {
                "Activity": [item.text["en"] for item in q.ITEMS],
                "Baseline": [int(base_row[item.key]) for item in q.ITEMS],
                "Latest": [int(latest[item.key]) for item in q.ITEMS],
            }
        )
        table["Change"] = table["Latest"] - table["Baseline"]
        small = st.column_config.NumberColumn(width="small")
        st.dataframe(
            table,
            hide_index=True,
            width="stretch",
            height=460,
            column_config={"Baseline": small, "Latest": small, "Change": st.column_config.NumberColumn(
                width="small", format="%+d")},
        )

# --- decision --------------------------------------------------------------
st.divider()
st.markdown("### Your review")
st.caption("Recording a decision updates this review item only. **Queue position is never changed by WaitWatch.**")
b1, b2, b3, _ = st.columns([1, 1, 1, 3])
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
    log = dec[["date", "scheduled", "score", "outcome", "reasons", "change_from_baseline"]].copy()
    log["scheduled"] = log["scheduled"].map({True: "scheduled", False: "extra"})
    st.dataframe(log, hide_index=True, width="stretch")

common.page_footer()
