"""Smoke test: every Streamlit page runs without raising an exception.

Uses Streamlit's built-in AppTest, so no browser or server is needed.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from waitwatch import scoring as sc
from waitwatch.question_bank import load_question_bank

APP = Path(__file__).resolve().parents[1] / "app"
PAGES = ["Home.py", *sorted(p.relative_to(APP).as_posix() for p in (APP / "pages").glob("*.py"))]
CHECKIN = str(APP / "pages/1_Patient_Checkin.py")
BANK = load_question_bank()


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_errors(page):
    at = AppTest.from_file(str(APP / page), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]


def button(at, label):
    return next(b for b in at.button if b.label == label)


def test_patient_checkin_submission_reaches_gp_queue():
    """Answers far worse than before: first a human check (implausible jump), then a flag."""
    at = AppTest.from_file(CHECKIN, default_timeout=60).run()
    patient = at.selectbox[1].value  # [0] is specialty, [1] the demo patient
    n_flags = len(BANK.red_flags_for(at.selectbox[0].value))
    for radio in at.radio[1 : 1 + n_flags]:  # red flags come first, after the language radio
        radio.set_value("No")
    # Then every questionnaire item, in YAML order, at its worst value (all items here are higher_is_worse).
    for radio, item in zip(at.radio[1 + n_flags :], BANK.items_for(at.selectbox[0].value)):
        radio.set_value(item.max)
    button(at, "Send my answers").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.info and at.info[-1].value.startswith("Thank you. A member of the team"), [i.value for i in at.info]
    button(at, "Send my answers").click().run()
    assert at.warning, "a flag message should be shown"
    assert any(r["patient_id"] == patient for r in at.session_state["live_checkins"])


def test_red_flag_yes_shows_urgent_message_and_skips_questionnaire():
    at = AppTest.from_file(CHECKIN, default_timeout=60).run()
    at.radio[1].set_value("Yes").run()  # first red flag question
    assert any(sc.URGENT_MESSAGE in e.value for e in at.error), "urgent message must show at once"
    assert not any(b.label == "Send my answers" for b in at.button), "questionnaire is skipped"
    button(at, "Send this report").click().run()
    assert not at.exception
    assert any(sc.URGENT_MESSAGE in e.value for e in at.error)
    live = at.session_state["live_checkins"]
    assert len(live) == 1 and any(v is True for k, v in live[0].items() if k.startswith("rf_"))
