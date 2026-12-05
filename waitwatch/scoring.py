"""Deterministic deterioration scoring for the multi-specialty questionnaire (v2).

Pure functions only: no machine learning, no LLM, no randomness, no I/O.
The same answers and settings always give the same result. Every number comes
from config/questionnaire.yaml (domains) or config/settings.yaml (scoring:).

The steps, in the order classify() runs them:

  b) red_flag_check()       any red flag "yes" -> URGENT_SELF_REFER, stop.
                            Hard-coded: no config value can turn this off.
  a) normalise()            each domain -> 0–100, higher = worse
  e) composite_score()      weighted sum of domains -> 0–100
     (consistency checks)   implausible jump / contradictory answers -> HUMAN_CHECK
  c) reliable_change()      per-domain RCI against baseline; >= 1.96 = reliable deterioration
  d) trajectory_slope()     OLS slope of the composite over the last 3–5 check-ins
  f) deterioration_index()  reliable change + slope + function + medication -> 0–100
  g) classify()             FLAG_FOR_REVIEW / MONITOR / STABLE, with reasons
  h) review_queue_rank()    order flagged patients for the GP (never uses deprivation)

A flag NEVER changes anyone's hospital waiting-list position. It only puts the
patient on a GP review list. The plain-English walkthrough is in
docs/scoring_algorithm.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Iterable, Mapping, Sequence

if TYPE_CHECKING:  # imported only for type hints, to avoid a circular import
    from waitwatch.question_bank import Item, QuestionBank, RedFlag

URGENT_SELF_REFER = "URGENT_SELF_REFER"
FLAG_FOR_REVIEW = "FLAG_FOR_REVIEW"
HUMAN_CHECK = "HUMAN_CHECK"
MONITOR = "MONITOR"
STABLE = "STABLE"
STATUSES = (URGENT_SELF_REFER, FLAG_FOR_REVIEW, HUMAN_CHECK, MONITOR, STABLE)

# Shown to the patient whenever a red flag is answered "yes". Not configurable.
URGENT_MESSAGE = "Contact your GP today or call 999 / go to ED if severe."

WEIGHT_TOLERANCE = 1e-6


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


def validate_weights(weights: Mapping[str, float], what: str = "Weights") -> None:
    """Raise ValueError unless the weights are all zero or more and add up to 1.

    The message lists every weight and the total, so the mistake is easy to find.
    """
    if not weights:
        raise ValueError(f"{what}: no weights given")
    negative = {k: w for k, w in weights.items() if w < 0}
    if negative:
        raise ValueError(f"{what} must not be negative: {negative}")
    total = sum(weights.values())
    if abs(total - 1.0) > WEIGHT_TOLERANCE:
        listed = ", ".join(f"{k} {w:g}" for k, w in weights.items())
        raise ValueError(f"{what} must sum to 1.0, but they sum to {total:g} ({listed})")


@dataclass(frozen=True)
class ScoringRules:
    """Every tunable number the engine uses, read from settings.yaml (scoring:)."""

    rci_threshold: float
    slope_min_checkins: int
    slope_max_checkins: int
    slope_per_weeks: float
    di_weights: dict[str, float]
    rc_domains_for_max: int
    slope_for_max: float
    flag_index: float
    monitor_index: float
    severe_composite: float
    monitor_slope: float
    implausible_jump: float
    pair_gap: float
    global_contradiction_points: float
    min_inconsistent: int

    @classmethod
    def from_settings(cls, settings: Mapping[str, Any]) -> "ScoringRules":
        """Build the rules from the loaded settings, checking the index weights sum to 1."""
        s = settings["scoring"]
        di = s["deterioration_index"]
        weights = dict(di["weights"])
        expected = {"reliable_change", "slope", "functional_impact", "more_medication"}
        if set(weights) != expected:
            raise ValueError(f"scoring.deterioration_index.weights must have exactly {sorted(expected)}, got {sorted(weights)}")
        validate_weights(weights, "scoring.deterioration_index.weights")
        t, c, sl = s["thresholds"], s["consistency"], s["slope"]
        return cls(
            rci_threshold=float(s["rci_threshold"]),
            slope_min_checkins=int(sl["min_checkins"]),
            slope_max_checkins=int(sl["max_checkins"]),
            slope_per_weeks=float(sl["per_weeks"]),
            di_weights=weights,
            rc_domains_for_max=int(di["reliable_change_domains_for_max"]),
            slope_for_max=float(di["slope_for_max"]),
            flag_index=float(t["flag_index"]),
            monitor_index=float(t["monitor_index"]),
            severe_composite=float(t["severe_composite"]),
            monitor_slope=float(t["monitor_slope"]),
            implausible_jump=float(c["implausible_jump"]),
            pair_gap=float(c["pair_gap"]),
            global_contradiction_points=float(c["global_contradiction_points"]),
            min_inconsistent=int(c["min_inconsistent"]),
        )


@dataclass(frozen=True)
class CheckIn:
    """One set of answers. `week` counts from when the patient joined the list.

    responses: {item id: value}. red_flags: {red flag id: True/False}.
    """

    week: float
    responses: Mapping[str, int]
    red_flags: Mapping[str, bool] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# a) Normalising
# ---------------------------------------------------------------------------


def item_fraction(item: "Item", value: float) -> float:
    """Turn one answer into a number from 0 (best) to 1 (worst), respecting the item's direction.

    Example: daily_activity is 1–5 with higher = worse, so 1 -> 0.0, 3 -> 0.5, 5 -> 1.0.
    For a higher_is_better item the scale is flipped.
    """
    if not item.min <= value <= item.max:
        raise ValueError(f"{item.id}: answer {value} is outside {item.min}–{item.max}")
    frac = (value - item.min) / (item.max - item.min)
    return frac if item.higher_is_worse else 1.0 - frac


def normalise(responses: Mapping[str, float], items: Iterable["Item"]) -> dict[str, float | None]:
    """Score each domain from 0 (best) to 100 (worst).

    A domain's score is the average of its answered items' fractions, times 100.
    A domain with no answered items is None (left out of the composite).
    """
    totals: dict[str, list[float]] = {}
    for item in items:
        totals.setdefault(item.domain, [])
        if item.id in responses and responses[item.id] is not None:
            totals[item.domain].append(item_fraction(item, responses[item.id]))
    return {d: (100.0 * sum(v) / len(v) if v else None) for d, v in totals.items()}


# ---------------------------------------------------------------------------
# b) Red flags
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RedFlagResult:
    """Which red flags were answered yes. status is URGENT_SELF_REFER if any, else None."""

    triggered: tuple[str, ...]
    status: str | None
    message: str | None


def red_flag_check(answers: Mapping[str, bool], red_flags: Sequence["RedFlag"] = ()) -> RedFlagResult:
    """Return URGENT_SELF_REFER if ANY red flag was answered yes.

    This reads no settings at all, deliberately: the override cannot be
    switched off by configuration. `red_flags` is only used to give the
    triggered flags readable names.
    """
    names = {rf.id: rf.label["en"] for rf in red_flags}
    triggered = tuple(names.get(k, k) for k, v in answers.items() if bool(v))
    if triggered:
        return RedFlagResult(triggered, URGENT_SELF_REFER, URGENT_MESSAGE)
    return RedFlagResult((), None, None)


# ---------------------------------------------------------------------------
# c) Reliable change
# ---------------------------------------------------------------------------


def reliable_change(current: float, baseline: float, sd: float, r: float) -> float:
    """Reliable change index: RCI = (current − baseline) / SEdiff, with SEdiff = SD × √(2 × (1 − r)).

    Domain scores are higher = worse, so a positive RCI means getting worse.
    The result is rounded to 6 decimal places so threshold comparisons don't
    depend on floating-point noise (e.g. 1.9600000000000002).
    """
    if sd <= 0 or not 0 <= r < 1:
        raise ValueError(f"RCI needs sd > 0 and 0 <= r < 1, got sd={sd}, r={r}")
    se_diff = sd * math.sqrt(2.0 * (1.0 - r))
    return round((current - baseline) / se_diff, 6)


def is_reliable_deterioration(rci: float | None, threshold: float = 1.96) -> bool:
    """True when the RCI is at or above the threshold (exactly 1.96 counts)."""
    return rci is not None and rci >= threshold


def domain_rcis(
    current: Mapping[str, float | None], baseline: Mapping[str, float | None], bank: "QuestionBank"
) -> dict[str, float]:
    """RCI for every domain that has a score now and at baseline and allows reliable change."""
    out = {}
    for key, dom in bank.domains.items():
        if dom.reliable_change and current.get(key) is not None and baseline.get(key) is not None:
            out[key] = reliable_change(current[key], baseline[key], dom.sd, dom.test_retest_r)
    return out


# ---------------------------------------------------------------------------
# d) Trend
# ---------------------------------------------------------------------------


def trajectory_slope(
    points: Sequence[tuple[float, float]], min_points: int = 3, max_points: int = 5, per_weeks: float = 4.0
) -> float | None:
    """Ordinary least squares slope of the composite score over the most recent check-ins.

    points: (week, composite) pairs in time order. Uses the last max_points.
    Returns composite points per `per_weeks` weeks (positive = getting worse),
    or None with fewer than min_points check-ins (or if they share one week).
    """
    pts = [(float(w), float(c)) for w, c in points if c is not None][-max_points:]
    if len(pts) < min_points:
        return None
    n = len(pts)
    mx = sum(w for w, _ in pts) / n
    my = sum(c for _, c in pts) / n
    sxx = sum((w - mx) ** 2 for w, _ in pts)
    if sxx == 0:
        return None
    sxy = sum((w - mx) * (c - my) for w, c in pts)
    return round(sxy / sxx * per_weeks, 6)


# ---------------------------------------------------------------------------
# e) Composite
# ---------------------------------------------------------------------------


def composite_score(domain_scores: Mapping[str, float | None], weights: Mapping[str, float]) -> float | None:
    """Weighted sum of domain scores (0–100, higher = worse).

    The weights must sum to 1 (ValueError otherwise). If some domains have no
    answers, the remaining weights are scaled up so they still sum to 1.
    """
    validate_weights(weights, "Composite (domain) weights")
    present = {d: s for d, s in domain_scores.items() if s is not None and d in weights}
    total_w = sum(weights[d] for d in present)
    if not present or total_w == 0:
        return None
    return sum(weights[d] * s for d, s in present.items()) / total_w


# ---------------------------------------------------------------------------
# f) Deterioration index
# ---------------------------------------------------------------------------


def functional_impact(responses: Mapping[str, float], bank: "QuestionBank") -> float | None:
    """How much the condition limits daily life right now: the mean of daily_activity and work_caring on a 0–1 scale."""
    vals = [item_fraction(bank.item(i), responses[i]) for i in ("daily_activity", "work_caring") if responses.get(i) is not None]
    return sum(vals) / len(vals) if vals else None


def deterioration_index(
    n_reliable_domains: int,
    slope: float | None,
    functional: float | None,
    more_medication: bool,
    rules: ScoringRules,
) -> tuple[float, dict[str, float]]:
    """Combine four signals into one 0–100 deterioration index. Returns (index, components).

    Each component is scaled to 0–1 first:
      reliable_change    reliably worse domains ÷ reliable_change_domains_for_max (capped at 1)
      slope              worsening slope ÷ slope_for_max (0 if improving or no trend yet)
      functional_impact  current daily_activity + work_caring level
      more_medication    1 if the patient needed more medication, else 0
    The index is 100 × the weighted sum (weights from settings, summing to 1).
    """
    components = {
        "reliable_change": min(1.0, n_reliable_domains / rules.rc_domains_for_max),
        "slope": 0.0 if slope is None else max(0.0, min(1.0, slope / rules.slope_for_max)),
        "functional_impact": 0.0 if functional is None else functional,
        "more_medication": 1.0 if more_medication else 0.0,
    }
    index = 100.0 * sum(rules.di_weights[k] * v for k, v in components.items())
    return round(index, 6), components


# ---------------------------------------------------------------------------
# Consistency (feeds HUMAN_CHECK)
# ---------------------------------------------------------------------------


def inconsistencies(
    responses: Mapping[str, float],
    pairs: Sequence[tuple[str, str]],
    composite_change: float | None,
    bank: "QuestionBank",
    rules: ScoringRules,
) -> list[str]:
    """List the ways this check-in contradicts itself, in plain English.

    - related items (e.g. daily_activity vs work_caring) far apart on the 0–1 scale
    - saying "better" while the composite rose a lot, or "worse" while it fell a lot
    """
    found = []
    for a, b in pairs:
        if responses.get(a) is None or responses.get(b) is None:
            continue
        gap = abs(item_fraction(bank.item(a), responses[a]) - item_fraction(bank.item(b), responses[b]))
        if gap >= rules.pair_gap:
            found.append(f"Answers to related questions disagree ({_nice(a)} vs {_nice(b)}).")
    g = responses.get("global_change")
    if g is not None and composite_change is not None:
        frac = item_fraction(bank.item("global_change"), g)
        if frac == 0.0 and composite_change >= rules.global_contradiction_points:
            found.append(f"Said 'better' but the overall score got worse by {composite_change:.0f} points.")
        if frac == 1.0 and composite_change <= -rules.global_contradiction_points:
            found.append(f"Said 'worse' but the overall score improved by {-composite_change:.0f} points.")
    return found


def _nice(item_id: str) -> str:
    return item_id.replace("_", " ")


# ---------------------------------------------------------------------------
# g) Classification
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Classification:
    """The engine's decision about one check-in, with every number behind it."""

    status: str
    reasons: tuple[str, ...]
    composite: float | None = None
    previous_composite: float | None = None
    domain_scores: dict[str, float | None] = field(default_factory=dict)
    baseline_domain_scores: dict[str, float | None] = field(default_factory=dict)
    rcis: dict[str, float] = field(default_factory=dict)
    reliable_domains: tuple[str, ...] = ()
    slope: float | None = None
    deterioration_index: float | None = None
    index_components: dict[str, float] = field(default_factory=dict)
    red_flags: tuple[str, ...] = ()


def classify(
    current: CheckIn,
    baseline: CheckIn,
    history: Sequence[CheckIn],
    specialty: str,
    bank: "QuestionBank",
    rules: ScoringRules,
    earlier_composites: Sequence[float | None] | None = None,
) -> Classification:
    """Decide what happens after one check-in, and say why in plain English.

    current   this check-in
    baseline  the patient's first check-in (when they joined the list)
    history   earlier answered check-ins in time order, baseline first, not including `current`
    earlier_composites  optional: the composite score of each check-in in `history`, if the
              caller already has them (saves recomputing; must match `history`)
    Returns one of URGENT_SELF_REFER, HUMAN_CHECK, FLAG_FOR_REVIEW, MONITOR, STABLE.
    """
    # b) Red flags always win. Nothing else is calculated. Not configurable.
    rf = red_flag_check(current.red_flags, bank.red_flags_for(specialty))
    if rf.status:
        reasons = tuple(f"Red flag reported: {name}." for name in rf.triggered) + (
            f"Patient told: \"{URGENT_MESSAGE}\"",
            "All other scoring was skipped.",
        )
        return Classification(URGENT_SELF_REFER, reasons, red_flags=rf.triggered)

    items = bank.items_for(specialty)
    weights = bank.domain_weights
    domains = normalise(current.responses, items)
    base_domains = normalise(baseline.responses, items)
    composite = composite_score(domains, weights)
    if earlier_composites is not None and len(earlier_composites) != len(history):
        raise ValueError("earlier_composites must have one entry per check-in in history")
    earlier = (
        list(earlier_composites)
        if earlier_composites is not None
        else [composite_score(normalise(c.responses, items), weights) for c in history]
    )
    previous = next((c for c in reversed(earlier) if c is not None), None)
    change = None if composite is None or previous is None else composite - previous

    # Data quality before flags: an unreliable response goes to a person first.
    check = []
    if change is not None and abs(change) >= rules.implausible_jump:
        check.append(
            f"Overall score moved from {previous:.0f} to {composite:.0f} ({abs(change):.0f} points) since the last "
            f"check-in. More than {rules.implausible_jump:.0f} points at once is hard to believe."
        )
    contradictions = inconsistencies(current.responses, bank.consistency_pairs_for(specialty), change, bank, rules)
    if len(contradictions) >= rules.min_inconsistent:
        check.extend(contradictions)
    rcis = domain_rcis(domains, base_domains, bank)
    reliable = tuple(d for d, v in rcis.items() if is_reliable_deterioration(v, rules.rci_threshold))
    points = [(c.week, s) for c, s in zip(history, earlier)] + [(current.week, composite)]
    slope = trajectory_slope(points, rules.slope_min_checkins, rules.slope_max_checkins, rules.slope_per_weeks)
    functional = functional_impact(current.responses, bank)
    more_med = bool(current.responses.get("more_medication"))
    index, components = deterioration_index(len(reliable), slope, functional, more_med, rules)
    detail = dict(
        composite=composite, previous_composite=previous, domain_scores=domains, baseline_domain_scores=base_domains,
        rcis=rcis, reliable_domains=reliable, slope=slope, deterioration_index=index, index_components=components,
    )
    if check:
        return Classification(HUMAN_CHECK, tuple(check) + ("A person should check these answers before anything else happens.",), **detail)

    # The signals behind the index, worded for a GP.
    signals = _signal_reasons(bank, rcis, reliable, slope, functional, more_med, rules)
    if index >= rules.flag_index or (composite is not None and composite >= rules.severe_composite):
        lead = []
        if index >= rules.flag_index:
            lead.append(f"Deterioration index {index:.0f}/100 is at or above the review threshold of {rules.flag_index:.0f}.")
        if composite is not None and composite >= rules.severe_composite:
            lead.append(f"Overall symptom burden {composite:.0f}/100 is at or above {rules.severe_composite:.0f}.")
        return Classification(FLAG_FOR_REVIEW, tuple(lead + signals), **detail)

    worsening = slope is not None and slope >= rules.monitor_slope
    if index >= rules.monitor_index or reliable or worsening:
        lead = f"Deterioration index {index:.0f}/100 is below the review threshold of {rules.flag_index:.0f}"
        lead += f" but at or above the monitor level of {rules.monitor_index:.0f}." if index >= rules.monitor_index else ", but some signs of worsening need watching."
        return Classification(MONITOR, (lead,) + tuple(signals), **detail)

    return Classification(
        STABLE,
        (f"Deterioration index {index:.0f}/100 is below the monitor level of {rules.monitor_index:.0f}.",) + tuple(signals),
        **detail,
    )


def _signal_reasons(bank, rcis, reliable, slope, functional, more_med, rules) -> list[str]:
    out = []
    if reliable:
        names = ", ".join(f"{bank.domains[d].label['en'].lower()} (RCI {rcis[d]:.1f})" for d in reliable)
        out.append(f"Reliably worse than baseline: {names}. Threshold {rules.rci_threshold:g}.")
    else:
        out.append(f"No domain has reliably worsened since baseline (all RCIs below {rules.rci_threshold:g}).")
    if slope is None:
        out.append(f"Fewer than {rules.slope_min_checkins} check-ins, so no trend yet.")
    elif slope >= rules.monitor_slope:
        out.append(f"Getting worse by {slope:.1f} points every {rules.slope_per_weeks:g} weeks over recent check-ins.")
    elif slope <= -rules.monitor_slope:
        out.append(f"Improving by {-slope:.1f} points every {rules.slope_per_weeks:g} weeks over recent check-ins.")
    else:
        out.append(f"Trend is roughly flat ({slope:+.1f} points every {rules.slope_per_weeks:g} weeks).")
    if functional is not None:
        out.append(f"Daily activities and work or caring are limited at {100 * functional:.0f}% of the maximum.")
    if more_med:
        out.append("Needed more medication since the last check-in.")
    return out


# ---------------------------------------------------------------------------
# h) GP review queue
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class QueueEntry:
    """What the GP review queue is allowed to know about a patient.

    Deliberately has NO deprivation, age, sex, trust or other demographic
    field: ranking uses clinical deterioration and time waited only.
    """

    patient_id: str
    status: str
    deterioration_index: float
    weeks_waited: int


def review_queue_rank(entries: Iterable[QueueEntry]) -> list[QueueEntry]:
    """Order FLAG_FOR_REVIEW patients for the GP: highest deterioration index first, then longest wait.

    Other statuses are left out. This is the order a GP works through reviews.
    It never changes anyone's position on the hospital waiting list.
    """
    flagged = [e for e in entries if e.status == FLAG_FOR_REVIEW]
    return sorted(flagged, key=lambda e: (-e.deterioration_index, -e.weeks_waited, e.patient_id))
