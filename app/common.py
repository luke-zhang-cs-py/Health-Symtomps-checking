"""Shared helpers for the Streamlit pages.

Importing this module also puts the repo root on sys.path, so pages can
`import waitwatch` without installing the package. Every page should do
`import common` before importing anything from waitwatch.

The site has pages for patients (health check, waiting-list check-in) and
pages for GP practice staff. Demo state lives in st.session_state, so a
check-in or health check sent on a patient page shows up on the GP pages in
the same browser session. Nothing is saved to disk.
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

from waitwatch import flagging as fl  # noqa: E402
from waitwatch import health_check as hc  # noqa: E402
from waitwatch import questionnaire as q  # noqa: E402
from waitwatch.config import load_settings  # noqa: E402
from waitwatch.synthetic import generate_dataset, run_flagging  # noqa: E402

SYNTHETIC_LABEL = "Synthetic data — illustrative only"

# Restrained palette used on every page
COLOR_ON = "#1d70b8"  # check-ins ON / primary
COLOR_OFF = "#b1b4b6"  # check-ins OFF / secondary
OUTCOME_COLORS = {
    fl.FLAG: "#d4351c",
    fl.HUMAN_REVIEW: "#f47738",
    fl.NO_ACTION: "#1d70b8",
    "baseline": "#0b0c0c",
}
STATUS_COLORS = {
    fl.REVIEW_PENDING: "#b1b4b6",
    fl.REVIEW_CONFIRMED: "#d4351c",
    fl.REVIEW_NOT_CONFIRMED: "#1d70b8",
}


def settings() -> dict:
    """Return the parsed config/settings.yaml."""
    return load_settings()


def rules() -> fl.FlagRules:
    """Return the flagging rules built from settings."""
    return fl.FlagRules.from_settings(settings())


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
        legend=dict(orientation="h", yanchor="bottom", y=-0.3, x=0, font=dict(size=16)),
    )
    axis_text = dict(tickfont=dict(size=15, color="#0b0c0c"), title_font=dict(size=16, color="#0b0c0c"))
    fig.update_xaxes(**axis_text)
    fig.update_yaxes(**axis_text)
    fig.update_annotations(font_size=15)
    fig.layout.annotations[-1].font.update(size=14, color="#505a5f")  # keep the synthetic label a little smaller
    return fig


# ---------------------------------------------------------------------------
# Data: the cached synthetic sample plus anything submitted in this session
# ---------------------------------------------------------------------------


@st.cache_data(show_spinner="Generating synthetic patients…")
def base_data() -> dict[str, pd.DataFrame]:
    """The seeded synthetic sample (same every time for the same seed)."""
    return generate_dataset()


def _state() -> dict:
    ss = st.session_state
    ss.setdefault("live_checkins", [])  # rows submitted on the Patient check-in page
    ss.setdefault("review_status", {})  # patient_id -> status set on the GP page
    return ss


def add_live_checkin(patient_id: str, when: date, items: dict[str, int] | None, scheduled: bool, channel: str) -> None:
    """Record a check-in submitted on the Patient check-in page for this browser session."""
    row = {
        "patient_id": patient_id,
        "week": None,
        "date": when,
        "scheduled": scheduled,
        "answered": items is not None,
        "channel": channel,
        **(items or {k: pd.NA for k in q.ITEM_KEYS}),
        "score": q.score(items) if items else pd.NA,
        "live": True,
    }
    _state()["live_checkins"].append(row)


def reset_demo() -> None:
    """Forget every check-in and GP decision made in this session."""
    st.session_state["live_checkins"] = []
    st.session_state["review_status"] = {}


def set_review_status(patient_id: str, status: str) -> None:
    """Record a GP decision for this session (does not touch queue position)."""
    if status not in fl.REVIEW_STATUSES:
        raise ValueError(status)
    _state()["review_status"][patient_id] = status


def current_data() -> dict[str, pd.DataFrame]:
    """The synthetic sample with this session's check-ins and GP decisions applied.

    Patients with new check-ins are re-run through the flagging rules. A
    newly flagged patient gets a "pending" GP review item.
    """
    base = base_data()
    ss = _state()
    patients = base["patients"]
    checkins = base["checkins"].assign(live=False)
    decisions = base["decisions"]
    reviews = base["reviews"].assign(live=False)

    if ss["live_checkins"]:
        live = pd.DataFrame(ss["live_checkins"])
        checkins = pd.concat([checkins, live], ignore_index=True)
        touched = set(live["patient_id"])
        sub = checkins[checkins["patient_id"].isin(touched)].sort_values(["patient_id", "date"], kind="stable")
        new_dec = run_flagging(patients[patients["patient_id"].isin(touched)], sub, settings())
        decisions = pd.concat([decisions[~decisions["patient_id"].isin(touched)], new_dec], ignore_index=True)
        already = set(reviews["patient_id"])
        first_flags = new_dec[(new_dec["outcome"] == fl.FLAG) & ~new_dec["patient_id"].isin(already)]
        first_flags = first_flags.groupby("patient_id").head(1)
        if len(first_flags):
            new_reviews = first_flags[["patient_id", "date", "score", "change_from_baseline", "reasons"]].rename(
                columns={"date": "created"}
            )
            new_reviews = new_reviews.assign(status=fl.REVIEW_PENDING, live=True)
            reviews = pd.concat([reviews, new_reviews], ignore_index=True)

    if ss["review_status"]:
        overrides = reviews["patient_id"].map(ss["review_status"])
        reviews = reviews.assign(status=overrides.fillna(reviews["status"]))

    return {
        "patients": patients,
        "baselines": base["baselines"],
        "checkins": checkins,
        "decisions": decisions,
        "reviews": reviews,
    }


# ---------------------------------------------------------------------------
# Health check reports: sent from the patient survey, read in the GP inbox
# ---------------------------------------------------------------------------

HEALTH_NOTICE = (
    "**Prototype, not medical advice.** In this prototype, use the example answers or made-up details rather than "
    "your own. Answers stay in this browser tab: they aren't saved or sent anywhere, and they're gone when you "
    "close it."
)
BAND_STYLE = {"mild": st.success, "moderate": st.info, "significant": st.warning, "severe": st.error}
BAND_COLOR = {"mild": "green", "moderate": "blue", "significant": "orange", "severe": "red"}


@st.cache_data(show_spinner=False)
def _synthetic_health_reports() -> list[dict]:
    """The synthetic health checks in the GP inbox, newest first, already scored."""
    return [
        {"ref": sub.ref, "received": sub.received, "report": hc.score(sub.answers, settings()), "live": False}
        for sub in hc.synthetic_submissions(settings())
    ]


def add_health_report(report: hc.Report) -> str:
    """Put a health check sent from the patient survey into the GP inbox for this browser session. Returns its ref."""
    sent = st.session_state.setdefault("health_reports", [])
    ref = f"HC-S{len(sent) + 1:03d}"
    sent.append({"ref": ref, "received": today(), "report": report, "live": True})
    return ref


def health_reports() -> list[dict]:
    """Every health check in the inbox: this session's (newest first), then the synthetic ones."""
    return list(reversed(st.session_state.get("health_reports", []))) + _synthetic_health_reports()


def show_health_report(r: hc.Report, key: str, reader: str = "gp") -> None:
    """Render a health-check report: score, next step, key facts and the top 3 possible conditions.

    `reader` is "gp" (the practice's wording, the default) or "patient" (the person who filled it in).
    """
    w = hc.WORDING[reader]
    if reader == "patient":
        r = hc.for_patient(r)
    for msg in r.urgent:
        st.error(f"**Urgent:** {msg}", icon="🚨")

    c1, c2 = st.columns([1, 2])
    with c1:
        st.metric("Severity score", f"{r.score}/100")
        st.markdown(f":{BAND_COLOR[r.band]}-badge[{hc.BAND_LABELS[r.band]}]")
        st.progress(r.score / 100)
    with c2:
        BAND_STYLE[r.band](f"**{hc.BAND_LABELS[r.band]}. {w['action']}:** {r.advice}")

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
            st.caption(f"{w['from_text']}: " + ", ".join(r.symptoms_from_text))
        for label, text in [
            ("Effect on work and life", a.impact_details),
            (w["own_words"].replace("In ", "Symptoms in ", 1), a.other_symptoms),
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

    st.markdown(f"##### {w['conditions']}")
    if not r.conditions:
        st.write(w["no_match"])
    cols = st.columns(3)
    for col, (i, c) in zip(cols, enumerate(r.conditions, 1)):
        with col.container(border=True):
            st.markdown(f"**{i}. {c.name}**")
            st.progress(c.match, text=f"{round(c.match * 100)}% match")
            st.write(c.about)
            st.markdown(f"**{w['route']}:** {c.see}")
            for reason in c.reasons:
                st.caption(reason)

    st.download_button(
        "Download this report",
        hc.report_text(r, reader),
        file_name="health-check-report.md",
        mime="text/markdown",
        key=f"download_{key}",
    )
    st.caption(w["disclaimer"])


def today() -> date:
    """'Today' in the synthetic world (settings: synthetic.as_of_date)."""
    return date.fromisoformat(str(settings()["synthetic"]["as_of_date"]))


# ---------------------------------------------------------------------------
# Wording for the Patient page, in English and Polish.
# The Polish is a first draft: have a native speaker check it.
# ---------------------------------------------------------------------------

T = {
    "en": {
        "language": "Language",
        "patient": "Demo patient (synthetic)",
        "type": "Type of check-in",
        "scheduled": "Scheduled check-in",
        "extra": "Extra report: I'm getting worse",
        "web_tab": "Web check-in",
        "sms_tab": "SMS conversation (simulated)",
        "submit": "Send my answers",
        "unanswered": "Please answer every question before sending.",
        "flag": "Thank you. Your answers suggest your symptoms have changed since you joined the list, "
        "so we have asked your GP practice to review them. **This does not change your place on the waiting list.**",
        "human_review": "Thank you. A member of the team may contact you to check your answers before anything "
        "else happens. This does not change your place on the waiting list.",
        "rejected_extra": "You have already sent an extra report in the last {days} days, so we couldn't accept "
        "this one. If you are worried, please contact your GP practice.",
        "no_action": "Thank you, your answers have been recorded. Your next check-in is due around {next}.",
        "safety": "If your symptoms suddenly get much worse, contact your GP practice. In an emergency, call 999.",
        "sms_intro": "WaitWatch NI: Hi, it's time for your hip/knee waiting list check-in. There are 12 short "
        "questions. Reply with a number: 4 = Not at all, 3 = A little, 2 = Moderately, 1 = A lot, "
        "0 = Unable. Reply STOP to opt out.",
        "sms_question": "Q{n}/12: In the past week, how much has your joint problem made it harder to {text}?",
        "sms_invalid": "Sorry, please reply with a single number from 0 to 4.",
        "sms_stop": "You have opted out of WaitWatch NI texts. You stay on the waiting list as before.",
        "sms_placeholder": "Type your reply (0–4)",
        "sms_restart": "Restart conversation",
    },
    "pl": {
        "language": "Język",
        "patient": "Pacjent demonstracyjny (syntetyczny)",
        "type": "Rodzaj zgłoszenia",
        "scheduled": "Planowane zgłoszenie",
        "extra": "Dodatkowe zgłoszenie: czuję się gorzej",
        "web_tab": "Zgłoszenie przez internet",
        "sms_tab": "Rozmowa SMS (symulacja)",
        "submit": "Wyślij odpowiedzi",
        "unanswered": "Prosimy odpowiedzieć na wszystkie pytania przed wysłaniem.",
        "flag": "Dziękujemy. Z Twoich odpowiedzi wynika, że objawy zmieniły się od czasu wpisania na listę, "
        "dlatego poprosiliśmy Twoją przychodnię (GP) o ich przejrzenie. "
        "**Nie zmienia to Twojego miejsca na liście oczekujących.**",
        "human_review": "Dziękujemy. Ktoś z zespołu może się z Tobą skontaktować, aby sprawdzić Twoje odpowiedzi, "
        "zanim cokolwiek się wydarzy. Nie zmienia to Twojego miejsca na liście oczekujących.",
        "rejected_extra": "W ciągu ostatnich {days} dni wysłano już dodatkowe zgłoszenie, więc nie mogliśmy "
        "przyjąć tego. Jeśli się martwisz, skontaktuj się ze swoją przychodnią (GP).",
        "no_action": "Dziękujemy, Twoje odpowiedzi zostały zapisane. Następne zgłoszenie około {next}.",
        "safety": "Jeśli objawy nagle znacznie się pogorszą, skontaktuj się z przychodnią (GP). "
        "W nagłym wypadku zadzwoń pod 999.",
        "sms_intro": "WaitWatch NI: Dzień dobry, czas na zgłoszenie dotyczące listy oczekujących (biodro/kolano). "
        "Jest 12 krótkich pytań. Odpowiedz cyfrą: 4 = Wcale, 3 = Trochę, 2 = Umiarkowanie, 1 = Bardzo, "
        "0 = Nie jestem w stanie. Wyślij STOP, aby zrezygnować.",
        "sms_question": "P{n}/12: W ostatnim tygodniu, jak bardzo problem ze stawem utrudniał Ci: {text}?",
        "sms_invalid": "Przepraszamy, odpowiedz jedną cyfrą od 0 do 4.",
        "sms_stop": "Zrezygnowano z SMS-ów WaitWatch NI. Pozostajesz na liście oczekujących jak dotąd.",
        "sms_placeholder": "Wpisz odpowiedź (0–4)",
        "sms_restart": "Zacznij rozmowę od nowa",
    },
}
