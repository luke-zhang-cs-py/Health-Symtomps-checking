"""Deterministic, rule-based flagging. No machine learning, no LLM.

Given a patient's baseline score and their check-ins, decide for each
check-in what happens next:

    flag            -> create a GP review item (status "pending")
    human_review    -> the answers look unreliable; a person checks the
                       response (for example, phones the patient) before
                       anything else happens. This is NOT a flag.
    no_action       -> nothing to do
    missing         -> a scheduled check-in was not answered
    rejected_extra  -> an extra (unscheduled) report beyond the cap; it
                       is not scored

A flag NEVER changes a patient's place in the queue. Nothing in this
module reads or writes queue position; a review item only carries a status
of "pending", "confirmed" or "not confirmed".

Every threshold comes from config/settings.yaml (see FlagRules.from_settings).
The plain-English explanation of each rule is in docs/flagging_logic.md.

The small rule functions (dropped_from_baseline, below_absolute,
is_implausible_jump, count_inconsistent_pairs) work on single numbers and
on numpy arrays, so the simulation uses exactly the same rules as the app.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Iterable, Sequence

import numpy as np

# Outcomes of a single check-in
FLAG = "flag"
HUMAN_REVIEW = "human_review"
NO_ACTION = "no_action"
MISSING = "missing"
REJECTED_EXTRA = "rejected_extra"

# Statuses a GP review item can have
REVIEW_PENDING = "pending"
REVIEW_CONFIRMED = "confirmed"
REVIEW_NOT_CONFIRMED = "not confirmed"
REVIEW_STATUSES = (REVIEW_PENDING, REVIEW_CONFIRMED, REVIEW_NOT_CONFIRMED)

# Reason codes, with the wording shown to GPs and in the docs
REASON_TEXT = {
    "drop_from_baseline": "Score has fallen by at least the drop threshold since baseline",
    "below_absolute": "Score is below the absolute threshold",
    "implausible_jump": "Score changed implausibly fast since the last check-in",
    "low_consistency": "Answers to related questions disagree",
    "missed_checkin": "Scheduled check-in not answered",
    "extra_report_cap": "Extra report not accepted: limit of extra reports in the window reached",
}


@dataclass(frozen=True)
class FlagRules:
    """All the numbers the flagging rules need, read from config/settings.yaml."""

    drop_threshold: float
    absolute_threshold: float
    implausible_jump: float
    pair_gap: int
    min_inconsistent_pairs: int
    related_pairs: tuple[tuple[str, str], ...]
    extra_max_per_window: int
    extra_window_days: int

    @classmethod
    def from_settings(cls, settings: dict[str, Any]) -> "FlagRules":
        """Build the rules from the loaded settings dictionary."""
        f = settings["flagging"]
        return cls(
            drop_threshold=f["drop_threshold"],
            absolute_threshold=f["absolute_threshold"],
            implausible_jump=f["implausible_jump"],
            pair_gap=f["consistency"]["pair_gap"],
            min_inconsistent_pairs=f["consistency"]["min_inconsistent_pairs"],
            related_pairs=tuple(tuple(p) for p in settings["questionnaire"]["related_pairs"]),
            extra_max_per_window=f["extra_reports"]["max_per_window"],
            extra_window_days=f["extra_reports"]["window_days"],
        )


@dataclass(frozen=True)
class CheckIn:
    """One check-in from a patient.

    score is None when a scheduled check-in was missed. items holds the
    individual answers ({item key: 0–4}) when we have them; it can be None
    (for example, a phone call where only the total was recorded), in
    which case the consistency check is skipped. scheduled is False for
    an extra report the patient chose to send.
    """

    date: date
    score: float | None
    items: dict[str, int] | None = None
    scheduled: bool = True


@dataclass(frozen=True)
class Decision:
    """What the rules decided about one check-in, and why."""

    checkin: CheckIn
    outcome: str
    reasons: tuple[str, ...] = ()
    change_from_baseline: float | None = None

    @property
    def reason_text(self) -> list[str]:
        """The reasons in plain English, for display."""
        return [REASON_TEXT[r] for r in self.reasons]


# ---------------------------------------------------------------------------
# Individual rules. Each is one line of logic so it is easy to explain.
# ---------------------------------------------------------------------------


def dropped_from_baseline(baseline, score, drop_threshold):
    """True when the score has fallen by drop_threshold points or more below baseline.

    Exactly drop_threshold counts as a drop. With no baseline (None) the rule
    cannot apply and returns False. Works on numbers or numpy arrays.
    """
    if baseline is None or score is None:
        return False
    return (baseline - score) >= drop_threshold


def below_absolute(score, absolute_threshold):
    """True when the score is strictly below absolute_threshold.

    A score exactly equal to the threshold is NOT below it. Works on
    numbers or numpy arrays.
    """
    if score is None:
        return False
    return score < absolute_threshold


def is_implausible_jump(previous_score, score, implausible_jump):
    """True when the score moved by implausible_jump points or more since the last answered check-in.

    Both directions count: a sudden big improvement is as suspicious as a
    sudden big fall. With no previous answered check-in it returns False.
    Works on numbers or numpy arrays (use NaN for "no previous score").
    """
    if previous_score is None or score is None:
        return False
    # NaN (no previous score) compares as False, so arrays need no special case.
    return abs(score - previous_score) >= implausible_jump


def count_inconsistent_pairs(items: dict[str, int], related_pairs, pair_gap: int) -> int:
    """Count related item pairs whose answers differ by pair_gap points or more.

    Example: "walk around your home" answered 4 (no difficulty) but "walk
    outside for 15 minutes" answered 0 (unable) is a gap of 4, so that pair
    is inconsistent.
    """
    return sum(1 for a, b in related_pairs if abs(items[a] - items[b]) >= pair_gap)


def count_inconsistent_pairs_matrix(items: np.ndarray, pair_index, pair_gap: int) -> np.ndarray:
    """The same check as count_inconsistent_pairs, for many responses at once.

    items is an (n_responses, n_items) array; pair_index is a list of
    (column_a, column_b) positions. Returns one count per response. Used by
    the simulation.
    """
    if len(pair_index) == 0:
        return np.zeros(items.shape[0], dtype=int)
    a = np.array([p[0] for p in pair_index])
    b = np.array([p[1] for p in pair_index])
    return (np.abs(items[:, a] - items[:, b]) >= pair_gap).sum(axis=1)


def has_low_consistency(items: dict[str, int] | None, rules: FlagRules) -> bool:
    """True when min_inconsistent_pairs or more related pairs disagree.

    A single disagreeing pair is allowed, because people's joints really do
    affect activities differently. Returns False when the item-level answers
    are not available.
    """
    if items is None:
        return False
    return count_inconsistent_pairs(items, rules.related_pairs, rules.pair_gap) >= rules.min_inconsistent_pairs


def extra_report_allowed(accepted_extra_dates: Iterable[date], new_date: date, rules: FlagRules) -> bool:
    """True when a new extra (unscheduled) report is within the cap.

    The cap is extra_max_per_window accepted extra reports in any
    extra_window_days-day period (by default 1 per 30 days). A report
    exactly 30 days after the last accepted one is allowed; 29 days after
    is not. Scheduled check-ins never count towards the cap, and rejected
    extra reports don't either.
    """
    recent = [d for d in accepted_extra_dates if 0 <= (new_date - d).days < rules.extra_window_days]
    return len(recent) < rules.extra_max_per_window


# ---------------------------------------------------------------------------
# Putting the rules together
# ---------------------------------------------------------------------------


def evaluate_checkin(
    baseline: float | None, previous_score: float | None, checkin: CheckIn, rules: FlagRules
) -> Decision:
    """Decide what happens after one check-in (ignoring the extra-report cap).

    Order matters, and is deliberate:
      1. Missed check-in -> "missing".
      2. Unreliable answers (low consistency or an implausible jump) ->
         "human_review". Data-quality checks come first, so a suspicious
         response is checked by a person instead of raising a flag.
      3. Drop from baseline or below the absolute threshold -> "flag".
      4. Otherwise -> "no_action".
    """
    if checkin.score is None:
        return Decision(checkin, MISSING, ("missed_checkin",))

    change = None if baseline is None else checkin.score - baseline

    review_reasons = []
    if has_low_consistency(checkin.items, rules):
        review_reasons.append("low_consistency")
    if is_implausible_jump(previous_score, checkin.score, rules.implausible_jump):
        review_reasons.append("implausible_jump")
    if review_reasons:
        return Decision(checkin, HUMAN_REVIEW, tuple(review_reasons), change)

    flag_reasons = []
    if dropped_from_baseline(baseline, checkin.score, rules.drop_threshold):
        flag_reasons.append("drop_from_baseline")
    if below_absolute(checkin.score, rules.absolute_threshold):
        flag_reasons.append("below_absolute")
    if flag_reasons:
        return Decision(checkin, FLAG, tuple(flag_reasons), change)

    return Decision(checkin, NO_ACTION, (), change)


def evaluate_history(baseline: float | None, checkins: Sequence[CheckIn], rules: FlagRules) -> list[Decision]:
    """Run the rules over a patient's check-ins in date order and return one Decision per check-in.

    - Extra reports over the cap are marked "rejected_extra" and not scored.
    - Missed check-ins are marked "missing" and skipped. The implausible-jump
      rule then compares with the last check-in that WAS answered.
    - "Previous score" means the last answered check-in, including one sent
      to human review. So a genuine sudden fall goes to human review once,
      and if the next check-in confirms the low score it is flagged.
    - The baseline itself is not in `checkins`; it is passed separately.
    """
    decisions: list[Decision] = []
    previous: float | None = baseline
    accepted_extra: list[date] = []

    for c in sorted(checkins, key=lambda c: c.date):
        if not c.scheduled:
            if not extra_report_allowed(accepted_extra, c.date, rules):
                decisions.append(Decision(c, REJECTED_EXTRA, ("extra_report_cap",)))
                continue
            accepted_extra.append(c.date)

        d = evaluate_checkin(baseline, previous, c, rules)
        decisions.append(d)
        if c.score is not None:
            previous = c.score
    return decisions


def first_flag(decisions: Sequence[Decision]) -> Decision | None:
    """Return the earliest "flag" decision, or None if the patient was never flagged."""
    return next((d for d in decisions if d.outcome == FLAG), None)


# ---------------------------------------------------------------------------
# Review items. These are the ONLY output of a flag.
# ---------------------------------------------------------------------------


def create_review_item(patient_id: str, decision: Decision) -> dict[str, Any]:
    """Turn a flag into a GP review item with status "pending".

    The item records who, when, the score and why. It deliberately has no
    queue-position field: a flag never moves anyone up or down the list.
    """
    if decision.outcome != FLAG:
        raise ValueError(f"Only flags create GP review items, got {decision.outcome!r}")
    return {
        "patient_id": patient_id,
        "created": decision.checkin.date,
        "score": decision.checkin.score,
        "change_from_baseline": decision.change_from_baseline,
        "reasons": list(decision.reasons),
        "status": REVIEW_PENDING,
    }


def set_review_status(item: dict[str, Any], status: str) -> dict[str, Any]:
    """Return a copy of the review item with a new status.

    The status must be "pending", "confirmed" or "not confirmed". Nothing
    else about the patient changes, queue position included.
    """
    if status not in REVIEW_STATUSES:
        raise ValueError(f"Status must be one of {REVIEW_STATUSES}, got {status!r}")
    return {**item, "status": status}
