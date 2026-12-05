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

Two samples live here:
* generate_dataset()                  orthopaedic-only, 0–48 questionnaire,
                                      waitwatch/flagging.py rules (used by the Simulation page)
* generate_multispecialty_dataset()   five specialties, config/questionnaire.yaml,
                                      waitwatch/scoring.py engine (used by the other pages);
                                      specialty mix from the NISRA file in data/raw/ if present
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from waitwatch import flagging as fl
from waitwatch import questionnaire as q
from waitwatch import scoring as sc
from waitwatch.config import REPO_ROOT, load_settings
from waitwatch.question_bank import QuestionBank, load_question_bank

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


# ===========================================================================
# v2: multi-specialty sample for the scoring engine (waitwatch/scoring.py)
# ===========================================================================
#
# The functions above build the original orthopaedic-only sample (0–48
# questionnaire, waitwatch/flagging.py), which the Simulation page still uses.
# The functions below build the multi-specialty sample that the Patient, GP
# and Equity pages use. Everything is synthetic.

ARCHETYPES = ("stable", "slow_worsening", "sharp", "noisy", "exaggerator")
TRULY_WORSENING = ("slow_worsening", "sharp")


def _normalise_name(name: str) -> str:
    """Lower-case a specialty name and tidy it so 'Trauma & Orthopaedics' matches 'trauma and orthopaedics'."""
    s = str(name).lower().replace("&", " and ")
    s = "".join(ch if ch.isalnum() else " " for ch in s)
    return " ".join(s.split())


def _warn(message: str) -> None:
    print(f"WARNING (WaitWatch synthetic data): {message}", file=sys.stderr)


def read_nisra_specialty_counts(path: Path) -> dict[str, float]:
    """Find the specialty counts table in a NISRA outpatient Excel file.

    NISRA workbooks vary between releases, so this looks for it rather than
    assuming a layout: on every sheet, find a header cell containing
    "specialty", then take the numbers in that table's "Total" column (or,
    failing that, its right-most numeric column) and add them up per
    specialty name. Rows such as "Total" or "All specialties" are skipped.
    Raises ValueError if no usable table is found.
    """
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    for sheet_name, df in sheets.items():
        if df.empty:
            continue
        # str() each cell ourselves: in pandas 3, astype(str) leaves empty cells as NaN.
        hits = [(r, c) for c in range(df.shape[1]) for r in range(min(60, df.shape[0]))
                if pd.notna(df.iat[r, c]) and "specialty" in str(df.iat[r, c]).lower()]
        for r, c in hits:
            header = [str(v).strip().lower() for v in df.iloc[r].tolist()]
            body = df.iloc[r + 1 :]
            numeric = {j: pd.to_numeric(body.iloc[:, j], errors="coerce") for j in range(df.shape[1]) if j != c}
            numeric = {j: col for j, col in numeric.items() if col.notna().sum() >= 2}
            if not numeric:
                continue
            totals = [j for j in numeric if "total" in header[j]]
            col_idx = totals[-1] if totals else max(numeric)
            counts: dict[str, float] = {}
            for name, value in zip(body.iloc[:, c], numeric[col_idx]):
                key = _normalise_name(name)
                if not key or key == "nan" or pd.isna(value) or key.startswith(("total", "all ")):
                    continue
                counts[key] = counts.get(key, 0.0) + float(value)
            if len(counts) >= 2:
                return counts
    raise ValueError(f"no specialty counts table found in {path.name}")


def load_specialty_mix(bank: QuestionBank, nisra_dir: str | Path | None = None) -> tuple[dict[str, float], str]:
    """Return ({specialty: share}, description of where the shares came from).

    Uses the NISRA outpatient Excel file in nisra_dir (default data/raw/) when
    it can be read and matched to the specialties in the question bank (via
    each module's `nisra_names`). Otherwise it falls back to each module's
    PLACEHOLDER `fallback_share` and prints a clear warning. Specialties the
    file doesn't mention keep their fallback share, scaled to fit.
    """
    fallback = {k: m.fallback_share for k, m in bank.specialties.items()}
    total_fb = sum(fallback.values())
    fallback = {k: v / total_fb for k, v in fallback.items()}
    folder = Path(nisra_dir) if nisra_dir else REPO_ROOT / "data" / "raw"
    if not folder.is_absolute():
        folder = REPO_ROOT / folder
    files = sorted([*folder.glob("*.xlsx"), *folder.glob("*.xls")]) if folder.is_dir() else []
    if not files:
        _warn(f"no NISRA outpatient Excel file found in {folder}. Using PLACEHOLDER specialty shares from config/questionnaire.yaml.")
        return fallback, "PLACEHOLDER shares (config/questionnaire.yaml): no NISRA file in data/raw/"
    for path in files:
        try:
            counts = read_nisra_specialty_counts(path)
        except Exception as exc:  # unreadable or unexpected layout: try the next file
            _warn(f"could not read specialty counts from {path.name} ({exc}).")
            continue
        matched = {}
        for key, mod in bank.specialties.items():
            names = {_normalise_name(n) for n in mod.nisra_names}
            value = sum(v for name, v in counts.items() if name in names)
            if value > 0:
                matched[key] = value
        if len(matched) < 2:
            _warn(f"{path.name} matched fewer than 2 of the question bank's specialties.")
            continue
        missing = sorted(set(bank.specialties) - set(matched))
        if missing:
            _warn(f"{path.name} has no counts for {missing}; they keep their PLACEHOLDER share.")
        matched_fb = sum(fallback[k] for k in matched)
        total = sum(matched.values())
        shares = {k: (matched[k] / total) * matched_fb if k in matched else fallback[k] for k in bank.specialties}
        return shares, f"NISRA file {path.name}" + (f" (placeholder share for {', '.join(missing)})" if missing else "")
    _warn("no usable NISRA file. Using PLACEHOLDER specialty shares from config/questionnaire.yaml.")
    return fallback, "PLACEHOLDER shares (config/questionnaire.yaml): NISRA file unreadable"


def _respond(
    rng: np.random.Generator, items, severity: float, noise_sd: float, noisy: bool, exaggerate: bool, pairs=()
) -> dict[str, int]:
    """Answers to every item for a latent severity (0 = well, 1 = very unwell).

    Exaggerators answer everything at the worst level. Noisy responders
    sometimes misread the scale: each related pair then lands at opposite ends.
    """
    fracs = {}
    for it in items:
        fracs[it.id] = 1.0 if exaggerate else min(1.0, max(0.0, severity + rng.normal(0.0, noise_sd)))
    if noisy:
        for a, b in pairs:
            if rng.random() < 0.6:
                hi = rng.random() < 0.5
                fracs[a], fracs[b] = (1.0, 0.0) if hi else (0.0, 1.0)
    out = {}
    for it in items:
        frac = fracs[it.id] if it.higher_is_worse else 1.0 - fracs[it.id]
        out[it.id] = int(min(it.max, max(it.min, round(it.min + frac * (it.max - it.min)))))
    return out


def classify_patient_history(
    checkin_rows: pd.DataFrame, specialty: str, bank: QuestionBank, rules: sc.ScoringRules
) -> list[tuple[Any, sc.Classification]]:
    """Run the scoring engine over one patient's answered check-ins, in order.

    The first answered check-in is the baseline and is not classified itself.
    Returns [(row index, Classification)] for every later answered check-in.
    """
    items = bank.items_for(specialty)
    rf_ids = [rf.id for rf in bank.red_flags_for(specialty)]
    history: list[sc.CheckIn] = []
    composites: list[float | None] = []
    out = []
    for idx, row in checkin_rows.iterrows():
        if not row["answered"]:
            continue
        responses = {it.id: int(row[it.id]) for it in items if pd.notna(row.get(it.id))}
        flags = {k: bool(row[k]) for k in rf_ids if k in row and pd.notna(row[k])}
        current = sc.CheckIn(float(row["week"]), responses, flags)
        if history:
            out.append((idx, sc.classify(current, history[0], history, specialty, bank, rules, composites)))
        history.append(current)
        composites.append(sc.composite_score(sc.normalise(responses, items), bank.domain_weights))
    return out


def classifications_frame(results: list[tuple[str, Any, Any, sc.Classification]], bank: QuestionBank) -> pd.DataFrame:
    """Flatten (patient_id, week, date, Classification) tuples into a table, one row per check-in."""
    rc_domains = [k for k, d in bank.domains.items() if d.reliable_change]
    rows = []
    for pid, week, when, c in results:
        row = {
            "patient_id": pid, "week": week, "date": when, "status": c.status, "reasons": " | ".join(c.reasons),
            "composite": c.composite, "slope": c.slope, "deterioration_index": c.deterioration_index,
            "red_flags": "; ".join(c.red_flags),
            "functional_impact": c.index_components.get("functional_impact"),
            "more_medication": None if not c.index_components else bool(c.index_components.get("more_medication")),
        }
        for d in bank.domains:
            row[f"domain_{d}"] = c.domain_scores.get(d)
        for d in rc_domains:
            row[f"rci_{d}"] = c.rcis.get(d)
        rows.append(row)
    cols = ["patient_id", "week", "date", "status", "reasons", "composite", "slope", "deterioration_index", "red_flags",
            "functional_impact", "more_medication"]
    cols += [f"domain_{d}" for d in bank.domains] + [f"rci_{d}" for d in rc_domains]
    return pd.DataFrame(rows, columns=cols)


def generate_multispecialty_dataset(
    settings: dict | None = None,
    bank: QuestionBank | None = None,
    seed: int | None = None,
    n: int | None = None,
    nisra_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Generate the synthetic multi-specialty sample and score it with the v2 engine.

    Returns a dict of DataFrames: patients, checkins (one column per item and
    red flag), classifications (one row per scored check-in) and reviews (one
    GP review item per patient, from their first FLAG_FOR_REVIEW), plus
    "specialty_mix_source" (a string saying where the specialty shares came from).

    Patterns (shares in settings.yaml, synthetic_v2.archetypes): most patients
    are stable or slowly worsening, a minority decline sharply, some answer
    noisily or exaggerate, and about 2% report a red flag once. Columns
    starting `sim_` are ground truth a real system would never know.
    The same seed always gives identical data.
    """
    settings = settings or load_settings()
    bank = bank or load_question_bank()
    rules = sc.ScoringRules.from_settings(settings)
    s1, s2 = settings["synthetic"], settings["synthetic_v2"]
    seed = s2["seed"] if seed is None else seed
    n = s2["n_patients"] if n is None else n
    rng = np.random.default_rng(seed)
    as_of = date.fromisoformat(str(s1["as_of_date"]))
    interval = s2["checkin_interval_weeks"]
    sc.validate_weights(s2["archetypes"], "synthetic_v2.archetypes")

    mix, mix_source = load_specialty_mix(bank, nisra_dir if nisra_dir is not None else s2.get("nisra_dir"))
    specialty = draw_categories(rng, mix, n)
    quintile = draw_categories(rng, s1["quintile_distribution"], n).astype(int)
    trust = draw_categories(rng, s1["trust_distribution"], n)
    channel = draw_channels(rng, quintile, s1["channel_mix_by_quintile"])
    a = s1["age"]
    age = np.clip(np.rint(rng.normal(a["mean"], a["sd"], n)), a["min"], a["max"]).astype(int)
    female = (specialty == "gynaecology") | (rng.random(n) < s2["sex_female_share"])
    weeks_waited = rng.integers(1, s1["max_weeks_waiting"] + 1, n)
    archetype = draw_categories(rng, s2["archetypes"], n)
    b = s2["baseline_severity"]
    baseline_sev = np.clip(rng.normal(b["mean"], b["sd"], n), 0.02, 0.95)
    sharp_onset = rng.random(n) * weeks_waited
    red_flag_patient = rng.random(n) < s2["red_flag_patient_share"]
    response_rate = s1["response_rate_by_channel"]
    practice = draw_categories(rng, s2["gp_practices"], n)
    ids = np.array([f"Q{i + 1:05d}" for i in range(n)])
    date_added = [as_of - timedelta(weeks=int(w)) for w in weeks_waited]

    item_ids = [it.id for it in bank.core_items] + [it.id for m in bank.specialties.values() for it in m.items]
    rf_all = [rf.id for m in bank.specialties.values() for rf in m.red_flags]
    rows = []
    for i in range(n):
        spec, arch = specialty[i], archetype[i]
        items = bank.items_for(spec)
        weeks = list(range(0, int(weeks_waited[i]) + 1, interval))
        answered_flags = [True] + [bool(rng.random() < response_rate[channel[i]]) for _ in weeks[1:]]
        answered_weeks = [w for w, ok in zip(weeks, answered_flags) if ok and w > 0]
        rf_week = int(rng.choice(answered_weeks)) if red_flag_patient[i] and answered_weeks else None
        prev_sev = None
        for w, ok in zip(weeks, answered_flags):
            sev = baseline_sev[i] + rng.normal(0.0, 0.03)
            if arch == "slow_worsening":
                sev += s2["slow_worsening_per_week"] * w
            elif arch == "sharp":
                sev += s2["sharp_worsening_per_week"] * max(0.0, w - sharp_onset[i])
            sev = float(min(1.0, max(0.0, sev)))
            row = {"patient_id": ids[i], "week": w, "date": date_added[i] + timedelta(weeks=w),
                   "scheduled": True, "answered": ok, "channel": channel[i]}
            row.update({k: pd.NA for k in item_ids})
            row.update({k: pd.NA for k in rf_all})
            if ok:
                exaggerate = arch == "exaggerator" and w > 0 and rng.random() < s2["exaggeration_prob_per_checkin"]
                row.update(_respond(rng, items, sev, s2["item_noise_sd"], arch == "noisy", exaggerate,
                                    bank.consistency_pairs_for(spec)))
                change = 0.0 if prev_sev is None else sev - prev_sev
                if arch == "noisy":
                    row["global_change"] = int(rng.integers(0, 3))
                elif exaggerate:
                    row["global_change"] = 2
                else:
                    row["global_change"] = 2 if change > 0.04 else (0 if change < -0.04 else 1)
                p_med = 0.05 + 3.0 * max(0.0, change) + (0.5 if exaggerate else 0.0)
                row["more_medication"] = int(w > 0 and rng.random() < min(0.9, p_med))
                flags = bank.red_flags_for(spec)
                for rf in flags:
                    row[rf.id] = False
                if w == rf_week and flags:
                    row[flags[int(rng.integers(0, len(flags)))].id] = True
                prev_sev = sev
            rows.append(row)

    checkins = pd.DataFrame(rows)
    checkins[item_ids] = checkins[item_ids].astype("Int64")
    checkins[rf_all] = checkins[rf_all].astype("boolean")

    patients = pd.DataFrame({
        "patient_id": ids, "age": age, "sex": np.where(female, "female", "male"),
        "deprivation_quintile": quintile, "trust": trust, "specialty": specialty, "gp_practice": practice,
        "date_added": date_added, "weeks_waited": weeks_waited, "channel": channel,
        "sim_archetype": archetype, "sim_red_flag": red_flag_patient,
    })

    results = []
    spec_of = dict(zip(ids, specialty))
    for pid, group in checkins.groupby("patient_id", sort=True):
        for idx, c in classify_patient_history(group, spec_of[pid], bank, rules):
            results.append((pid, int(checkins.at[idx, "week"]), checkins.at[idx, "date"], c))
    classifications = classifications_frame(results, bank)
    reviews = synthetic_gp_reviews_v2(rng, patients, classifications, s2["gp_review"])
    return {
        "patients": patients,
        "checkins": checkins,
        "classifications": classifications,
        "reviews": reviews,
        "specialty_mix_source": mix_source,
    }


def synthetic_gp_reviews_v2(rng: np.random.Generator, patients: pd.DataFrame, classifications: pd.DataFrame, g: dict) -> pd.DataFrame:
    """One GP review item per patient, from their first FLAG_FOR_REVIEW, with a made-up GP decision.

    PLACEHOLDER chances (settings.yaml, synthetic_v2.gp_review) depend on
    whether the synthetic patient was really worsening.
    """
    flags = classifications[classifications["status"] == sc.FLAG_FOR_REVIEW].groupby("patient_id", sort=True).head(1)
    truth = patients.set_index("patient_id")["sim_archetype"].isin(TRULY_WORSENING)
    rows = []
    for r in flags.itertuples(index=False):
        status = fl.REVIEW_PENDING
        if rng.random() < g["completed_prob"]:
            p = g["confirm_prob_if_truly_worsening"] if truth[r.patient_id] else g["confirm_prob_if_not"]
            status = fl.REVIEW_CONFIRMED if rng.random() < p else fl.REVIEW_NOT_CONFIRMED
        rows.append({"patient_id": r.patient_id, "created": r.date, "deterioration_index": r.deterioration_index, "status": status})
    return pd.DataFrame(rows, columns=["patient_id", "created", "deterioration_index", "status"])


def main(argv: list[str] | None = None) -> None:
    """Command line: write the synthetic sample to CSV files."""
    parser = argparse.ArgumentParser(description="Write synthetic WaitWatch NI data (all made up) to CSV.")
    parser.add_argument("--n", type=int, default=None, help="number of patients (default: settings.yaml)")
    parser.add_argument("--seed", type=int, default=None, help="random seed (default: settings.yaml)")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--multispecialty", action="store_true",
                        help="write the v2 multi-specialty sample (files prefixed v2_) instead of the orthopaedic one")
    args = parser.parse_args(argv)
    if args.multispecialty:
        data = generate_multispecialty_dataset(seed=args.seed, n=args.n)
        print(f"specialty mix: {data.pop('specialty_mix_source')}")
        prefix = "v2_"
    else:
        data = generate_dataset(seed=args.seed, n=args.n)
        prefix = ""
    args.out.mkdir(parents=True, exist_ok=True)
    for name, df in data.items():
        df.to_csv(args.out / f"{prefix}{name}.csv", index=False)
        print(f"wrote {args.out / f'{prefix}{name}.csv'} ({len(df)} rows)")


if __name__ == "__main__":
    main()
