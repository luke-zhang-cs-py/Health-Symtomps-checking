"""Smoke test: every Streamlit page runs without raising an exception.

Uses Streamlit's built-in AppTest, so no browser or server is needed.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app"
PAGES = ["Home.py", *sorted(p.relative_to(APP).as_posix() for p in (APP / "pages").glob("*.py"))]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_errors(page):
    at = AppTest.from_file(str(APP / page), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]


def test_start_page_has_patient_gp_and_open_statistics_sections():
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=120).run()  # opens on the start page
    assert not at.exception, [e.value for e in at.exception]
    html = " ".join(str(getattr(h, "body", "")) for h in at.get("html"))
    for anchor in ("for-patients", "for-gps", "open-statistics"):
        assert f'id="{anchor}"' in html, anchor
    labels = [m.label for m in at.metric]
    assert "Waiting-list flags to review" in labels  # GP worklist
    assert "Patients on the list" in labels  # open statistics
    assert any("Download every figure" in b.label for b in at.get("download_button"))


def test_patient_checkin_submission_creates_pending_review():
    at = AppTest.from_file(str(APP / "pages/1_Patient_Checkin.py"), default_timeout=60).run()
    patient = at.selectbox[0].value
    for radio in at.radio[2:]:  # first two radios are language and check-in type
        radio.set_value("A lot")
    at.button[0].click().run()  # the form's submit button
    assert not at.exception
    # A big sudden fall goes to human review first (implausible jump)...
    assert at.info[-1].value.startswith("Thank you. A member of the team"), at.info[-1].value
    # ...and the same answers next time confirm it, so it is flagged.
    at.button[0].click().run()
    assert at.warning, "a flag message should be shown"
    assert any(r["patient_id"] == patient for r in at.session_state["live_checkins"])
