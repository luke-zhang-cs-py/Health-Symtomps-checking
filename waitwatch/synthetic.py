"""Seeded synthetic patient generator. EVERYTHING HERE IS MADE UP.

No real patient data is used, read or requested. Population parameters
(quintile split, channel use, response and deterioration rates) are
PLACEHOLDERS in config/settings.yaml, each marked "TODO: replace with
sourced figure".

The model, in plain English
---------------------------
* Each patient joins the orthopaedic waiting list with a baseline score
  on the 0–48 placeholder questionnaire (higher = better).
* Every week, a patient who is not yet deteriorating has a small chance
  of starting to. After that their TRUE score falls by a few tenths of a
  point a week. Otherwise it wobbles slightly.
* At each scheduled check-in (every `checkins.interval_weeks`) the patient
  answers with a probability that depends on their channel (web, SMS,
  phone or pharmacy). What they report is the true score plus a little
  noise, spread across the 12 items.
* A few responses are "careless": random answers, which the consistency
  check may catch.
* Deteriorating patients sometimes send an extra (unscheduled) report.

The same random seed always gives exactly the same data.

Run `python -m waitwatch.synthetic` to write CSVs to data/.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from waitwatch import flagging as fl
from waitwatch import questionnaire as q
from waitwatch.config import REPO_ROOT, load_settings

TRUSTS = ("Belfast", "Northern", "South Eastern", "Southern", "Western")
CHANNELS = ("web", "sms", "phone", "pharmacy")
QUINTILES = (1, 2, 3, 4, 5)


# ---------------------------------------------------------------------------
# Building blocks (also used by waitwatch/simulation.py)
# ---------------------------------------------------------------------------


def draw_categories(rng: np.random.Generator, distribution: dict, n: int) -> np.ndarray:
    """Draw n values from {value: probability}. Probabilities are rescaled to sum to 1."""
    values = list(distribution.keys())
    p = np.array(list(distribution.values()), dtype=float)
    return rng.choice(np.array(values, dtype=object), size=n, p=p / p.sum())


def draw_channels(rng: np.random.Generator, quintiles: np.ndarray, channel_mix: dict) -> np.ndarray:
    """Give each patient a check-in channel, using the channel mix for their quintile."""
    channels = np.empty(len(quintiles), dtype=object)
    for qn in QUINTILES:
        mask = quintiles == qn
        channels[mask] = draw_categories(rng, channel_mix[qn], int(mask.sum()))
    return channels


def draw_baseline_true_scores(rng: np.random.Generator, n: int, s: dict) -> np.ndarray:
    """Draw each patient's true baseline score, clipped to the 0–48 scale."""
    b = s["baseline_score"]
    return np.clip(rng.normal(b["mean"], b["sd"], n), q.ITEM_MIN * len(q.ITEMS), q.MAX_SCORE)


def simulate_true_scores(
    rng: np.random.Generator,
    baseline: np.ndarray,
    weekly_hazard: np.ndarray,
    n_weeks: int,
    s: dict,
) -> tuple[np.ndarray, np.ndarray]:
    """Simulate every patient's TRUE score week by week.

    Returns (scores, onset_week). scores has shape (n_patients, n_weeks + 1);
    column 0 is the baseline. onset_week is the week deterioration started,
    or -1 if it never did. weekly_hazard is each patient's weekly chance of
    starting to deteriorate.
    """
    n = len(baseline)
    d = s["decline_points_per_week"]
    decline = np.maximum(0.05, rng.normal(d["mean"], d["sd"], n))
    scores = np.empty((n, n_weeks + 1))
    scores[:, 0] = baseline
    onset = np.full(n, -1)
    deteriorating = np.zeros(n, dtype=bool)
    for t in range(1, n_weeks + 1):
        starts = ~deteriorating & (rng.random(n) < weekly_hazard)
        onset[starts] = t
        deteriorating |= starts
        wobble = rng.normal(0.0, s["background_drift_sd"], n)
        step = np.where(deteriorating, -decline, wobble)
        scores[:, t] = np.clip(scores[:, t - 1] + step, 0, q.MAX_SCORE)
    return scores, onset


def related_pair_index() -> list[tuple[int, int]]:
    """Column positions of the related item pairs from settings."""
    pairs = load_settings()["questionnaire"]["related_pairs"]
    return [(q.ITEM_KEYS.index(a), q.ITEM_KEYS.index(b)) for a, b in pairs]


def draw_item_responses(
    rng: np.random.Generator, target_scores: np.ndarray, careless: np.ndarray, noise_sd: float
) -> np.ndarray:
    """Turn target total scores into 12 item answers (0–4) per response.

    Honest responses spread the (noisy) score evenly across items, with
    related pairs sharing their noise so they agree. Careless responses are
    random answers. Returns an (n, 12) integer array; its row sums are the
    reported scores.
    """
    n, k = len(target_scores), len(q.ITEMS)
    noisy = target_scores + rng.normal(0.0, noise_sd, n)
    per_item = (noisy / k)[:, None] + rng.normal(0.0, 0.3, (n, k))
    for a, b in related_pair_index():
        shared = rng.normal(0.0, 0.35, n)
        per_item[:, a] += shared
        per_item[:, b] += shared
    items = np.clip(np.rint(per_item), q.ITEM_MIN, q.ITEM_MAX).astype(int)
    random_items = rng.integers(q.ITEM_MIN, q.ITEM_MAX + 1, (n, k))
    items[careless] = random_items[careless]
    return items


# ---------------------------------------------------------------------------
# The synthetic sample used by the app
# ---------------------------------------------------------------------------


def generate_dataset(settings: dict | None = None, seed: int | None = None, n: int | None = None) -> dict[str, pd.DataFrame]:
    """Generate the full synthetic sample: patients, baseline answers, check-ins, decisions and GP review items.

    Uses settings["synthetic"]; seed and n override the values there. The
    same seed always produces identical DataFrames.

    Columns starting with `sim_` are simulation ground truth (whether the
    patient was really deteriorating). A real system would never know these;
    the app uses them only to make GP decisions on flags plausible.
    """
    settings = settings or load_settings()
    s = settings["synthetic"]
    seed = s["seed"] if seed is None else seed
    n = s["n_patients"] if n is None else n
    rng = np.random.default_rng(seed)
    as_of = date.fromisoformat(str(s["as_of_date"]))
    interval = settings["checkins"]["interval_weeks"]
    max_weeks = s["max_weeks_waiting"]

    # --- patients ---
    quintile = draw_categories(rng, s["quintile_distribution"], n).astype(int)
    trust = draw_categories(rng, s["trust_distribution"], n)
    channel = draw_channels(rng, quintile, s["channel_mix_by_quintile"])
    a = s["age"]
    age = np.clip(np.rint(rng.normal(a["mean"], a["sd"], n)), a["min"], a["max"]).astype(int)
    weeks_waited = rng.integers(1, max_weeks + 1, n)
    hazard = np.array([s["weekly_deterioration_hazard_by_quintile"][qn] for qn in quintile])
    true_scores, onset = simulate_true_scores(rng, draw_baseline_true_scores(rng, n, s), hazard, max_weeks, s)
    onset = np.where(onset > weeks_waited, -1, onset)  # only deterioration that has happened by today counts

    # --- check-in attempts (week 0 = baseline at listing) ---
    rows: list[tuple[int, int, bool, bool]] = []  # (patient index, week, scheduled, answered)
    resp_rate = s["response_rate_by_channel"]
    p_extra = s["extra_report_weekly_prob_if_deteriorating"]
    for i in range(n):
        rows.append((i, 0, True, True))
        for t in range(1, int(weeks_waited[i]) + 1):
            if t % interval == 0:
                rows.append((i, t, True, bool(rng.random() < resp_rate[channel[i]])))
            elif 0 < onset[i] <= t and rng.random() < p_extra:
                rows.append((i, t, False, True))

    idx = np.array([r[0] for r in rows])
    week = np.array([r[1] for r in rows])
    answered = np.array([r[3] for r in rows])
    careless = (rng.random(len(rows)) < s["careless_response_prob"]) & (week > 0)
    items = draw_item_responses(rng, true_scores[idx, week], careless, s["measurement_noise_sd"])

    ids = np.array([f"P{i + 1:05d}" for i in range(n)])
    date_added = [as_of - timedelta(weeks=int(w)) for w in weeks_waited]
    checkins = pd.DataFrame(
        {
            "patient_id": ids[idx],
            "week": week,
            "date": [date_added[i] + timedelta(weeks=int(t)) for i, t in zip(idx, week)],
            "scheduled": [r[2] for r in rows],
            "answered": answered,
            "channel": channel[idx],
        }
    )
    # Item answers and score are blank (<NA>) for missed check-ins.
    item_df = pd.DataFrame(items, columns=list(q.ITEM_KEYS)).astype("Int64").mask(np.broadcast_to(~answered[:, None], items.shape))
    checkins = pd.concat([checkins, item_df], axis=1)
    checkins["score"] = item_df.sum(axis=1, min_count=1).astype("Int64")

    baseline_rows = checkins[checkins["week"] == 0].set_index("patient_id")
    patients = pd.DataFrame(
        {
            "patient_id": ids,
            "age": age,
            "deprivation_quintile": quintile,
            "trust": trust,
            "specialty": s["specialty"],
            "date_added": date_added,
            "weeks_waited": weeks_waited,
            "baseline_score": baseline_rows.loc[ids, "score"].astype(int).to_numpy(),
            "channel": channel,
            "sim_deteriorating": onset > 0,
            "sim_onset_week": np.where(onset > 0, onset, np.nan),
        }
    )
    baselines = checkins[checkins["week"] == 0].reset_index(drop=True)
    checkins = checkins[checkins["week"] > 0].reset_index(drop=True)

    decisions = run_flagging(patients, checkins, settings)
    reviews = synthetic_gp_reviews(rng, patients, decisions, s["gp_review"])
    return {
        "patients": patients,
        "baselines": baselines,
        "checkins": checkins,
        "decisions": decisions,
        "reviews": reviews,
    }


def checkins_for_patient(checkins: pd.DataFrame) -> list[fl.CheckIn]:
    """Convert one patient's check-in rows into flagging.CheckIn objects."""
    out = []
    for row in checkins.itertuples(index=False):
        if row.answered:
            items = {k: int(getattr(row, k)) for k in q.ITEM_KEYS}
            out.append(fl.CheckIn(row.date, int(row.score), items, bool(row.scheduled)))
        else:
            out.append(fl.CheckIn(row.date, None, None, bool(row.scheduled)))
    return out


def run_flagging(patients: pd.DataFrame, checkins: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Apply the flagging rules to every patient's history. Returns one row per check-in."""
    rules = fl.FlagRules.from_settings(settings)
    baseline = patients.set_index("patient_id")["baseline_score"]
    rows = []
    for pid, group in checkins.groupby("patient_id", sort=True):
        for d in fl.evaluate_history(int(baseline[pid]), checkins_for_patient(group), rules):
            rows.append(
                {
                    "patient_id": pid,
                    "date": d.checkin.date,
                    "scheduled": d.checkin.scheduled,
                    "score": d.checkin.score,
                    "outcome": d.outcome,
                    "reasons": ";".join(d.reasons),
                    "change_from_baseline": d.change_from_baseline,
                }
            )
    return pd.DataFrame(rows)


def synthetic_gp_reviews(rng: np.random.Generator, patients: pd.DataFrame, decisions: pd.DataFrame, g: dict) -> pd.DataFrame:
    """Create one GP review item per flagged patient (from their first flag) with a made-up GP decision.

    Some items stay "pending". The rest are "confirmed" or "not confirmed",
    with chances from settings (PLACEHOLDER) depending on whether the
    synthetic patient was really deteriorating.
    """
    flags = decisions[decisions["outcome"] == fl.FLAG].groupby("patient_id", sort=True).head(1)
    truth = patients.set_index("patient_id")["sim_deteriorating"]
    rows = []
    for row in flags.itertuples(index=False):
        status = fl.REVIEW_PENDING
        if rng.random() < g["completed_prob"]:
            p = g["confirm_prob_if_truly_deteriorating"] if truth[row.patient_id] else g["confirm_prob_if_not"]
            status = fl.REVIEW_CONFIRMED if rng.random() < p else fl.REVIEW_NOT_CONFIRMED
        rows.append(
            {
                "patient_id": row.patient_id,
                "created": row.date,
                "score": row.score,
                "change_from_baseline": row.change_from_baseline,
                "reasons": row.reasons,
                "status": status,
            }
        )
    return pd.DataFrame(rows, columns=["patient_id", "created", "score", "change_from_baseline", "reasons", "status"])


def main(argv: list[str] | None = None) -> None:
    """Command line: write the synthetic sample to CSV files."""
    parser = argparse.ArgumentParser(description="Write synthetic WaitWatch NI data (all made up) to CSV.")
    parser.add_argument("--n", type=int, default=None, help="number of patients (default: settings.yaml)")
    parser.add_argument("--seed", type=int, default=None, help="random seed (default: settings.yaml)")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "data")
    args = parser.parse_args(argv)
    data = generate_dataset(seed=args.seed, n=args.n)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, df in data.items():
        df.to_csv(args.out / f"{name}.csv", index=False)
        print(f"wrote {args.out / f'{name}.csv'} ({len(df)} rows)")


if __name__ == "__main__":
    main()
