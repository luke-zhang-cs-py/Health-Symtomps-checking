"""Smoke tests for waitwatch/simulation.py (small runs, so they are fast)."""

import pandas as pd

from waitwatch.simulation import run_simulation, sensitivity, summarise


def test_simulation_is_reproducible():
    a = run_simulation(n_patients=500, seed=1)
    b = run_simulation(n_patients=500, seed=1)
    pd.testing.assert_frame_equal(a, b)


def test_checkins_on_never_detect_later_than_off():
    s = summarise(run_simulation(n_patients=2000, seed=2)).set_index("quintile")
    assert (s["pct_detected_on"] >= s["pct_detected_off"]).all()
    assert s.loc["All", "patients"] == 2000


def test_flags_only_count_after_true_deterioration():
    r = run_simulation(n_patients=2000, seed=3)
    flagged = r[r["flag_week"].notna()]
    assert (flagged["flag_week"] >= flagged["true_det_week"]).all()


def test_more_responses_means_more_checkins_answered():
    low = run_simulation(n_patients=1000, seed=4, response_multiplier=0.5)
    high = run_simulation(n_patients=1000, seed=4, response_multiplier=1.2)
    assert high["checkins_answered"].sum() > low["checkins_answered"].sum()


def test_sensitivity_grid_shape():
    g = sensitivity(deterioration_multipliers=[0.5, 1.0], response_multipliers=[1.0], n_patients=300)
    assert len(g) == 2
