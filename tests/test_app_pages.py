"""Smoke test: every Streamlit page runs without raising an exception (GP-facing site).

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


def button(at, label):
    return next(b for b in at.button if b.label == label)
