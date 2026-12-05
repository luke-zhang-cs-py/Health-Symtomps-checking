"""WaitWatch NI start page (the default page in app/Home.py).

Laid out like a public health-service landing page, in three clearly marked sections:

1. For patients and the public: what you can do here, grouped by what you need.
2. For GPs and practice staff: today's worklist, the tools grouped by task, and every rule at a glance.
3. Open statistics: the same numbers for everyone, so patients can see exactly what GPs see.
"""

import common
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from waitwatch import flagging as fl
from waitwatch.simulation import run_simulation, summarise

common.page_header(
    "Check your health, tell us how you are while you wait, and see how the service is doing",
    "This site has one section for patients and the public, one for GPs and practice staff, and one with open "
    "statistics that anyone can read. Choose the section that is for you.",
)

s = common.settings()
data = common.current_data()
patients = data["patients"]
checkins = data["checkins"]
decisions = data["decisions"]
reviews = data["reviews"]
today = common.today()
interval = s["checkins"]["interval_weeks"]
flag_rules = s["flagging"]
reports = common.health_reports()


@st.cache_data(show_spinner="Running the service simulation…")
def simulation_headline() -> dict:
    """The Simulation page's default run (check-ins ON vs OFF), summarised for every quintile together."""
    return summarise(run_simulation()).iloc[-1].to_dict()


def zone_banner(anchor: str, kind: str, tag: str, title: str, text: str) -> None:
    """The coloured band that starts each section, with an id the section links at the top jump to."""
    st.html(
        f'<div class="zone-banner zone-{kind}" id="{anchor}">'
        f'<span class="zone-tag">{tag}</span><h2>{title}</h2><p>{text}</p></div>'
    )


def pct(numerator: float, denominator: float) -> str:
    return f"{100 * numerator / denominator:.0f}%" if denominator else "—"


# ---------------------------------------------------------------------------
# Figures used by more than one section
# ---------------------------------------------------------------------------
pending = reviews[reviews["status"] == fl.REVIEW_PENDING]
confirmed = int((reviews["status"] == fl.REVIEW_CONFIRMED).sum())
not_confirmed = int((reviews["status"] == fl.REVIEW_NOT_CONFIRMED).sum())
hc_decided = st.session_state.get("health_decisions", {})  # set on the Health check reports page
hc_to_review = [x for x in reports if hc_decided.get(x["ref"], "Not reviewed") == "Not reviewed"]
red_to_review = [x for x in hc_to_review if x["report"].red_flags]
latest_score = (
    checkins[checkins["answered"]].sort_values("date", kind="stable").groupby("patient_id")["score"].last()
)

# ---------------------------------------------------------------------------
# Choose your section
# ---------------------------------------------------------------------------
st.html(
    """
<nav class="doors" aria-label="Choose your section">
  <a class="door door-patient" href="#for-patients">
    <span class="door-tag">Section 1 · Patients and the public</span>
    <span class="door-title">I am a patient, or I want advice</span>
    <span class="door-text">Check your symptoms, tell us how you are while you wait for treatment, and find out
    what happens to your answers.</span>
    <span class="door-go">Go to the patient section ↓</span>
  </a>
  <a class="door door-gp" href="#for-gps">
    <span class="door-tag">Section 2 · GPs and practice staff</span>
    <span class="door-title">I work in a GP practice</span>
    <span class="door-text">See your worklist, review flagged patients and health-check reports, check fairness
    and read every rule the service uses.</span>
    <span class="door-go">Go to the GP section ↓</span>
  </a>
  <a class="door door-stats" href="#open-statistics">
    <span class="door-tag">Section 3 · Everyone</span>
    <span class="door-title">Open statistics</span>
    <span class="door-text">Every figure the service produces, shown the same way to patients and GPs, with what
    each number can and cannot tell you.</span>
    <span class="door-go">Go to the open statistics ↓</span>
  </a>
</nav>
"""
)

# ===========================================================================
# SECTION 1: patients and the public
# ===========================================================================
zone_banner(
    "for-patients",
    "patient",
    "Section 1 · For patients and the public",
    "What do you want to do?",
    "Choose the service that matches what you need. Each one says how long it takes and what you get at the end.",
)

with st.container(key="zone_patients"):
    t1, t2 = st.columns(2, gap="large")
    with t1, st.container(key="task_symptoms"):
        st.markdown(
            """
<span class="task-need">I feel unwell and want advice</span>

### Check your symptoms

- **Takes:** about 3 minutes
- **You answer:** how much pain you have, your symptoms, how long you've had them and a few questions about
  your health and lifestyle
- **You get:** a severity score out of 100, what to do next, and the 3 conditions most worth asking a
  pharmacist or GP about
- **Who sees it:** your GP practice, in its health check inbox. In this prototype nothing leaves this
  browser tab.
""",
            unsafe_allow_html=True,
        )
        with st.container(key="start_symptoms"):
            st.page_link("pages/0_Health_Check.py", label="Start health check  →")

    with t2, st.container(key="task_waiting"):
        st.markdown(
            f"""
<span class="task-need">I'm on a hospital waiting list</span>

### Tell us how you are while you wait

- **Takes:** about 2 minutes, every {interval} weeks
- **You answer:** 12 short questions about everyday things, like walking, sleep and getting dressed
- **How:** online, by text message, by phone or at a community pharmacy, in English or Polish
- **You get:** a review by your GP practice if your answers show you are getting worse. You can also tell us
  once a month, between check-ins, if you feel worse.
""",
            unsafe_allow_html=True,
        )
        with st.container(key="start_waiting"):
            st.page_link("pages/1_Patient_Checkin.py", label="Start a waiting-list check-in  →")
        st.caption("In this prototype you pick a synthetic demo patient instead of entering a waiting-list reference.")

    st.markdown("### What happens to your answers")
    steps, never = st.columns([3, 2], gap="large")
    with steps:
        st.markdown(
            f"""
1. **You answer the questions.** Nothing is guessed or filled in for you.
2. **Published rules turn your answers into a score.** The same answers always give the same score. No
   artificial intelligence (AI) is used.
3. **We compare your score with your first one.** If it has fallen by **{flag_rules['drop_threshold']} points
   or more**, or is below **{flag_rules['absolute_threshold']} out of 48**, your GP practice is asked to review it.
4. **If an answer looks unusual, a person checks it with you first**, before anything else happens.
5. **Your GP practice decides what to do.** They may contact you. They can confirm that you are getting worse,
   or decide that you are not.
"""
        )
    with never, st.container(key="never_box"):
        st.markdown(
            """
#### This service will never

- change your place on the waiting list
- give you a diagnosis
- decide your treatment: only a clinician does that
- use AI to judge your answers
- share your answers outside the health service
"""
        )

    with st.container(key="help_box"):
        st.markdown(
            "**Need help now?** In an emergency, call **999**. If you need medical help that can't wait, contact "
            "your GP practice, or the GP out-of-hours service when it is closed. Feeling in distress or despair? "
            "Call Lifeline free on **0808 808 8000**, any time."
        )

    st.markdown(
        "**Want to see how the service is doing?** The [open statistics](#open-statistics) show every figure the "
        "service produces, the same way your GP sees them."
    )

# ===========================================================================
# SECTION 2: GPs and practice staff
# ===========================================================================
zone_banner(
    "for-gps",
    "gp",
    "Section 2 · For GPs and practice staff",
    "Your worklist and clinical tools",
    "Start with what needs your attention today, then use the tool that fits the job. Every patient here is "
    "synthetic in this prototype.",
)

with st.container(key="zone_gps"):
    st.markdown("### Needs your attention")
    oldest = (today - pending["created"].min()).days // 7 if len(pending) else 0
    m = st.columns(4)
    m[0].metric("Health checks to review", f"{len(hc_to_review):,}",
                help="Health checks in the inbox with no practice decision yet.")
    m[1].metric("Red flags to review", f"{len(red_to_review):,}",
                help="Health checks with a red-flag symptom (for example chest pain) and no practice decision yet.")
    m[2].metric("Waiting-list flags to review", f"{len(pending):,}", help="GP review items still marked pending.")
    m[3].metric("Oldest waiting-list flag", f"{oldest} weeks" if len(pending) else "—",
                help="Time since the oldest pending review item was created.")
    if red_to_review:
        st.error(
            f"**{len(red_to_review)} health check{'s' if len(red_to_review) > 1 else ''} with red-flag symptoms not "
            "yet reviewed:** "
            + "; ".join(f"{x['ref']} ({', '.join(x['report'].red_flags).lower()})" for x in red_to_review),
            icon="🚨",
        )
    with st.container(key="start_dashboard"):
        st.page_link("practice_dashboard.py", label="Open the practice dashboard  →")

    st.markdown("#### Next patients to review: biggest fall from baseline first")
    if pending.empty:
        st.write("No waiting-list flags are waiting for review.")
    else:
        info = patients.set_index("patient_id")
        queue = pending.assign(
            fall=pending["change_from_baseline"],
            latest=pending["patient_id"].map(latest_score),
        ).sort_values(["live", "fall"], ascending=[False, True]).head(5)
        st.table(
            pd.DataFrame(
                {
                    "Patient": queue["patient_id"] + queue["live"].map({True: " (new this session)", False: ""}),
                    "Trust": queue["patient_id"].map(info["trust"]),
                    "Weeks waited": queue["patient_id"].map(lambda p: (today - info.at[p, "date_added"]).days // 7),
                    "Score at flag (of 48)": queue["score"].astype(int),
                    "Latest score (of 48)": queue["latest"].round(0).astype("Int64"),
                    "Change from baseline at flag": queue["fall"].map(lambda v: f"{v:+.0f}"),
                    "Why it was flagged": queue["reasons"].map(
                        lambda r: "; ".join(fl.REASON_TEXT.get(code, code) for code in str(r).split(";") if code)
                    ),
                }
            ).set_index("Patient")
        )
        st.page_link("pages/2_GP_Summary.py", label="Open waiting-list flags to review a patient  →")

    st.markdown("### Tools, by what you need to do")
    g = st.columns(4)
    tools = [
        ("Triage", "pages/5_Health_Check_Reports.py", "Health check reports",
         "The inbox of patients' health checks, red flags first: severity score, suggested action, top 3 "
         "possible conditions. Record a decision for each."),
        ("Review a patient", "pages/2_GP_Summary.py", "Waiting-list flags",
         "One page per flagged patient: score trend, which answers changed, weeks waited. Confirm or not "
         "confirm the deterioration."),
        ("Check fairness", "pages/3_Equity_Dashboard.py", "Equity dashboard",
         "Check-ins, flag rates and confirmation rates by deprivation quintile, trust and channel."),
        ("Plan capacity", "pages/4_Simulation.py", "Service simulation",
         f"{s['simulation']['n_patients']:,} synthetic patients over {s['simulation']['weeks']} weeks: how many "
         "extra reviews check-ins create, and how much sooner decline is noticed."),
    ]
    for col, (job, page, label, text) in zip(g, tools):
        with col, st.container(key=f"card_{job.split()[0].lower()}"):
            st.markdown(f'<span class="task-need">{job}</span>', unsafe_allow_html=True)
            st.page_link(page, label=label)
            st.caption(text)

    st.markdown("### Every rule, at a glance")
    st.caption(
        "These are the only rules the service uses. They are set in config/settings.yaml and the same for every "
        "patient. None has been validated yet."
    )
    c = flag_rules["consistency"]
    x = flag_rules["extra_reports"]
    hc_s = s["health_check"]
    st.table(
        pd.DataFrame(
            [
                ("Waiting list", "Fall from the patient's own baseline", f"{flag_rules['drop_threshold']} points or more (of 48)",
                 "Flag for GP review"),
                ("Waiting list", "Very low score", f"Below {flag_rules['absolute_threshold']} (of 48)", "Flag for GP review"),
                ("Waiting list", "Very fast change between check-ins", f"{flag_rules['implausible_jump']} points or more",
                 "Staff check with the patient first"),
                ("Waiting list", "Related questions disagree",
                 f"{c['min_inconsistent_pairs']}+ pairs differ by {c['pair_gap']}+ points", "Staff check with the patient first"),
                ("Waiting list", "Extra 'I'm getting worse' reports",
                 f"{x['max_per_window']} per {x['window_days']} days", "Further reports are not accepted"),
                ("Waiting list", "Scheduled check-in", f"Every {interval} weeks", "Patient is asked to check in"),
                ("Health check", "Red-flag symptom (for example chest pain)", f"Score raised to at least {hc_s['red_flag_floor']}",
                 "Patient told to call 999 or go to A&E"),
                ("Health check", "Severity bands",
                 f"Severe {hc_s['bands']['severe']}+, significant {hc_s['bands']['significant']}+, "
                 f"moderate {hc_s['bands']['moderate']}+", "Advice on where to go next"),
            ],
            columns=["Service", "Rule", "Threshold", "What happens"],
        ).assign(**{"Evidence": "Assumption, not yet validated"}).set_index("Service")
    )
    st.info(
        "**A flag never changes a patient's place on the waiting list.** It only creates a review item for you, "
        "marked pending until you confirm or do not confirm it. Your decisions feed the confirmation rates in the "
        "equity dashboard and the open statistics."
    )

# ===========================================================================
# SECTION 3: open statistics, for everyone
# ===========================================================================
zone_banner(
    "open-statistics",
    "stats",
    "Section 3 · Open statistics, for everyone",
    "Every figure, shown the same way to patients and GPs",
    "Nothing on this page is hidden from patients. Each figure says what it counts, and the last part says how "
    "far you can trust it. Anything you send in this browser session is included straight away.",
)

with st.container(key="zone_stats"):
    st.warning(
        "**All of these figures come from synthetic (made-up) patients and placeholder assumptions.** They show "
        "how the service would work. They say nothing about real patients in Northern Ireland.",
        icon="⚠️",
    )

    st.markdown("### The waiting list")
    waited = patients["date_added"].map(lambda d: (today - d).days // 7)
    w = st.columns(4)
    w[0].metric("Patients on the list", f"{len(patients):,}")
    w[1].metric("Median wait so far", f"{waited.median():.0f} weeks")
    w[2].metric("Waiting over a year", pct((waited > 52).sum(), len(patients)))
    w[3].metric("Longest wait", f"{waited.max()} weeks")

    st.markdown("### Check-ins")
    sched = checkins[checkins["scheduled"]]
    extra = checkins[~checkins["scheduled"]]
    k = st.columns(4)
    k[0].metric("Scheduled check-ins sent", f"{len(sched):,}")
    k[1].metric("Scheduled check-ins answered", pct(sched["answered"].sum(), len(sched)))
    k[2].metric("Extra 'I'm getting worse' reports", f"{len(extra):,}")
    k[3].metric("Answers sent for a staff check", f"{int((decisions['outcome'] == fl.HUMAN_REVIEW).sum()):,}")

    outcome_names = {
        fl.NO_ACTION: "No change needed",
        fl.FLAG: "Flagged for GP review",
        fl.HUMAN_REVIEW: "Staff check first",
        fl.MISSING: "Check-in not answered",
        fl.REJECTED_EXTRA: "Extra report over the limit",
    }
    counts = decisions["outcome"].value_counts().reindex(list(outcome_names), fill_value=0)
    left, right = st.columns([3, 2], gap="large")
    with left:
        fig = go.Figure(
            go.Bar(
                y=[outcome_names[o] for o in counts.index][::-1],
                x=counts.values[::-1],
                orientation="h",
                marker_color=[common.OUTCOME_COLORS.get(o, common.COLOR_OFF) for o in counts.index][::-1],
                text=[f"{v:,}" for v in counts.values][::-1],
                textposition="outside",
                cliponaxis=False,
            )
        )
        fig.update_layout(xaxis_title="Check-ins", xaxis_range=[0, counts.max() * 1.2], height=380)
        st.plotly_chart(common.label_chart(fig, "What the rules decided at each check-in"), width="stretch")
    with right:
        st.markdown("#### What GPs decided")
        reviewed = confirmed + not_confirmed
        r = st.columns(2)
        r[0].metric("Patients flagged", f"{len(reviews):,}")
        r[1].metric("Still waiting for review", f"{len(pending):,}")
        r = st.columns(2)
        r[0].metric("Confirmed getting worse", f"{confirmed:,}")
        r[1].metric("Not confirmed", f"{not_confirmed:,}")
        st.metric("Flags confirmed, of those reviewed", pct(confirmed, reviewed),
                  help="Confirmed ÷ (confirmed + not confirmed). Pending flags are left out.")
    st.caption(
        "A patient can be flagged at more than one check-in. Only the first flag creates a GP review item, so "
        "'Flagged for GP review' in the chart is larger than 'Patients flagged'."
    )

    st.markdown("### Health checks")
    bands = pd.Series([r["report"].band for r in reports]).value_counts()
    h = st.columns(5)
    h[0].metric("Reports", f"{len(reports):,}", help="Sent from the patient health check in this browser session, plus the synthetic reports in the GP inbox.")
    for col, band in zip(h[1:], ["severe", "significant", "moderate", "mild"]):
        col.metric(f"{band.capitalize()}", f"{int(bands.get(band, 0)):,}")
    st.caption(
        f"{sum(1 for r in reports if r['report'].red_flags)} report(s) included a red-flag symptom. The severity score "
        "is pain (up to 30 points) + symptoms (25) + effect on daily life (20) + how long (10) + risk factors (15)."
    )

    st.markdown("### Fairness: is anyone being left out?")
    quintile = patients.set_index("patient_id")["deprivation_quintile"]
    ck = checkins.assign(q=checkins["patient_id"].map(quintile))
    rv = reviews.assign(q=reviews["patient_id"].map(quintile))
    rows = []
    for qn in range(1, 6):
        n = int((patients["deprivation_quintile"] == qn).sum())
        sq = ck[(ck["q"] == qn) & ck["scheduled"]]
        rq = rv[rv["q"] == qn]
        conf = int((rq["status"] == fl.REVIEW_CONFIRMED).sum())
        done = conf + int((rq["status"] == fl.REVIEW_NOT_CONFIRMED).sum())
        rows.append(
            {
                "Deprivation quintile": f"{qn}" + (" (most deprived)" if qn == 1 else " (least deprived)" if qn == 5 else ""),
                "Patients": n,
                "Scheduled check-ins answered": pct(sq["answered"].sum(), len(sq)),
                "Flags per 100 patients": f"{100 * len(rq) / n:.0f}" if n else "—",
                "Flags confirmed, of those reviewed": pct(conf, done),
            }
        )
    st.table(pd.DataFrame(rows).set_index("Deprivation quintile"))
    st.caption("Gaps between quintiles come from placeholder inputs in this prototype. The equity dashboard has the "
               "full breakdown by trust and channel.")

    sim = simulation_headline()
    st.markdown(f"### What check-ins are expected to change ({int(sim['patients']):,} simulated patients, "
                f"{s['simulation']['weeks']} weeks)")
    e = st.columns(4)
    e[0].metric("Patients who got worse and were flagged", f"{sim['pct_flagged']:.0f}%")
    e[1].metric("Median weeks to notice, without check-ins", f"{sim['median_weeks_to_detect_off']:.0f}")
    e[2].metric("Median weeks to notice, with check-ins", f"{sim['median_weeks_to_detect_on']:.0f}",
                delta=f"{sim['median_weeks_to_detect_on'] - sim['median_weeks_to_detect_off']:+.0f} weeks",
                delta_color="inverse")
    e[3].metric("Flags for patients who were not getting worse", f"{int(sim['flags_without_true_deterioration']):,}",
                help="The cost of check-ins: extra GP reviews that turn out not to be needed.")
    st.caption(
        f"Out of {int(sim['truly_deteriorated']):,} simulated patients who truly got worse while waiting. "
        "'Without check-ins' means decline is only noticed if the patient happens to see their GP."
    )

    st.markdown("### How far you can trust these numbers")
    st.markdown(
        """
| | What it means |
|---|---|
| **Patients** | All synthetic. No real patient data is used, stored or asked for. |
| **Thresholds** | Team assumptions, not yet checked against evidence or by clinicians. |
| **Population figures** | Placeholders (response rates, how often people get worse, deprivation split). |
| **Questionnaire** | A placeholder 12-question form, not a validated clinical score. |
| **Possible conditions** | From a published symptom table that still needs clinical review. |
| **Polish wording** | A first draft, not yet checked by a native speaker. |
"""
    )
    stats_table = pd.DataFrame(
        [
            ("Waiting list", "Patients on the list", len(patients)),
            ("Waiting list", "Median wait so far (weeks)", float(waited.median())),
            ("Waiting list", "Longest wait (weeks)", int(waited.max())),
            ("Check-ins", "Scheduled check-ins sent", len(sched)),
            ("Check-ins", "Scheduled check-ins answered", int(sched["answered"].sum())),
            ("Check-ins", "Extra reports", len(extra)),
            *[("Rule outcomes", outcome_names[o], int(v)) for o, v in counts.items()],
            ("GP decisions", "Patients flagged", len(reviews)),
            ("GP decisions", "Pending", len(pending)),
            ("GP decisions", "Confirmed", confirmed),
            ("GP decisions", "Not confirmed", not_confirmed),
            ("Health checks", "Reports", len(reports)),
            *[("Health checks", f"Band: {b}", int(bands.get(b, 0))) for b in ["severe", "significant", "moderate", "mild"]],
            ("Simulation", "Truly deteriorated", int(sim["truly_deteriorated"])),
            ("Simulation", "Flagged by check-ins (%)", round(float(sim["pct_flagged"]), 1)),
            ("Simulation", "Median weeks to notice, without check-ins", float(sim["median_weeks_to_detect_off"])),
            ("Simulation", "Median weeks to notice, with check-ins", float(sim["median_weeks_to_detect_on"])),
            ("Simulation", "Flags without true deterioration", int(sim["flags_without_true_deterioration"])),
        ],
        columns=["Area", "Figure", "Value"],
    ).assign(Note=common.SYNTHETIC_LABEL)
    st.download_button(
        "Download every figure on this page (CSV)",
        stats_table.to_csv(index=False),
        file_name="waitwatch-open-statistics.csv",
        mime="text/csv",
    )
    st.markdown(
        f"Every assumption, its value and where it came from is listed in "
        f"[assumptions and placeholders]({common.govstyle.SOURCE_URL}/blob/main/docs/assumptions.md). Every rule is "
        f"explained in plain English in [how flagging works]({common.govstyle.SOURCE_URL}/blob/main/docs/flagging_logic.md)."
    )

common.page_footer()
