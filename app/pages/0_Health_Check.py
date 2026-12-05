"""Health check: a short survey for anyone, ending in a simple severity report.

The person answers seven groups of questions. waitwatch/health_check.py reads
every answer (including the free-text boxes) and returns a severity score out
of 100, what to do next, and the top 3 possible conditions to ask about,
in wording for the patient. The same report goes into the GP inbox
("Health check reports") for this browser session, in the practice's
wording. Nothing is saved or sent anywhere.
"""

import common
import streamlit as st

from waitwatch import health_check as hc

common.page_header(
    "Health check",
    "Answer a few questions about how you're feeling. It takes about 3 minutes.",
    notice=common.HEALTH_NOTICE,
)

st.warning(
    "**Call 999 now** if you have chest pain, struggle to breathe, have sudden weakness on one side of your body, "
    "face drooping or slurred speech, or heavy bleeding. Don't wait to fill this in.",
    icon="🚑",
)

cat = hc.catalog()
SYMPTOMS = cat["symptoms"]
AREAS = list(dict.fromkeys(s["area"] for s in SYMPTOMS.values()))
PRIOR = cat["prior_conditions"]
LB_PER_KG, CM_PER_IN = 2.20462, 2.54


def _area_key(area: str) -> str:
    return "hc_sym_" + "".join(ch for ch in area.lower() if ch.isalnum())


def fill_example() -> None:
    """Put the first synthetic demo's answers into the form, for demos."""
    a = hc.DEMO_SUBMISSIONS[0][1]
    ss = st.session_state
    ss["hc_units"] = "Metric (kg, cm)"
    ss.update(
        hc_pain=a.pain, hc_age=a.age, hc_gender=a.gender, hc_weight_kg=a.weight_kg, hc_height_cm=a.height_cm,
        hc_prior=[PRIOR[k] for k in a.prior_conditions], hc_other_conditions=a.other_conditions,
        hc_activity=a.activity, hc_smoking=a.smoking, hc_alcohol=a.alcohol, hc_other_habits=a.other_habits,
        hc_impact=a.impact, hc_impact_details=a.impact_details, hc_other_symptoms=a.other_symptoms,
        hc_duration=a.duration, hc_notes=a.notes,
    )
    for area in AREAS:
        ss[_area_key(area)] = [SYMPTOMS[k]["label"] for k in a.symptoms if SYMPTOMS[k]["area"] == area]
    ss.pop("hc_last_report", None)


b1, b2 = st.columns([1, 3])
b1.button("Fill in example answers", on_click=fill_example, help="Fills the form with a made-up example.")
units = b2.radio("Units", ["Metric (kg, cm)", "Imperial (lb, ft/in)"], horizontal=True, key="hc_units")

with st.form("health_check"):
    st.subheader("1. Pain")
    pain = st.slider(
        "How bad is your pain right now?", 0, 10, 0, key="hc_pain",
        help="0 = no pain at all, 10 = the worst pain you can imagine",
    )
    st.caption("0 = no pain · 5 = moderate · 10 = worst pain imaginable")

    st.subheader("2. About you")
    c = st.columns(4)
    age = c[0].number_input("Age", min_value=1, max_value=120, value=None, step=1, key="hc_age", placeholder="Years")
    gender = c[1].selectbox("Gender", hc.GENDERS, index=None, key="hc_gender", placeholder="Choose…")
    if units.startswith("Metric"):
        weight = c[2].number_input("Weight (kg)", 2.0, 400.0, value=None, step=0.5, key="hc_weight_kg",
                                   placeholder="Optional")
        height = c[3].number_input("Height (cm)", 40.0, 250.0, value=None, step=1.0, key="hc_height_cm",
                                   placeholder="Optional")
    else:
        lb = c[2].number_input("Weight (lb)", 5.0, 880.0, value=None, step=1.0, key="hc_weight_lb",
                               placeholder="Optional")
        hc_ft, hc_in = c[3].columns(2)
        ft = hc_ft.number_input("Height (ft)", 1, 8, value=None, step=1, key="hc_height_ft", placeholder="ft")
        inch = hc_in.number_input("(in)", 0.0, 11.9, value=None, step=1.0, key="hc_height_in", placeholder="in")
        weight = round(lb / LB_PER_KG, 1) if lb else None
        height = round((ft * 12 + (inch or 0)) * CM_PER_IN, 1) if ft else None

    st.subheader("3. Health conditions you already have")
    prior_labels = st.multiselect(
        "Tick any that apply", list(PRIOR.values()), key="hc_prior", placeholder="None, or choose…"
    )
    other_conditions = st.text_input("Any other conditions?", key="hc_other_conditions",
                                     placeholder="e.g. thyroid problem, past surgery")

    st.subheader("4. Lifestyle")
    c = st.columns(3)
    activity = c[0].radio("How active are you?", list(hc.ACTIVITY), format_func=hc.ACTIVITY.get, key="hc_activity",
                          index=1)
    smoking = c[1].radio("Do you smoke?", list(hc.SMOKING), format_func=hc.SMOKING.get, key="hc_smoking")
    alcohol = c[2].radio("Do you drink alcohol?", list(hc.ALCOHOL), format_func=hc.ALCOHOL.get, key="hc_alcohol",
                         help="1 unit is about half a pint of normal-strength beer or a single shot of spirits.")
    other_habits = st.text_input("Anything else? (other substances, diet, sleep, stress)", key="hc_other_habits")

    st.subheader("5. Your symptoms and how they affect you")
    st.write("Tap every symptom you have:")
    picked = []
    for area in AREAS:
        options = [s["label"] for s in SYMPTOMS.values() if s["area"] == area]
        chosen = st.pills(area, options, selection_mode="multi", key=_area_key(area)) or []
        picked += [k for k, s in SYMPTOMS.items() if s["label"] in chosen]
    other_symptoms = st.text_area("Anything else you're feeling? Describe it in your own words.",
                                  key="hc_other_symptoms", height=80)
    impact = st.radio("How much is this affecting your work or daily life?", list(hc.IMPACT),
                      format_func=hc.IMPACT.get, key="hc_impact")
    impact_details = st.text_input("What has it stopped you doing, if anything?", key="hc_impact_details",
                                   placeholder="e.g. had to take time off work, can't play football")

    st.subheader("6. How long have you had it?")
    duration = st.select_slider("How long", list(hc.DURATION), value="1_to_7_days", format_func=hc.DURATION.get,
                                key="hc_duration", label_visibility="collapsed")

    st.subheader("7. Anything else?")
    notes = st.text_area("Extra notes about your condition (what makes it better or worse, what you've tried)",
                         key="hc_notes", height=80)

    submitted = st.form_submit_button("See my report", type="primary", width="stretch")

if submitted:
    answers = hc.HealthCheckAnswers(
        pain=pain,
        age=int(age) if age is not None else None,
        gender=gender or "Prefer not to say",
        weight_kg=weight,
        height_cm=height,
        prior_conditions=[k for k, v in PRIOR.items() if v in prior_labels],
        other_conditions=other_conditions,
        activity=activity,
        smoking=smoking,
        alcohol=alcohol,
        other_habits=other_habits,
        impact=impact,
        impact_details=impact_details,
        symptoms=picked,
        other_symptoms=other_symptoms,
        duration=duration,
        notes=notes,
    )
    problems = hc.validate(answers)
    if problems:
        for p in problems:
            st.error(p)
    else:
        report = hc.score(answers, common.settings())
        st.session_state["hc_last_ref"] = common.add_health_report(report)
        st.session_state["hc_last_report"] = report

if "hc_last_report" in st.session_state:
    st.divider()
    st.header("Your report")
    common.show_health_report(st.session_state["hc_last_report"], key="patient", reader="patient")
    st.caption(
        f"Your GP practice would see this report in its health check inbox as {st.session_state.get('hc_last_ref', 'a new report')} "
        "(For GPs → Health check reports)."
    )

common.page_footer()
