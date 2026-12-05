"""Health check scoring (waitwatch/health_check.py), the synthetic GP inbox, and the reports page."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from waitwatch import health_check as hc
from waitwatch.config import load_settings

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))  # the pages do `import common`, which lives in app/
S = load_settings()
HS = S["health_check"]

BASE = hc.HealthCheckAnswers(
    pain=0, age=30, gender="Female", weight_kg=65, height_cm=170, activity="moderate", smoking="never",
    alcohol="none", impact="none", symptoms=["runny_nose"], duration="1_to_7_days",
)


def test_max_points_add_up_to_100():
    assert sum(HS["max_points"].values()) == 100


def test_catalog_is_consistent():
    cat = hc.catalog()
    for c in cat["conditions"]:
        assert set(c["symptoms"]) <= set(cat["symptoms"]), c["name"]
        assert set(c.get("risk", {}).get("conditions", [])) <= set(cat["prior_conditions"]), c["name"]
        assert c.get("duration", "any") in {"short", "long", "any"}, c["name"]


def test_worst_case_scores_100_and_best_case_is_low():
    worst = replace(
        BASE, pain=10, age=85, weight_kg=130, height_cm=165, prior_conditions=["diabetes", "heart_disease", "cancer"],
        smoking="current", alcohol="over_14", activity="sedentary", impact="severe",
        symptoms=["chest_pain", "shortness_of_breath", "fever", "dizziness", "vomiting", "vision_changes"],
        duration="over_1_year",
    )
    assert hc.score(worst, S).score == 100
    best = hc.score(BASE, S)
    assert best.score < HS["bands"]["moderate"]
    assert best.band == "mild"
    assert not best.urgent


def test_each_part_is_capped():
    r = hc.score(replace(BASE, symptoms=list(hc.catalog()["symptoms"])), S)
    for part, value in r.parts.items():
        assert 0 <= value <= HS["max_points"][part], part


def test_more_pain_never_lowers_the_score():
    scores = [hc.score(replace(BASE, pain=p), S).score for p in range(11)]
    assert scores == sorted(scores)
    assert scores[10] - scores[0] == HS["max_points"]["pain"]


def test_red_flag_raises_score_and_shows_urgent_advice():
    r = hc.score(replace(BASE, symptoms=["chest_pain"]), S)
    assert r.score >= HS["red_flag_floor"]
    assert r.band == "severe"
    assert r.red_flags == ["Chest pain or tightness"]
    assert hc.RED_FLAG_ADVICE in r.urgent


def test_self_harm_shows_support_lines_not_only_999():
    r = hc.score(replace(BASE, notes="Some days I think about self-harm."), S)
    assert hc.SELF_HARM_ADVICE in r.urgent
    assert hc.RED_FLAG_ADVICE not in r.urgent


def test_free_text_is_read_for_symptoms():
    r = hc.score(replace(BASE, symptoms=[], other_symptoms="Burning when peeing and peeing a lot"), S)
    assert "Pain or burning when peeing" in r.symptoms_from_text
    assert r.conditions[0].name == "Urinary tract infection (UTI)"


def test_keywords_match_whole_words_only():
    assert "itching" not in hc.symptoms_in_text("I was switching jobs")  # "itch" inside "switching"
    assert "itching" in hc.symptoms_in_text("My arm is itchy")


def test_top_3_conditions_are_ranked_with_reasons():
    a = replace(BASE, symptoms=["fever", "cough", "muscle_pain", "fatigue"])
    conds = hc.score(a, S).conditions
    assert len(conds) == HS["conditions"]["top_n"] == 3
    assert conds[0].name == "Flu or COVID-19 (viral infection)"
    assert [c.match for c in conds] == sorted((c.match for c in conds), reverse=True)
    assert all(c.reasons and c.reasons[0].startswith("Patient reported") for c in conds)


def test_duration_mismatch_lowers_a_short_lived_condition():
    cold = ["runny_nose", "sneezing", "sore_throat"]
    short = {c.name: c.match for c in hc.score(replace(BASE, symptoms=cold, duration="1_to_7_days"), S).conditions}
    long = {c.name: c.match for c in hc.score(replace(BASE, symptoms=cold, duration="over_1_year"), S).conditions}
    assert long.get("Common cold", 0) < short["Common cold"]


def test_risk_factors_count():
    r = hc.score(replace(BASE, age=70, smoking="current", weight_kg=100, height_cm=170), S)
    assert r.bmi == 34.6
    rp = HS["risk_points"]
    assert r.parts["risk"] == rp["age_65_plus"] + rp["current_smoker"] + rp["bmi_30_plus"]


@pytest.mark.parametrize(
    "change, problem",
    [
        ({"age": None}, "age"),
        ({"symptoms": [], "other_symptoms": ""}, "symptom"),
        ({"weight_kg": 1000.0}, "weight"),
        ({"duration": "forever"}, "how long"),
    ],
)
def test_validate_catches_missing_or_odd_answers(change, problem):
    problems = hc.validate(replace(BASE, **change))
    assert any(problem in p.lower() for p in problems), problems
    assert hc.validate(BASE) == []


def test_report_text_has_the_essentials():
    r = hc.score(hc.DEMO_SUBMISSIONS[0][1], S)
    text = hc.report_text(r)
    for needed in [f"{r.score}/100", "Pain: 7/10", "Top 3 possible conditions", r.conditions[0].name, "not a diagnosis"]:
        assert needed in text


def test_demo_submissions_score_without_errors():
    for _, a in hc.DEMO_SUBMISSIONS:
        assert hc.validate(a) == []
        assert 0 <= hc.score(a, S).score <= 100


def test_synthetic_inbox_is_seeded_and_valid():
    subs = hc.synthetic_submissions(S)
    cfg = HS["synthetic"]
    assert len(subs) == cfg["n"] + len(hc.DEMO_SUBMISSIONS)
    assert [x.ref for x in subs] == [x.ref for x in hc.synthetic_submissions(S)]  # same seed, same inbox
    assert len({x.ref for x in subs}) == len(subs)
    assert [x.received for x in subs] == sorted((x.received for x in subs), reverse=True)
    as_of = hc.date.fromisoformat(str(S["synthetic"]["as_of_date"]))
    for x in subs:
        assert hc.validate(x.answers) == [], x.ref
        assert 0 <= (as_of - x.received).days <= cfg["days_back"]
    reports = [hc.score(x.answers, S) for x in subs]
    assert any(r.red_flags for r in reports), "the inbox should include red flags to triage"
    assert len({r.band for r in reports}) >= 3, "the inbox should cover a range of severities"


def test_reports_page_lists_red_flags_first_and_records_decisions():
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=60).run()
    at.switch_page("pages/5_Health_Check_Reports.py").run()
    assert not at.exception, [e.value for e in at.exception]
    table = at.dataframe[0].value
    n_red = (table["Red flags"] != "—").sum()
    assert n_red > 0 and (table["Red flags"].iloc[:n_red] != "—").all()  # red flags come first
    to_review = int(at.metric[0].value)
    assert to_review == len(table)

    at.radio(key=f"decision_{table['Ref'].iloc[0]}").set_value("Same-day appointment").run()
    assert not at.exception, [e.value for e in at.exception]
    assert int(at.metric[0].value) == to_review - 1
    assert at.dataframe[0].value["Decision"].iloc[0] == "Same-day appointment"


def test_dashboard_shows_unreviewed_red_flags():
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=60).run()
    at.switch_page("practice_dashboard.py").run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("red-flag" in e.value for e in at.error)


def test_patient_wording_keeps_the_score_and_changes_only_the_words():
    gp = hc.score(hc.DEMO_SUBMISSIONS[0][1], S)
    patient = hc.for_patient(gp)
    assert (patient.score, patient.band, patient.parts) == (gp.score, gp.band, gp.parts)
    assert [c.name for c in patient.conditions] == [c.name for c in gp.conditions]
    assert patient.advice == hc.PATIENT_BAND_ADVICE[gp.band]
    assert all(c.reasons[0].startswith("You reported") for c in patient.conditions)
    assert "What to do next" in hc.report_text(gp, "patient")
    assert "Suggested action" in hc.report_text(gp) and "What to do next" not in hc.report_text(gp)


def test_patient_red_flag_tells_them_to_call_999():
    chest = replace(BASE, symptoms=["chest_pain"])
    r = hc.score(chest, S)
    assert r.urgent == [hc.RED_FLAG_ADVICE]
    assert hc.for_patient(r).urgent == [hc.PATIENT_RED_FLAG_ADVICE]


def test_survey_report_is_worded_for_the_patient_and_reaches_the_gp_inbox():
    # Start from the router (Home.py) so we can move between the patient and GP pages in one session.
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=60).run()
    at.switch_page("pages/0_Health_Check.py").run()
    at.button[0].click().run()  # "Fill in example answers"
    at.button[1].click().run()  # the form's "See my report"
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    assert any(m.label == "Severity score" for m in at.metric)
    shown = " ".join(str(x.value) for x in [*at.success, *at.info, *at.warning])
    assert "What to do next" in shown and "Suggested action" not in shown
    assert at.session_state["hc_last_ref"] == "HC-S001"

    # The GP inbox, in the same session, lists the report in the practice's wording.
    at.switch_page("pages/5_Health_Check_Reports.py").run()
    assert not at.exception, [e.value for e in at.exception]
    assert "HC-S001" in list(at.dataframe[0].value["Ref"])


def test_survey_page_rejects_empty_form():
    at = AppTest.from_file(str(APP / "pages/0_Health_Check.py"), default_timeout=60).run()
    at.button[1].click().run()  # submit without answering
    assert any("age" in e.value.lower() for e in at.error)
    assert "hc_last_report" not in at.session_state
