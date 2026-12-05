"""Page tests: every page runs, and the main GP and patient workflows work end to end.

Uses Streamlit's built-in AppTest, so no browser or server is needed. Pages
are opened through app/Home.py (the navigation), exactly as the real app runs.
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from waitwatch import scoring as sc
from waitwatch.question_bank import load_question_bank
from waitwatch.synthetic import generate_multispecialty_dataset

APP = Path(__file__).resolve().parents[1] / "app"
HOME = str(APP / "Home.py")
NAV_PAGES = re.findall(r'st\.Page\("([^"]+)"', (APP / "Home.py").read_text(encoding="utf-8"))
REVIEW = "pages/2_GP_Summary.py"
WORKLIST = "pages/00_Worklist.py"
CHECKIN = str(APP / "pages/1_Patient_Checkin.py")
BANK = load_question_bank()


def open_page(page: str) -> AppTest:
    at = AppTest.from_file(HOME, default_timeout=120).run()
    return at.switch_page(page).run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


def test_navigation_lists_every_page_file():
    files = {p.relative_to(APP).as_posix() for p in (APP / "pages").glob("*.py")} | {"overview.py"}
    assert set(NAV_PAGES) == files


@pytest.mark.parametrize("page", NAV_PAGES)
def test_page_runs_without_errors(page):
    at = open_page(page)
    assert not at.exception, [e.value for e in at.exception]


# --- GP workflow ---------------------------------------------------------------------


def current_patient(at) -> str:
    return at.subheader[0].value.split(" · ")[0]


def open_first_flagged() -> tuple[AppTest, str]:
    """Open the review page on the first 'Review: deteriorating' patient in the worklist."""
    at = open_page(WORKLIST)
    table = at.dataframe[0].value
    pid = table.loc[table["Priority"] == "Review: deteriorating", "Patient"].iloc[0]
    at.session_state["selected_patient"] = pid
    at.switch_page(REVIEW).run()
    assert current_patient(at) == pid
    return at, pid


def test_gp_confirms_then_moves_to_next_patient():
    at, pid = open_first_flagged()
    next(r for r in at.radio if r.label == "Outcome").set_value("confirmed")
    button(at, "Save and next →").click().run()
    assert not at.exception, [e.value for e in at.exception]
    acts = at.session_state["gp_actions"]
    assert acts[-1]["patient_id"] == pid and acts[-1]["action"] == "confirmed"
    assert at.session_state["review_status"][pid] == "confirmed"
    assert current_patient(at) != pid, "Save and next should open the next patient"


def test_saving_without_a_choice_shows_an_error():
    at = open_page(REVIEW)
    button(at, "Save and stay").click().run()
    assert any("Choose an outcome" in e.value for e in at.error)
    assert not at.session_state["gp_actions"] if "gp_actions" in at.session_state else True


def test_letter_is_drafted_with_evidence_and_can_be_marked_sent():
    at = open_page(REVIEW)
    pid = current_patient(at)
    letter = next(t for t in at.text_area if t.label == "Letter").value
    assert "Request to review clinical priority" in letter and pid in letter
    assert "prioritisation decisions remain with the hospital clinical team" in letter
    button(at, "Mark as sent to hospital").click().run()
    assert at.session_state["gp_actions"][-1] == {
        **at.session_state["gp_actions"][-1], "patient_id": pid, "action": "priority_request"}


def test_review_page_opens_the_top_of_the_worklist():
    at = open_page(WORKLIST)
    top = at.dataframe[0].value["Patient"].iloc[0]
    at.switch_page(REVIEW).run()
    assert current_patient(at) == top


def test_acted_on_patients_leave_the_worklist():
    at, pid = open_first_flagged()
    at.switch_page(WORKLIST).run()
    before = list(at.dataframe[0].value["Patient"])
    at.switch_page(REVIEW).run()
    next(r for r in at.radio if r.label == "Outcome").set_value("confirmed")
    button(at, "Save and stay").click().run()
    at.switch_page(WORKLIST).run()
    after = list(at.dataframe[0].value["Patient"])
    assert pid not in after and len(after) == len(before) - 1


def test_worklist_shows_only_your_practice_and_puts_red_flags_first():
    at = open_page(WORKLIST)
    practice = at.session_state["gp_practice"]
    table = at.dataframe[0].value
    patients = generate_multispecialty_dataset()["patients"].set_index("patient_id")
    assert (patients.loc[list(table["Patient"]), "gp_practice"] == practice).all()
    order = {"Urgent: red flag": 1, "Review: deteriorating": 2, "Check answers": 3, "Monitor": 4}
    ranks = [order[p] for p in table["Priority"]]
    assert ranks == sorted(ranks)


# --- patient side (demo tools) ----------------------------------------------------------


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
