"""Shared helpers for the Streamlit pages.

Importing this module also puts the repo root on sys.path, so pages can
`import waitwatch` without installing the package. Every page should do
`import common` before importing anything from waitwatch.

This is the GP-facing site: every page is for practice staff. The
waiting-list pages use the multi-specialty sample and the v2 scoring engine
(waitwatch/scoring.py); the Simulation page still uses the original
orthopaedic model and imports what it needs directly. Demo state (GP
decisions) lives in st.session_state for the browser session. Nothing is
saved to disk.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

import govstyle  # noqa: E402

from waitwatch import flagging as fl  # noqa: E402  (review statuses: pending / confirmed / not confirmed)
from waitwatch import scoring as sc  # noqa: E402
from waitwatch import health_check as hc  # noqa: E402
from waitwatch.config import load_settings  # noqa: E402
from waitwatch.question_bank import QuestionBank, load_question_bank  # noqa: E402
from waitwatch.synthetic import classifications_frame, classify_patient_history, generate_multispecialty_dataset  # noqa: E402

SYNTHETIC_LABEL = "Synthetic data — illustrative only"

# Restrained palette used on every page
COLOR_ON = "#1d70b8"  # check-ins ON / primary
COLOR_OFF = "#b1b4b6"  # check-ins OFF / secondary
STATUS_COLORS = {
    sc.URGENT_SELF_REFER: "#7f1d1d",
    sc.FLAG_FOR_REVIEW: "#d4351c",
    sc.HUMAN_CHECK: "#f47738",
    sc.MONITOR: "#5694ca",
    sc.STABLE: "#dee0e2",
}
STATUS_LABELS = {
    sc.URGENT_SELF_REFER: "Urgent: told to seek care today",
    sc.FLAG_FOR_REVIEW: "Flag for GP review",
    sc.HUMAN_CHECK: "Human check",
    sc.MONITOR: "Monitor",
    sc.STABLE: "Stable",
}
STATUS_SHORT = {
    sc.URGENT_SELF_REFER: "Urgent",
    sc.FLAG_FOR_REVIEW: "Flagged",
    sc.HUMAN_CHECK: "Check",
    sc.MONITOR: "Monitor",
    sc.STABLE: "Stable",
}
REVIEW_COLORS = {
    fl.REVIEW_PENDING: "#b1b4b6",
    fl.REVIEW_CONFIRMED: "#d4351c",
    fl.REVIEW_NOT_CONFIRMED: "#1d70b8",
}


def settings() -> dict:
    """Return the parsed config/settings.yaml."""
    return load_settings()


def bank() -> QuestionBank:
    """Return the question bank from config/questionnaire.yaml."""
    return load_question_bank()


def scoring_rules() -> sc.ScoringRules:
    """Return the v2 scoring rules built from settings."""
    return sc.ScoringRules.from_settings(settings())


def page_header(title: str, subtitle: str | None = None, notice: str | None = None) -> None:
    """Set the page title and show the service header and prototype banner that every page carries.

    `notice` adds a page-specific information box under the title (used by the health-check pages).
    """
    st.set_page_config(page_title=f"{title} · WaitWatch NI (prototype)", page_icon="🩺", layout="wide")
    govstyle.header()
    st.title(title)
    if subtitle:
        st.html(f'<p class="gov-lead">{subtitle}</p>')
    if notice:
        st.info(notice)


def page_footer() -> None:
    """Show the footer (urgent-help numbers and prototype notices). Call at the end of every page."""
    govstyle.footer()


def label_chart(fig: go.Figure, title: str | None = None) -> go.Figure:
    """Add the "Synthetic data — illustrative only" label (and an optional title) to a plotly chart."""
    fig.add_annotation(
        text=SYNTHETIC_LABEL,
        xref="paper",
        yref="paper",
        x=1,
        y=1.0,
        yshift=28,
        xanchor="right",
        showarrow=False,
        font=dict(size=14, color="#505a5f"),
    )
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=20, color="#0b0c0c")) if title else None,
        font=dict(family="Arial, Helvetica, sans-serif", size=16, color="#0b0c0c"),  # large, clear chart text
        hoverlabel=dict(font_size=16),
        margin=dict(t=80, l=10, r=10, b=10),
        legend=dict(orientation="h", yanchor="top", y=-0.25, x=0, font=dict(size=16)),  # below the x-axis title
    )
    axis_text = dict(tickfont=dict(size=15, color="#0b0c0c"), title_font=dict(size=16, color="#0b0c0c"))
    fig.update_xaxes(**axis_text)
    fig.update_yaxes(**axis_text)
    fig.update_annotations(font_size=15)
    fig.layout.annotations[-1].font.update(size=14, color="#505a5f")  # keep the synthetic label a little smaller
    return fig


def today() -> date:
    """'Today' in the synthetic world (settings: synthetic.as_of_date)."""
    return date.fromisoformat(str(settings()["synthetic"]["as_of_date"]))


# ---------------------------------------------------------------------------
# Data: the cached synthetic sample plus anything submitted in this session
# ---------------------------------------------------------------------------


@st.cache_data(show_spinner="Generating synthetic patients…")
def base_data() -> dict:
    """The seeded multi-specialty synthetic sample (same every time for the same seed)."""
    return generate_multispecialty_dataset()


def _state() -> dict:
    ss = st.session_state
    ss.setdefault("live_checkins", [])  # check-ins added in this session (no page adds any yet)
    ss.setdefault("review_status", {})  # patient_id -> status set on the GP page
    return ss


def set_review_status(patient_id: str, status: str) -> None:
    """Record a GP decision for this session. It updates the review item only, never queue position."""
    if status not in fl.REVIEW_STATUSES:
        raise ValueError(status)
    _state()["review_status"][patient_id] = status


def current_data() -> dict:
    """The synthetic sample with this session's check-ins and GP decisions applied.

    Patients with new check-ins are re-scored with the v2 engine. A newly
    flagged patient gets a "pending" GP review item.
    """
    base = base_data()
    ss = _state()
    patients = base["patients"]
    checkins = base["checkins"].assign(live=False)
    classifications = base["classifications"].assign(live=False)
    reviews = base["reviews"].assign(live=False)

    if ss["live_checkins"]:
        live = pd.DataFrame(ss["live_checkins"])
        checkins = pd.concat([checkins, live], ignore_index=True)
        touched = set(live["patient_id"])
        spec = patients.set_index("patient_id")["specialty"]
        b, rules = bank(), scoring_rules()
        results = []
        for pid in sorted(touched):
            rows = checkins[checkins["patient_id"] == pid].sort_values(["week", "live"], kind="stable")
            for idx, c in classify_patient_history(rows, spec[pid], b, rules):
                results.append((pid, int(checkins.at[idx, "week"]), checkins.at[idx, "date"], c))
        rescored = classifications_frame(results, b)
        rescored["live"] = False
        # Live check-ins sort last, so a patient's classifications beyond their base count are this session's.
        for pid in touched:
            n_old = int(base["classifications"]["patient_id"].eq(pid).sum())
            mask = rescored["patient_id"].eq(pid)
            rescored.loc[rescored[mask].index[n_old:], "live"] = True
        classifications = pd.concat(
            [classifications[~classifications["patient_id"].isin(touched)], rescored], ignore_index=True
        )
        already = set(reviews["patient_id"])
        first_flags = rescored[(rescored["status"] == sc.FLAG_FOR_REVIEW) & ~rescored["patient_id"].isin(already)]
        first_flags = first_flags.groupby("patient_id").head(1)
        if len(first_flags):
            new_reviews = first_flags[["patient_id", "date", "deterioration_index"]].rename(columns={"date": "created"})
            reviews = pd.concat([reviews, new_reviews.assign(status=fl.REVIEW_PENDING, live=True)], ignore_index=True)

    if ss["review_status"]:
        overrides = reviews["patient_id"].map(ss["review_status"])
        reviews = reviews.assign(status=overrides.fillna(reviews["status"]))

    return {
        "patients": patients,
        "checkins": checkins,
        "classifications": classifications,
        "reviews": reviews,
        "specialty_mix_source": base["specialty_mix_source"],
    }


def latest_classifications(data: dict) -> pd.DataFrame:
    """Each patient's most recent classification, joined to their patient record."""
    c = data["classifications"].sort_values(["patient_id", "week"], kind="stable")
    latest = c.groupby("patient_id").tail(1)
    return latest.merge(data["patients"], on="patient_id", how="left")


def gp_queue(data: dict) -> list[sc.QueueEntry]:
    """Patients currently flagged whose GP review is still pending, ranked by review_queue_rank().

    Only clinical deterioration and weeks waited go in: QueueEntry has no
    deprivation field.
    """
    latest = latest_classifications(data)
    review_status = data["reviews"].set_index("patient_id")["status"]
    entries = [
        sc.QueueEntry(r.patient_id, r.status, float(r.deterioration_index), int(r.weeks_waited))
        for r in latest.itertuples(index=False)
        if review_status.get(r.patient_id, fl.REVIEW_PENDING) == fl.REVIEW_PENDING
    ]
    return sc.review_queue_rank(entries)


# ---------------------------------------------------------------------------
# Health check reports (the GP inbox)
# ---------------------------------------------------------------------------

BAND_STYLE = {"mild": st.success, "moderate": st.info, "significant": st.warning, "severe": st.error}
BAND_COLOR = {"mild": "green", "moderate": "blue", "significant": "orange", "severe": "red"}


@st.cache_data(show_spinner=False)
def health_reports() -> list[dict]:
    """Every health check in the inbox (synthetic in this prototype), newest first, already scored."""
    return [
        {"ref": sub.ref, "received": sub.received, "report": hc.score(sub.answers, settings())}
        for sub in hc.synthetic_submissions(settings())
    ]


def show_health_report(r: hc.Report, key: str) -> None:
    """Render a health-check report for the GP: score, suggested action, key facts and the top 3 possible conditions."""
    for msg in r.urgent:
        st.error(f"**Urgent:** {msg}", icon="🚨")

    c1, c2 = st.columns([1, 2])
    with c1:
        st.metric("Severity score", f"{r.score}/100")
        st.markdown(f":{BAND_COLOR[r.band]}-badge[{hc.BAND_LABELS[r.band]}]")
        st.progress(r.score / 100)
    with c2:
        BAND_STYLE[r.band](f"**{hc.BAND_LABELS[r.band]}. Suggested action:** {r.advice}")

    a = r.answers
    left, right = st.columns(2)
    with left:
        st.markdown("##### Key information")
        prior = [hc.catalog()["prior_conditions"][k] for k in a.prior_conditions]
        if a.other_conditions.strip():
            prior.append(a.other_conditions.strip())
        st.markdown(
            "\n".join(
                [
                    f"- **Pain:** {a.pain}/10 · **How long:** {hc.DURATION[a.duration]}",
                    f"- **Daily life:** {hc.IMPACT[a.impact]}",
                    f"- **Age:** {a.age} · **Gender:** {a.gender} · **BMI:** {r.bmi if r.bmi else 'not given'}",
                    f"- **Prior conditions:** {', '.join(prior) if prior else 'none'}",
                    f"- **Lifestyle:** {hc.ACTIVITY[a.activity].split(' (')[0]}; "
                    f"{hc.SMOKING[a.smoking].lower()}; alcohol: {hc.ALCOHOL[a.alcohol].split(' (')[0].lower()}",
                    f"- **Symptoms:** {', '.join(r.symptoms) if r.symptoms else 'none listed'}",
                ]
            )
        )
        if r.symptoms_from_text:
            st.caption("Picked up from the patient's free text: " + ", ".join(r.symptoms_from_text))
        for label, text in [
            ("Effect on work and life", a.impact_details),
            ("Symptoms in the patient's words", a.other_symptoms),
            ("Other habits", a.other_habits),
            ("Notes", a.notes),
        ]:
            if text.strip():
                st.markdown(f"**{label}:** {text.strip()}")
    with right:
        st.markdown("##### How the score adds up")
        mx = settings()["health_check"]["max_points"]
        names = {"pain": "Pain", "symptoms": "Symptoms", "impact": "Effect on daily life", "duration": "How long",
                 "risk": "Risk factors"}
        st.dataframe(
            pd.DataFrame(
                [{"Part": names[k], "Points": v, "Out of": mx[k]} for k, v in r.parts.items()]
            ),
            hide_index=True,
            width="stretch",
        )
        if r.red_flags and r.score > sum(r.parts.values()):
            st.caption(f"Raised to {r.score} because of: {', '.join(r.red_flags).lower()}.")
        if r.risk_factors:
            st.caption("Risk factors counted: " + ", ".join(r.risk_factors))

    st.markdown("##### Top 3 possible conditions to consider")
    if not r.conditions:
        st.write("No condition in the table matched well enough. Assess clinically.")
    cols = st.columns(3)
    for col, (i, c) in zip(cols, enumerate(r.conditions, 1)):
        with col.container(border=True):
            st.markdown(f"**{i}. {c.name}**")
            st.progress(c.match, text=f"{round(c.match * 100)}% match")
            st.write(c.about)
            st.markdown(f"**Usual route:** {c.see}")
            for reason in c.reasons:
                st.caption(reason)

    st.download_button(
        "Download this report",
        hc.report_text(r),
        file_name="health-check-report.md",
        mime="text/markdown",
        key=f"download_{key}",
    )
    st.caption(hc.DISCLAIMER)


# ---------------------------------------------------------------------------
# GP portal: who the GP is, what they have done, and their worklist
# ---------------------------------------------------------------------------

from datetime import datetime  # noqa: E402

from waitwatch.advocacy import GP_ACTIONS  # noqa: E402

ALL_PRACTICES = "All practices"
REVIEW_PAGE = "pages/2_GP_Summary.py"

PRIORITY = {  # worklist order and labels
    sc.URGENT_SELF_REFER: (1, "Urgent: red flag"),
    sc.FLAG_FOR_REVIEW: (2, "Review: deteriorating"),
    sc.HUMAN_CHECK: (3, "Check answers"),
    sc.MONITOR: (4, "Monitor"),
}


def gp_context() -> tuple[str, str]:
    """The GP's practice and name, chosen once in the sidebar and kept for the session."""
    practices = [ALL_PRACTICES, *settings()["synthetic_v2"]["gp_practices"]]
    ss = st.session_state
    ss.setdefault("gp_practice", practices[1])
    ss.setdefault("gp_name", "")
    # Streamlit forgets a widget's value when you switch pages, so the real values live under
    # "gp_practice"/"gp_name" and the widgets (keys starting "_w_") are re-seeded from them on every page.
    ss["_w_gp_practice"], ss["_w_gp_name"] = ss["gp_practice"], ss["gp_name"]

    def keep(name: str) -> None:
        ss[name] = ss[f"_w_{name}"]

    with st.sidebar:
        st.markdown("### Your details")
        st.selectbox("Your practice", practices, key="_w_gp_practice", on_change=keep, args=("gp_practice",),
                     help="The worklist shows patients registered with this practice.")
        st.text_input("Your name (for letters)", key="_w_gp_name", on_change=keep, args=("gp_name",),
                      placeholder="Dr A. Example")
        done = len(gp_actions())
        st.caption(f"{done} action{'s' if done != 1 else ''} recorded this session.")
    return st.session_state["gp_practice"], st.session_state["gp_name"]


def record_gp_action(patient_id: str, action: str, note: str = "") -> None:
    """Log something the GP did for a patient. Confirm / not confirmed also update the review item.

    Nothing here changes anyone's place on the hospital waiting list.
    """
    if action not in GP_ACTIONS:
        raise ValueError(action)
    st.session_state.setdefault("gp_actions", []).append(
        {"time": datetime.now().strftime("%H:%M"), "patient_id": patient_id, "action": action, "note": note.strip()}
    )
    if action == "confirmed":
        set_review_status(patient_id, fl.REVIEW_CONFIRMED)
    elif action == "not_confirmed":
        set_review_status(patient_id, fl.REVIEW_NOT_CONFIRMED)


def gp_actions(patient_id: str | None = None) -> list[dict]:
    """Actions recorded this session, oldest first (optionally for one patient)."""
    acts = st.session_state.get("gp_actions", [])
    return [a for a in acts if patient_id is None or a["patient_id"] == patient_id]


def worklist(data: dict, practice: str, include_monitor: bool = False, include_done: bool = False) -> pd.DataFrame:
    """Everyone who needs the GP's attention, most urgent first.

    Order: red flags, then flagged patients in review-queue order (deterioration
    index, then weeks waited: deprivation is never used), then answers to check,
    then (optionally) patients to monitor. A patient is "done" once the GP has
    recorded an action this session, or their review item has a decision.
    """
    latest = latest_classifications(data)
    if practice != ALL_PRACTICES:
        latest = latest[latest["gp_practice"] == practice]
    review_status = data["reviews"].set_index("patient_id")["status"]
    acted = {a["patient_id"] for a in gp_actions()}
    queue_rank = {e.patient_id: i for i, e in enumerate(sc.review_queue_rank(
        sc.QueueEntry(r.patient_id, r.status, float(r.deterioration_index or 0), int(r.weeks_waited))
        for r in latest.itertuples(index=False)
    ))}
    # Change in the composite score since each patient's previous scored check-in.
    scored = data["classifications"][data["classifications"]["composite"].notna()].sort_values(["patient_id", "week"])
    last_two = scored.groupby("patient_id")["composite"].apply(lambda s: s.iloc[-1] - s.iloc[-2] if len(s) > 1 else None)

    rows = []
    for r in latest.itertuples(index=False):
        if r.status not in PRIORITY or (r.status == sc.MONITOR and not include_monitor):
            continue
        decided = review_status.get(r.patient_id, fl.REVIEW_PENDING) != fl.REVIEW_PENDING
        done = r.patient_id in acted or (r.status == sc.FLAG_FOR_REVIEW and decided)
        if done and not include_done:
            continue
        reasons = str(r.reasons).split(" | ")
        signal = reasons[1] if r.status in (sc.FLAG_FOR_REVIEW, sc.MONITOR) and len(reasons) > 1 else reasons[0]
        mine = gp_actions(r.patient_id)
        rows.append({
            "patient_id": r.patient_id,
            "order": (PRIORITY[r.status][0], queue_rank.get(r.patient_id, 10**6), -int(r.weeks_waited)),
            "Priority": PRIORITY[r.status][1],
            "Patient": r.patient_id,
            "Age / sex": f"{r.age} {str(r.sex)[0].upper()}",
            "Specialty": bank().specialties[r.specialty].label["en"].split(" (")[0],
            "Weeks waited": int(r.weeks_waited),
            "Index": None if pd.isna(r.deterioration_index) else round(float(r.deterioration_index)),
            "Change": None if pd.isna(last_two.get(r.patient_id)) else round(float(last_two.get(r.patient_id))),
            "Last check-in": r.date,
            "Why": signal,
            "Your status": GP_ACTIONS[mine[-1]["action"]] if mine else (
                f"Review {review_status.get(r.patient_id)}" if decided else "To do"),
            "Practice": r.gp_practice,
        })
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return out.sort_values("order", kind="stable").drop(columns="order").reset_index(drop=True)


def open_patient(patient_id: str) -> None:
    """Go to the patient review page for this patient."""
    st.session_state["selected_patient"] = patient_id
    st.switch_page(REVIEW_PAGE)
