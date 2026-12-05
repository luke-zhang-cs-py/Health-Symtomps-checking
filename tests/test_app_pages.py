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


def test_practice_dashboard_is_removed():
    # The practice dashboard page was removed: Health check reports is the start page.
    home = (APP / "Home.py").read_text(encoding="utf-8")
    assert not (APP / "overview.py").exists()
    assert "Practice dashboard" not in home
    assert 'st.Page("pages/5_Health_Check_Reports.py", title="Health check reports", icon="📋", default=True)' in home


def test_start_page_is_health_check_reports():
    at = AppTest.from_file(str(APP / "Home.py"), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.title[0].value == "Health check reports"
