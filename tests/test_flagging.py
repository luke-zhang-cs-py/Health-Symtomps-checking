"""Tests for waitwatch/flagging.py. One test (or more) per rule, including edge cases."""

from datetime import date, timedelta

import numpy as np
import pytest

from waitwatch import flagging as fl
from waitwatch import questionnaire as q
from waitwatch.config import load_settings
from waitwatch.flagging import CheckIn

SETTINGS = load_settings()
RULES = fl.FlagRules.from_settings(SETTINGS)
DROP = RULES.drop_threshold
ABS = RULES.absolute_threshold
JUMP = RULES.implausible_jump
D0 = date(2026, 1, 5)


def day(n: int) -> date:
    return D0 + timedelta(days=n)


def consistent_items(per_item: int = 3) -> dict[str, int]:
    return {k: per_item for k in q.ITEM_KEYS}


def inconsistent_items(n_bad_pairs: int) -> dict[str, int]:
    """Items where exactly n_bad_pairs related pairs differ by 4 points."""
    items = consistent_items(2)
    for a, b in RULES.related_pairs[:n_bad_pairs]:
        items[a], items[b] = 4, 0
    return items


# --- config sanity ---------------------------------------------------------


def test_thresholds_come_from_settings():
    f = SETTINGS["flagging"]
    assert (DROP, ABS, JUMP) == (f["drop_threshold"], f["absolute_threshold"], f["implausible_jump"])


def test_related_pairs_refer_to_real_items():
    for a, b in RULES.related_pairs:
        assert a in q.ITEM_KEYS and b in q.ITEM_KEYS


def test_drop_rule_can_fire_before_jump_rule():
    # Otherwise a sudden drop would always go to human review first, which is intended,
    # but a gradual drop must still be able to flag.
    assert DROP < JUMP


# --- drop from baseline ----------------------------------------------------


def test_drop_exactly_at_threshold_flags():
    assert fl.dropped_from_baseline(30, 30 - DROP, DROP)


def test_drop_one_below_threshold_does_not_flag():
    assert not fl.dropped_from_baseline(30, 30 - DROP + 1, DROP)


def test_improvement_is_not_a_drop():
    assert not fl.dropped_from_baseline(20, 30, DROP)


def test_drop_with_no_baseline_is_false():
    assert not fl.dropped_from_baseline(None, 5, DROP)


# --- absolute threshold ----------------------------------------------------


def test_score_exactly_at_absolute_threshold_does_not_flag():
    assert not fl.below_absolute(ABS, ABS)


def test_score_just_below_absolute_threshold_flags():
    assert fl.below_absolute(ABS - 1, ABS)


# --- implausible jump ------------------------------------------------------


def test_jump_exactly_at_threshold_is_implausible():
    assert fl.is_implausible_jump(30, 30 - JUMP, JUMP)


def test_jump_just_under_threshold_is_plausible():
    assert not fl.is_implausible_jump(30, 30 - JUMP + 1, JUMP)


def test_upward_jump_is_also_implausible():
    assert fl.is_implausible_jump(10, 10 + JUMP, JUMP)


def test_no_previous_score_means_no_jump():
    assert not fl.is_implausible_jump(None, 5, JUMP)


# --- consistency -----------------------------------------------------------


def test_one_inconsistent_pair_is_tolerated():
    assert not fl.has_low_consistency(inconsistent_items(RULES.min_inconsistent_pairs - 1), RULES)


def test_enough_inconsistent_pairs_is_low_consistency():
    assert fl.has_low_consistency(inconsistent_items(RULES.min_inconsistent_pairs), RULES)


def test_pair_gap_exactly_at_threshold_counts():
    items = consistent_items(2)
    a, b = RULES.related_pairs[0]
    items[a], items[b] = 0, RULES.pair_gap
    assert fl.count_inconsistent_pairs(items, RULES.related_pairs, RULES.pair_gap) == 1
    items[b] = RULES.pair_gap - 1
    assert fl.count_inconsistent_pairs(items, RULES.related_pairs, RULES.pair_gap) == 0


def test_no_items_means_consistency_check_skipped():
    assert not fl.has_low_consistency(None, RULES)


def test_matrix_version_matches_dict_version():
    rows = [consistent_items(), inconsistent_items(1), inconsistent_items(3)]
    matrix = np.array([[r[k] for k in q.ITEM_KEYS] for r in rows])
    idx = [(q.ITEM_KEYS.index(a), q.ITEM_KEYS.index(b)) for a, b in RULES.related_pairs]
    expected = [fl.count_inconsistent_pairs(r, RULES.related_pairs, RULES.pair_gap) for r in rows]
    assert fl.count_inconsistent_pairs_matrix(matrix, idx, RULES.pair_gap).tolist() == expected


# --- evaluate_checkin: precedence -----------------------------------------


def test_stable_score_is_no_action():
    d = fl.evaluate_checkin(30, 30, CheckIn(day(84), 29), RULES)
    assert d.outcome == fl.NO_ACTION and d.change_from_baseline == -1


def test_gradual_drop_flags_with_reason():
    d = fl.evaluate_checkin(30, 30 - DROP + 2, CheckIn(day(84), 30 - DROP), RULES)
    assert d.outcome == fl.FLAG
    assert d.reasons == ("drop_from_baseline",)


def test_both_flag_reasons_reported():
    d = fl.evaluate_checkin(ABS + DROP - 1, ABS, CheckIn(day(84), ABS - 1), RULES)
    assert d.outcome == fl.FLAG
    assert set(d.reasons) == {"drop_from_baseline", "below_absolute"}


def test_implausible_jump_goes_to_human_review_not_flag():
    d = fl.evaluate_checkin(40, 40, CheckIn(day(84), 40 - JUMP), RULES)
    assert d.outcome == fl.HUMAN_REVIEW
    assert "implausible_jump" in d.reasons


def test_low_consistency_goes_to_human_review_not_flag():
    items = inconsistent_items(RULES.min_inconsistent_pairs)
    d = fl.evaluate_checkin(48, 30, CheckIn(day(84), q.score(items), items), RULES)
    assert d.outcome == fl.HUMAN_REVIEW
    assert d.reasons == ("low_consistency",)


def test_missed_checkin_is_missing():
    d = fl.evaluate_checkin(30, 30, CheckIn(day(84), None), RULES)
    assert d.outcome == fl.MISSING


# --- evaluate_history: missing check-ins, sustained falls, cap ------------


def test_missing_checkins_are_skipped_and_jump_compares_last_answered():
    history = [
        CheckIn(day(84), 30),
        CheckIn(day(168), None),
        CheckIn(day(252), None),
        CheckIn(day(336), 30 - JUMP),
    ]
    outcomes = [d.outcome for d in fl.evaluate_history(30, history, RULES)]
    assert outcomes == [fl.NO_ACTION, fl.MISSING, fl.MISSING, fl.HUMAN_REVIEW]


def test_all_checkins_missing_never_flags():
    history = [CheckIn(day(84 * i), None) for i in range(1, 5)]
    decisions = fl.evaluate_history(30, history, RULES)
    assert fl.first_flag(decisions) is None


def test_genuine_sudden_fall_is_reviewed_then_flagged_next_time():
    low = 40 - JUMP
    history = [CheckIn(day(84), low), CheckIn(day(168), low)]
    outcomes = [d.outcome for d in fl.evaluate_history(40, history, RULES)]
    assert outcomes == [fl.HUMAN_REVIEW, fl.FLAG]


def test_checkins_are_evaluated_in_date_order():
    history = [CheckIn(day(168), 30 - DROP), CheckIn(day(84), 30)]
    decisions = fl.evaluate_history(30, history, RULES)
    assert [d.checkin.date for d in decisions] == [day(84), day(168)]


def test_extra_report_cap_rejects_second_report_within_window():
    w = RULES.extra_window_days
    history = [
        CheckIn(day(10), 28, scheduled=False),
        CheckIn(day(10 + w - 1), 20, scheduled=False),  # too soon
        CheckIn(day(10 + w), 20, scheduled=False),  # exactly one window later: allowed
    ]
    outcomes = [d.outcome for d in fl.evaluate_history(30, history, RULES)]
    assert outcomes[1] == fl.REJECTED_EXTRA
    assert outcomes[0] != fl.REJECTED_EXTRA and outcomes[2] != fl.REJECTED_EXTRA


def test_scheduled_checkins_do_not_count_towards_cap():
    history = [
        CheckIn(day(10), 29),
        CheckIn(day(12), 28, scheduled=False),
        CheckIn(day(14), 28),
    ]
    outcomes = [d.outcome for d in fl.evaluate_history(30, history, RULES)]
    assert fl.REJECTED_EXTRA not in outcomes


def test_rejected_extra_report_is_not_scored_and_cannot_flag():
    history = [
        CheckIn(day(1), 29, scheduled=False),
        CheckIn(day(2), 5, scheduled=False),  # would flag, but over the cap
    ]
    decisions = fl.evaluate_history(30, history, RULES)
    assert fl.first_flag(decisions) is None


def test_extra_report_allowed_counts_only_recent_accepted_reports():
    assert fl.extra_report_allowed([], day(0), RULES)
    assert not fl.extra_report_allowed([day(0)], day(1), RULES)
    assert fl.extra_report_allowed([day(0)], day(RULES.extra_window_days), RULES)


# --- review items and queue position --------------------------------------


def test_flag_creates_pending_review_item_without_queue_fields():
    d = fl.evaluate_checkin(30, 30 - DROP, CheckIn(day(84), 30 - DROP), RULES)
    item = fl.create_review_item("P00001", d)
    assert item["status"] == fl.REVIEW_PENDING
    assert not any("queue" in k or "position" in k or "priority" in k for k in item)


def test_flagging_never_changes_patient_record():
    patient = {"id": "P00001", "queue_position": 412, "baseline_score": 30}
    before = dict(patient)
    decisions = fl.evaluate_history(patient["baseline_score"], [CheckIn(day(84), 30 - DROP)], RULES)
    fl.create_review_item(patient["id"], fl.first_flag(decisions))
    assert patient == before


def test_only_flags_create_review_items():
    d = fl.evaluate_checkin(30, 30, CheckIn(day(84), 30), RULES)
    with pytest.raises(ValueError):
        fl.create_review_item("P00001", d)


@pytest.mark.parametrize("status", fl.REVIEW_STATUSES)
def test_valid_review_statuses(status):
    d = fl.evaluate_checkin(30, 6, CheckIn(day(84), 5), RULES)
    item = fl.create_review_item("P00001", d)
    updated = fl.set_review_status(item, status)
    assert updated["status"] == status and item["status"] == fl.REVIEW_PENDING


def test_invalid_review_status_rejected():
    d = fl.evaluate_checkin(30, 6, CheckIn(day(84), 5), RULES)
    with pytest.raises(ValueError):
        fl.set_review_status(fl.create_review_item("P00001", d), "urgent")


# --- array versions used by the simulation --------------------------------


def test_rules_work_on_arrays_with_nan_as_no_previous():
    prev = np.array([np.nan, 30.0, 30.0])
    now = np.array([5.0, 30.0 - JUMP, 29.0])
    assert fl.is_implausible_jump(prev, now, JUMP).tolist() == [False, True, False]
    assert fl.below_absolute(np.array([ABS - 1, ABS]), ABS).tolist() == [True, False]
    assert fl.dropped_from_baseline(np.array([30, 30]), np.array([30 - DROP, 30 - DROP + 1]), DROP).tolist() == [
        True,
        False,
    ]


# --- questionnaire ---------------------------------------------------------


def test_questionnaire_scores_0_to_48():
    assert q.score({k: 0 for k in q.ITEM_KEYS}) == 0
    assert q.score({k: 4 for k in q.ITEM_KEYS}) == q.MAX_SCORE == 48


def test_questionnaire_rejects_incomplete_or_out_of_range():
    items = consistent_items()
    del items["rest"]
    with pytest.raises(ValueError):
        q.score(items)
    with pytest.raises(ValueError):
        q.score({**consistent_items(), "rest": 5})


def test_every_item_has_both_languages():
    for item in q.ITEMS:
        assert set(item.text) == set(q.LANGUAGES)
