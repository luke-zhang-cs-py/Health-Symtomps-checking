"""Tests for waitwatch/scoring.py, the v2 deterioration-scoring engine."""

import copy
import dataclasses
import inspect

import pytest

from waitwatch import scoring as sc
from waitwatch.config import load_settings
from waitwatch.question_bank import load_question_bank
from waitwatch.scoring import CheckIn

BANK = load_question_bank()
SETTINGS = load_settings()
RULES = sc.ScoringRules.from_settings(SETTINGS)
SPECIALTY = "orthopaedics"


def answers(level: float, specialty: str = SPECIALTY, **overrides) -> dict[str, int]:
    """Answers for every item at `level` (0 = best, 1 = worst), respecting direction."""
    out = {}
    for item in BANK.items_for(specialty):
        frac = level if item.higher_is_worse else 1 - level
        out[item.id] = round(item.min + frac * (item.max - item.min))
    out.update(overrides)
    return out


def stable_history(n: int, level: float = 0.3) -> list[CheckIn]:
    return [CheckIn(week=6 * i, responses=answers(level, global_change=1, more_medication=0)) for i in range(n)]


def run(current: CheckIn, history: list[CheckIn], specialty: str = SPECIALTY, rules=RULES) -> sc.Classification:
    return sc.classify(current, history[0], history, specialty, BANK, rules)


# --- a) normalise ------------------------------------------------------------


def test_normalise_respects_direction_and_range():
    item = BANK.item("daily_activity")  # 1–5, higher is worse
    assert sc.item_fraction(item, 1) == 0.0 and sc.item_fraction(item, 5) == 1.0
    flipped = dataclasses.replace(item, direction="higher_is_better")
    assert sc.item_fraction(flipped, 1) == 1.0 and sc.item_fraction(flipped, 5) == 0.0
    with pytest.raises(ValueError):
        sc.item_fraction(item, 6)


def test_normalise_domains_are_0_to_100_and_average_items():
    best = sc.normalise(answers(0.0), BANK.items_for(SPECIALTY))
    worst = sc.normalise(answers(1.0), BANK.items_for(SPECIALTY))
    assert all(v == 0 for v in best.values()) and all(v == 100 for v in worst.values())
    mixed = sc.normalise({"mood_low": 0, "mood_interest": 3}, BANK.items_for(SPECIALTY))
    assert mixed["mood"] == 50 and mixed["pain"] is None


# --- b) red flags ------------------------------------------------------------


@pytest.mark.parametrize("specialty", list(BANK.specialties))
def test_red_flag_override_always_wins(specialty):
    """A red flag beats perfect scores, terrible scores, jumps and inconsistent answers."""
    flags = BANK.red_flags_for(specialty)
    if not flags:
        pytest.skip("no red flags defined")
    for level in (0.0, 0.5, 1.0):
        current = CheckIn(60, answers(level, specialty, mood_low=0, mood_interest=3), {flags[0].id: True})
        result = run(current, stable_history(4), specialty)
        assert result.status == sc.URGENT_SELF_REFER
        assert any(sc.URGENT_MESSAGE in r for r in result.reasons)
        assert result.deterioration_index is None  # other scoring skipped


def test_red_flag_override_ignores_any_config():
    """Even settings that try to switch it off, or break every threshold, cannot stop it."""
    hostile = copy.deepcopy(SETTINGS)
    hostile["scoring"]["red_flags_enabled"] = False
    hostile["scoring"]["red_flag_override"] = False
    hostile["scoring"]["thresholds"].update(flag_index=1e9, monitor_index=1e9, severe_composite=1e9)
    hostile["scoring"]["consistency"].update(implausible_jump=0, min_inconsistent=0)
    rules = sc.ScoringRules.from_settings(hostile)
    flag = BANK.red_flags_for("ophthalmology")[0].id
    result = sc.classify(CheckIn(6, answers(0.0, "ophthalmology"), {flag: True}), stable_history(1)[0], [], "ophthalmology", BANK, rules)
    assert result.status == sc.URGENT_SELF_REFER
    assert "sudden vision loss" in result.reasons[0]


def test_red_flag_check_reads_no_settings():
    assert list(inspect.signature(sc.red_flag_check).parameters) == ["answers", "red_flags"]
    assert sc.red_flag_check({"x": False}).status is None
    assert sc.red_flag_check({"x": False, "y": True}).status == sc.URGENT_SELF_REFER


def test_red_flags_answered_no_do_not_trigger():
    flags = {rf.id: False for rf in BANK.red_flags_for(SPECIALTY)}
    result = run(CheckIn(24, answers(0.3, global_change=1, more_medication=0), flags), stable_history(4))
    assert result.status != sc.URGENT_SELF_REFER


# --- c) reliable change --------------------------------------------------------
# sd=2, r=0.875 gives SEdiff = 2 * sqrt(2 * 0.125) = 1.0 exactly, so RCI = change.


def test_rci_formula():
    assert sc.reliable_change(30, 10, sd=10, r=0.5) == 2.0  # SEdiff = 10 * sqrt(1) = 10
    assert sc.reliable_change(10, 30, sd=10, r=0.5) == -2.0


@pytest.mark.parametrize(
    "current, expected",
    [(1.96, True), (1.959999, False), (1.960001, True), (1.95, False), (1.97, True)],
)
def test_rci_threshold_boundaries(current, expected):
    rci = sc.reliable_change(current, 0.0, sd=2.0, r=0.875)
    assert rci == pytest.approx(current)
    assert sc.is_reliable_deterioration(rci, 1.96) is expected


def test_rci_float_noise_does_not_flip_the_boundary():
    # 19.6 / 10 is 1.9600000000000002 in raw floating point; rounding keeps it exactly 1.96.
    assert sc.reliable_change(19.6, 0, sd=10, r=0.5) == 1.96


def test_rci_rejects_bad_parameters():
    with pytest.raises(ValueError):
        sc.reliable_change(1, 0, sd=0, r=0.5)
    with pytest.raises(ValueError):
        sc.reliable_change(1, 0, sd=10, r=1.0)


# --- d) slope ------------------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 2])
def test_slope_is_none_with_fewer_than_three_checkins(n):
    assert sc.trajectory_slope([(i * 4, 10.0 * i) for i in range(n)]) is None


def test_slope_is_points_per_four_weeks():
    assert sc.trajectory_slope([(0, 10), (4, 12), (8, 14)]) == pytest.approx(2.0)
    assert sc.trajectory_slope([(0, 10), (2, 12), (4, 14)]) == pytest.approx(4.0)


def test_slope_uses_only_last_five_checkins():
    pts = [(0, 90), (4, 0), (8, 0), (12, 0), (16, 0), (20, 0)]  # old spike drops out
    assert sc.trajectory_slope(pts) == 0


def test_slope_none_when_all_same_week():
    assert sc.trajectory_slope([(5, 1), (5, 2), (5, 3)]) is None


# --- e) composite and weights ---------------------------------------------------


def test_composite_is_weighted_sum():
    assert sc.composite_score({"a": 100, "b": 0}, {"a": 0.25, "b": 0.75}) == 25


def test_composite_rescales_when_a_domain_is_missing():
    assert sc.composite_score({"a": 100, "b": None}, {"a": 0.25, "b": 0.75}) == 100


@pytest.mark.parametrize("weights", [{"a": 0.5, "b": 0.4}, {"a": 0.7, "b": 0.7}, {"a": 1.2, "b": -0.2}])
def test_weights_that_do_not_sum_to_one_raise_clear_error(weights):
    with pytest.raises(ValueError, match="must (sum to 1.0|not be negative)"):
        sc.composite_score({"a": 50, "b": 50}, weights)


def test_deterioration_index_weights_must_sum_to_one():
    bad = copy.deepcopy(SETTINGS)
    bad["scoring"]["deterioration_index"]["weights"]["slope"] = 0.5
    with pytest.raises(ValueError, match="sum to 1.0"):
        sc.ScoringRules.from_settings(bad)


# --- f) deterioration index -----------------------------------------------------


def test_deterioration_index_range_and_components():
    low, _ = sc.deterioration_index(0, None, 0.0, False, RULES)
    high, comps = sc.deterioration_index(5, 50.0, 1.0, True, RULES)
    assert low == 0 and high == 100
    assert all(0 <= v <= 1 for v in comps.values())
    improving, comps = sc.deterioration_index(0, -20.0, 0.0, False, RULES)
    assert comps["slope"] == 0 and improving == 0


# --- g) classify --------------------------------------------------------------


def test_stable_patient_is_stable_with_reasons():
    result = run(CheckIn(24, answers(0.3, global_change=1, more_medication=0)), stable_history(4))
    assert result.status == sc.STABLE
    assert result.reasons and all(isinstance(r, str) and r for r in result.reasons)


def test_steady_decline_is_flagged_with_reasons():
    hist = [CheckIn(6 * i, answers(0.2 + 0.1 * i, global_change=2, more_medication=0)) for i in range(5)]
    result = run(CheckIn(30, answers(0.75, global_change=2, more_medication=1)), hist)
    assert result.status == sc.FLAG_FOR_REVIEW
    assert result.reliable_domains and result.slope > 0
    assert any("Reliably worse" in r for r in result.reasons)


def test_implausible_jump_goes_to_human_check_not_flag():
    result = run(CheckIn(24, answers(1.0, global_change=2, more_medication=1)), stable_history(4, level=0.2))
    assert result.status == sc.HUMAN_CHECK
    assert any("hard to believe" in r for r in result.reasons)


def test_inconsistent_related_answers_go_to_human_check():
    current = answers(0.3, mood_low=0, mood_interest=3, daily_activity=1, work_caring=5, global_change=1)
    result = run(CheckIn(24, current), stable_history(4))
    assert result.status == sc.HUMAN_CHECK
    assert sum("disagree" in r for r in result.reasons) == 2


def test_single_inconsistency_is_tolerated():
    current = answers(0.3, mood_low=0, mood_interest=3, global_change=1, more_medication=0)
    assert run(CheckIn(24, current), stable_history(4)).status != sc.HUMAN_CHECK


def test_saying_better_while_scores_worsen_counts_as_inconsistency():
    found = sc.inconsistencies({"global_change": 0}, [], composite_change=25, bank=BANK, rules=RULES)
    assert found and "better" in found[0]


def test_very_high_burden_flags_even_without_change():
    # Composite ~88: severe, but no change from baseline and no trend.
    hist = stable_history(4, level=0.95)
    result = run(CheckIn(24, answers(0.95, global_change=1, more_medication=0)), hist)
    assert result.status == sc.FLAG_FOR_REVIEW
    assert any("symptom burden" in r for r in result.reasons)


def test_reliable_change_without_high_index_is_monitor():
    hist = stable_history(1, level=0.1)
    result = run(CheckIn(6, answers(0.3, global_change=1, more_medication=0)), hist)
    assert result.status == sc.MONITOR and result.reliable_domains


def test_every_status_has_reasons():
    cases = [
        run(CheckIn(24, answers(0.3, global_change=1, more_medication=0)), stable_history(4)),
        run(CheckIn(24, answers(1.0)), stable_history(4, 0.2)),
        run(CheckIn(6, answers(0.3, global_change=1, more_medication=0)), stable_history(1, 0.1)),
    ]
    for c in cases:
        assert c.status in sc.STATUSES and len(c.reasons) >= 1


# --- h) review queue -----------------------------------------------------------


def test_queue_orders_by_index_then_weeks_waited_and_keeps_only_flags():
    entries = [
        sc.QueueEntry("A", sc.FLAG_FOR_REVIEW, 60, 10),
        sc.QueueEntry("B", sc.FLAG_FOR_REVIEW, 80, 5),
        sc.QueueEntry("C", sc.FLAG_FOR_REVIEW, 60, 40),
        sc.QueueEntry("D", sc.MONITOR, 99, 99),
        sc.QueueEntry("E", sc.URGENT_SELF_REFER, 0, 99),
    ]
    assert [e.patient_id for e in sc.review_queue_rank(entries)] == ["B", "C", "A"]


def test_deprivation_is_not_an_input_to_ranking():
    """The queue cannot see deprivation: not in its inputs, its record type, or its signature."""
    fields = {f.name for f in dataclasses.fields(sc.QueueEntry)}
    assert fields == {"patient_id", "status", "deterioration_index", "weeks_waited"}
    banned = ("deprivation", "quintile", "nimdm", "postcode", "age", "sex", "trust")
    assert not any(b in f for f in fields for b in banned)
    assert list(inspect.signature(sc.review_queue_rank).parameters) == ["entries"]
    source = inspect.getsource(sc.review_queue_rank)
    assert "quintile" not in source and "deprivation" not in source.split('"""')[-1]


def test_ranking_is_identical_whatever_the_deprivation():
    """Patients identical except for deprivation quintile are ranked the same way, whichever quintile each has."""
    base = [("P1", 70, 20), ("P2", 70, 20), ("P3", 55, 30)]
    orders = set()
    for quintiles in ([1, 5, 3], [5, 1, 3], [3, 3, 3]):
        rows = [dict(patient_id=p, deterioration_index=i, weeks_waited=w, deprivation_quintile=q, status=sc.FLAG_FOR_REVIEW)
                for (p, i, w), q in zip(base, quintiles)]
        entries = [sc.QueueEntry(r["patient_id"], r["status"], r["deterioration_index"], r["weeks_waited"]) for r in rows]
        orders.add(tuple(e.patient_id for e in sc.review_queue_rank(entries)))
    assert orders == {("P1", "P2", "P3")}
