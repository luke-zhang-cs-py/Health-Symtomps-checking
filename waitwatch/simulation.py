"""Two-year forward simulation of a synthetic orthopaedic waiting list.

ALL NUMBERS ARE SYNTHETIC AND ILLUSTRATIVE.

The question it answers: if patients checked in while waiting, how many of
those who really deteriorate would be flagged, and how much sooner than
"usual care" (deterioration only noticed when the patient happens to see
their GP)?

One run simulates every patient once, then reads off both scenarios from
the same random world, so the comparison is fair:

    check-ins OFF   deterioration is noticed only by usual care
    check-ins ON    noticed by usual care OR by a WaitWatch flag, whichever
                    comes first

The flagging uses the same rule functions as the app (waitwatch/flagging.py)
and the same population model as the synthetic sample (waitwatch/synthetic.py).
Every parameter is in config/settings.yaml and listed in docs/assumptions.md.

"True deterioration" means the patient's TRUE (unobserved) score fell by at
least the flagging drop threshold below their true baseline while they were
still waiting.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from waitwatch import flagging as fl
from waitwatch.config import load_settings
from waitwatch.synthetic import (
    QUINTILES,
    draw_baseline_true_scores,
    draw_categories,
    draw_channels,
    draw_item_responses,
    related_pair_index,
    simulate_true_scores,
)


def run_simulation(
    settings: dict[str, Any] | None = None,
    *,
    n_patients: int | None = None,
    weeks: int | None = None,
    seed: int | None = None,
    deterioration_multiplier: float = 1.0,
    response_multiplier: float = 1.0,
    interval_weeks: int | None = None,
    usual_care_prob: float | None = None,
) -> pd.DataFrame:
    """Simulate the waiting list and return one row per synthetic patient.

    Keyword arguments override settings.yaml, so the Simulation page's
    sliders can explore "what if" values. The multipliers scale the weekly
    deterioration hazard and every channel's response rate (response rates
    are capped at 100%).

    Result columns (weeks are counted from the start; NaN = never):
      quintile, channel
      treated_week          week the patient was treated and left the list
      true_det_week         week true deterioration was reached
      flag_week             first WaitWatch flag at or after true_det_week
      any_flag_week         first WaitWatch flag at any time
      usual_care_week       week usual care noticed the deterioration
      checkins_offered, checkins_answered, human_reviews
    """
    settings = settings or load_settings()
    s = settings["synthetic"]
    sim = settings["simulation"]
    rules = fl.FlagRules.from_settings(settings)
    n = n_patients or sim["n_patients"]
    weeks = weeks or sim["weeks"]
    interval = interval_weeks or settings["checkins"]["interval_weeks"]
    p_usual = sim["usual_care_weekly_detection_prob"] if usual_care_prob is None else usual_care_prob
    rng = np.random.default_rng(sim["seed"] if seed is None else seed)
    assert rules.extra_max_per_window == 1, "simulation models the default cap of 1 extra report per window"

    # --- population and true trajectories ---
    quintile = draw_categories(rng, s["quintile_distribution"], n).astype(int)
    channel = draw_channels(rng, quintile, s["channel_mix_by_quintile"])
    hazard = deterioration_multiplier * np.array(
        [s["weekly_deterioration_hazard_by_quintile"][qn] for qn in quintile]
    )
    response_p = np.minimum(1.0, response_multiplier * np.array([s["response_rate_by_channel"][c] for c in channel]))
    true_baseline = draw_baseline_true_scores(rng, n, s)
    true, onset = simulate_true_scores(rng, true_baseline, np.minimum(hazard, 1.0), weeks, s)
    treated_week = rng.geometric(sim["weekly_treatment_prob"], n).astype(float)
    treated_week[treated_week > weeks] = np.nan
    on_list = lambda t: ~(treated_week <= t)  # noqa: E731  (NaN <= t is False)

    # --- true deterioration and usual care (the "OFF" world) ---
    dropped = (true_baseline[:, None] - true) >= rules.drop_threshold
    weeks_idx = np.arange(weeks + 1)
    dropped &= ~(treated_week[:, None] <= weeks_idx[None, :])
    true_det_week = np.where(dropped.any(axis=1), dropped.argmax(axis=1), np.nan).astype(float)
    usual_care_week = true_det_week + rng.geometric(p_usual, n) - 1
    usual_care_week[(usual_care_week > weeks) | (usual_care_week >= treated_week)] = np.nan

    # --- check-ins (the "ON" world) ---
    pair_idx = related_pair_index()
    noise = s["measurement_noise_sd"]
    baseline_obs = draw_item_responses(rng, true_baseline, np.zeros(n, bool), noise).sum(axis=1).astype(float)
    last_score = baseline_obs.copy()
    last_extra_week = np.full(n, -np.inf)
    flag_week = np.full(n, np.nan)
    any_flag_week = np.full(n, np.nan)
    offered = np.zeros(n, int)
    answered = np.zeros(n, int)
    reviews = np.zeros(n, int)
    cap_weeks = rules.extra_window_days / 7

    for t in range(1, weeks + 1):
        active = on_list(t)
        scheduled = active if t % interval == 0 else np.zeros(n, bool)
        responds = scheduled & (rng.random(n) < response_p)
        feels_worse = active & (onset > 0) & (onset <= t)
        extra = (
            feels_worse
            & ~scheduled
            & (rng.random(n) < s["extra_report_weekly_prob_if_deteriorating"])
            & ((t - last_extra_week) >= cap_weeks)
        )
        last_extra_week[extra] = t
        offered += scheduled
        answered += responds
        reporting = responds | extra
        if not reporting.any():
            continue

        who = np.flatnonzero(reporting)
        careless = rng.random(len(who)) < s["careless_response_prob"]
        items = draw_item_responses(rng, true[who, t], careless, noise)
        score = items.sum(axis=1).astype(float)

        low_consistency = (
            fl.count_inconsistent_pairs_matrix(items, pair_idx, rules.pair_gap) >= rules.min_inconsistent_pairs
        )
        jump = fl.is_implausible_jump(last_score[who], score, rules.implausible_jump)
        review = low_consistency | jump
        flag = ~review & (
            fl.dropped_from_baseline(baseline_obs[who], score, rules.drop_threshold)
            | fl.below_absolute(score, rules.absolute_threshold)
        )
        reviews[who] += review
        last_score[who] = score

        flagged = who[flag]
        any_flag_week[flagged] = np.where(np.isnan(any_flag_week[flagged]), t, any_flag_week[flagged])
        after_det = flagged[(true_det_week[flagged] <= t) & np.isnan(flag_week[flagged])]
        flag_week[after_det] = t

    return pd.DataFrame(
        {
            "quintile": quintile,
            "channel": channel,
            "treated_week": treated_week,
            "true_det_week": true_det_week,
            "flag_week": flag_week,
            "any_flag_week": any_flag_week,
            "usual_care_week": usual_care_week,
            "checkins_offered": offered,
            "checkins_answered": answered,
            "human_reviews": reviews,
        }
    )


def summarise(results: pd.DataFrame) -> pd.DataFrame:
    """Turn patient-level results into one row per deprivation quintile, plus an "All" row.

    Weeks-to-detection are measured from the week true deterioration began.
    """

    def one(g: pd.DataFrame) -> dict[str, float]:
        det = g[g["true_det_week"].notna()]
        on_week = det[["flag_week", "usual_care_week"]].min(axis=1)
        never_det = g[g["true_det_week"].isna()]
        return {
            "patients": len(g),
            "truly_deteriorated": len(det),
            "flagged_by_checkins": int(det["flag_week"].notna().sum()),
            "pct_flagged": _pct(det["flag_week"].notna().sum(), len(det)),
            "median_weeks_to_flag": (det["flag_week"] - det["true_det_week"]).median(),
            "pct_detected_off": _pct(det["usual_care_week"].notna().sum(), len(det)),
            "median_weeks_to_detect_off": (det["usual_care_week"] - det["true_det_week"]).median(),
            "pct_detected_on": _pct(on_week.notna().sum(), len(det)),
            "median_weeks_to_detect_on": (on_week - det["true_det_week"]).median(),
            "flags_without_true_deterioration": int(never_det["any_flag_week"].notna().sum()),
            "response_rate_pct": _pct(g["checkins_answered"].sum(), g["checkins_offered"].sum()),
            "human_reviews_per_100": 100 * g["human_reviews"].sum() / max(len(g), 1),
        }

    rows = [{"quintile": str(qn), **one(results[results["quintile"] == qn])} for qn in QUINTILES]
    rows.append({"quintile": "All", **one(results)})
    return pd.DataFrame(rows)


def sensitivity(
    settings: dict[str, Any] | None = None,
    deterioration_multipliers: list[float] | None = None,
    response_multipliers: list[float] | None = None,
    n_patients: int | None = None,
    **kwargs,
) -> pd.DataFrame:
    """Re-run the simulation over a grid of deterioration-rate and response-rate multipliers.

    Returns one row per combination with the share of truly deteriorated
    patients flagged and the median weeks saved (OFF minus ON). Grid values
    default to settings.yaml (simulation.sensitivity).
    """
    settings = settings or load_settings()
    sens = settings["simulation"]["sensitivity"]
    rows = []
    for dm in deterioration_multipliers or sens["deterioration_multipliers"]:
        for rm in response_multipliers or sens["response_multipliers"]:
            res = run_simulation(
                settings,
                n_patients=n_patients or sens["n_patients"],
                deterioration_multiplier=dm,
                response_multiplier=rm,
                **kwargs,
            )
            overall = summarise(res).iloc[-1]
            rows.append(
                {
                    "deterioration_multiplier": dm,
                    "response_multiplier": rm,
                    "truly_deteriorated": overall["truly_deteriorated"],
                    "pct_flagged": overall["pct_flagged"],
                    "median_weeks_saved": overall["median_weeks_to_detect_off"] - overall["median_weeks_to_detect_on"],
                }
            )
    return pd.DataFrame(rows)


def _pct(numerator, denominator) -> float:
    return float("nan") if not denominator else 100.0 * float(numerator) / float(denominator)
