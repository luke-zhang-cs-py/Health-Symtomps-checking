"""Health check: score a patient's health-check answers and suggest possible conditions.

This backs the patient "Health check" survey and the GP "Health check reports"
inbox. Patients see the report through for_patient(). Each report is a
patient's answers to a seven-part health check (pain, about them, prior
conditions, lifestyle, symptoms and impact, duration, notes). In this
prototype the submissions are synthetic (see synthetic_submissions()).
Everything here is plain, rule-based arithmetic you can read. There is no
ML or LLM:

- The **severity score** (0–100) adds five capped parts: pain, symptoms,
  effect on daily life, how long it has lasted, and risk factors. The weights
  are in config/settings.yaml under `health_check:`.
- **Red-flag symptoms** (e.g. chest pain) raise the score to at least
  `red_flag_floor` and put an urgent action at the top of the report.
- **Possible conditions** come from a lookup table (config/conditions.yaml):
  each condition is scored by how much of its symptom list the patient
  reported, plus small bonuses for matching risk factors.

ASSUMPTION — unsourced: this is a prototype, not a validated triage tool,
and it does not diagnose anything. See docs/health_check.md.
"""

from __future__ import annotations

import random
import re
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

import yaml

from waitwatch.config import REPO_ROOT, load_settings

CONDITIONS_PATH = REPO_ROOT / "config" / "conditions.yaml"

GENDERS = ["Female", "Male", "Non-binary", "Another gender", "Prefer not to say"]
ACTIVITY = {
    "sedentary": "Mostly sitting (little or no exercise)",
    "light": "Lightly active (short walks, light chores)",
    "moderate": "Moderately active (exercise 2–4 times a week)",
    "very_active": "Very active (exercise most days or a physical job)",
}
SMOKING = {"never": "Never smoked", "former": "Used to smoke", "current": "Smoke now (including vaping)"}
ALCOHOL = {
    "none": "Don't drink",
    "occasional": "Occasionally (a few drinks a month)",
    "within_14": "Regularly, up to 14 units a week",
    "over_14": "More than 14 units a week",
}
IMPACT = {
    "none": "No effect: I can do everything as normal",
    "mild": "A little: I can do everything but with discomfort",
    "moderate": "Quite a lot: I've had to cut back on work or activities",
    "severe": "Severely: I can't work or manage daily activities",
}
DURATION = {
    "under_1_day": "Less than a day",
    "1_to_7_days": "1 to 7 days",
    "1_to_4_weeks": "1 to 4 weeks",
    "1_to_3_months": "1 to 3 months",
    "3_to_12_months": "3 to 12 months",
    "over_1_year": "More than a year",
}
# Which durations count as "short" or "long" for the conditions table.
_SHORT = {"under_1_day", "1_to_7_days", "1_to_4_weeks", "1_to_3_months"}
_LONG = {"1_to_4_weeks", "1_to_3_months", "3_to_12_months", "over_1_year"}

BAND_LABELS = {"mild": "Mild", "moderate": "Moderate", "significant": "Significant", "severe": "Severe"}
# Suggested actions for the practice, by severity band.
BAND_ADVICE = {
    "mild": "Self-care advice. Signpost to a community pharmacy; ask the patient to get back in touch if it gets "
    "worse or doesn't improve.",
    "moderate": "Pharmacy first, or a routine appointment if it isn't improving.",
    "significant": "Offer an appointment within the next few days.",
    "severe": "Same-day assessment.",
}
RED_FLAG_ADVICE = (
    "Red-flag symptom reported. Contact the patient today. If the symptom is ongoing, advise them to call 999 or "
    "go to A&E."
)
SELF_HARM_ADVICE = (
    "Thoughts of self-harm reported. Contact the patient today and follow the practice's self-harm and "
    "suicide-risk pathway. Crisis lines for the patient: Lifeline 0808 808 8000, Samaritans 116 123; 999 if in "
    "immediate danger."
)
DISCLAIMER = (
    "Decision-support prototype. The score and the possible conditions come from simple, unvalidated rules "
    "(docs/health_check.md). They are not a clinical assessment and not a diagnosis. Use clinical judgement."
)

# The same report, worded for the patient who filled in the health check (the "For patients" survey page).
# score() always returns the practice wording above; for_patient() swaps in these.
PATIENT_BAND_ADVICE = {
    "mild": "Self-care is likely to help. A pharmacist can advise you. Contact your GP practice if it gets worse "
    "or doesn't improve.",
    "moderate": "Talk to a pharmacist, or book a routine GP appointment if it isn't getting better.",
    "significant": "Book an appointment with your GP practice in the next few days.",
    "severe": "Contact your GP practice today, or GP out-of-hours if it's closed. In an emergency, call 999.",
}
PATIENT_RED_FLAG_ADVICE = "One or more of your symptoms can be a sign of something serious. Call 999 or go to A&E now."
PATIENT_SELF_HARM_ADVICE = (
    "If you are thinking about harming yourself, you don't have to cope alone. Call 999 if you are in danger now, "
    "or talk to someone at Lifeline on 0808 808 8000 or Samaritans on 116 123 (both free, day or night)."
)
PATIENT_DISCLAIMER = (
    "This is a prototype, not medical advice and not a diagnosis. The score and the possible conditions come from "
    "simple rules, not from a clinician. If you are worried, contact your GP practice. In an emergency, call 999."
)

# Headings and labels for each reader of a report. Used by report_text() and the Streamlit pages.
WORDING = {
    "gp": {
        "action": "Suggested action",
        "about": "Patient",
        "problem": "Presenting problem",
        "from_text": "Picked up from the patient's free text",
        "own_words": "In the patient's words",
        "conditions": "Top 3 possible conditions to consider",
        "route": "Usual route",
        "no_match": "No condition in the table matched well enough. Assess clinically.",
        "disclaimer": DISCLAIMER,
    },
    "patient": {
        "action": "What to do next",
        "about": "About you",
        "problem": "Your condition",
        "from_text": "Picked up from what you wrote",
        "own_words": "In your words",
        "conditions": "Top 3 possible conditions to ask about",
        "route": "Who to see",
        "no_match": "Not enough information to suggest any. Please speak to a pharmacist or your GP practice.",
        "disclaimer": PATIENT_DISCLAIMER,
    },
}


@dataclass
class HealthCheckAnswers:
    """Everything the person entered in the survey."""

    pain: int = 0  # 0–10
    age: int | None = None
    gender: str = "Prefer not to say"
    weight_kg: float | None = None
    height_cm: float | None = None
    prior_conditions: list[str] = field(default_factory=list)  # keys of conditions.yaml prior_conditions
    other_conditions: str = ""
    activity: str = "light"
    smoking: str = "never"
    alcohol: str = "none"
    other_habits: str = ""
    impact: str = "none"
    impact_details: str = ""
    symptoms: list[str] = field(default_factory=list)  # keys of conditions.yaml symptoms
    other_symptoms: str = ""
    duration: str = "1_to_7_days"
    notes: str = ""


@dataclass
class PossibleCondition:
    name: str
    about: str
    see: str
    match: float  # 0–1
    reasons: list[str]


@dataclass
class Report:
    answers: HealthCheckAnswers
    score: int
    band: str
    parts: dict[str, int]
    bmi: float | None
    symptoms: list[str]  # labels of every symptom counted, ticked or found in text
    symptoms_from_text: list[str]  # labels of symptoms found only in the free text
    red_flags: list[str]
    risk_factors: list[str]
    conditions: list[PossibleCondition]
    advice: str
    urgent: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@lru_cache(maxsize=4)
def _load_catalog(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def catalog() -> dict[str, Any]:
    """The symptom list, conditions table and prior-conditions list (config/conditions.yaml). Read-only."""
    return _load_catalog(str(CONDITIONS_PATH))


def validate(a: HealthCheckAnswers) -> list[str]:
    """Problems that stop the survey being scored, in plain English. Empty list = OK."""
    problems = []
    if not 0 <= a.pain <= 10:
        problems.append("Pain must be between 0 and 10.")
    if a.age is None or not 1 <= a.age <= 120:
        problems.append("Please enter your age (1–120).")
    if a.weight_kg is not None and not 2 <= a.weight_kg <= 400:
        problems.append("That weight doesn't look right. Please check it, or leave it blank.")
    if a.height_cm is not None and not 40 <= a.height_cm <= 250:
        problems.append("That height doesn't look right. Please check it, or leave it blank.")
    if not a.symptoms and not a.other_symptoms.strip():
        problems.append("Please tick at least one symptom, or describe your symptoms in the box.")
    for value, options, name in [
        (a.activity, ACTIVITY, "activity level"),
        (a.smoking, SMOKING, "smoking"),
        (a.alcohol, ALCOHOL, "alcohol"),
        (a.impact, IMPACT, "effect on daily life"),
        (a.duration, DURATION, "how long"),
    ]:
        if value not in options:
            problems.append(f"Please choose an option for {name}.")
    return problems


def bmi(a: HealthCheckAnswers) -> float | None:
    """Body mass index, or None if weight or height is missing."""
    if not a.weight_kg or not a.height_cm:
        return None
    return round(a.weight_kg / (a.height_cm / 100) ** 2, 1)


def symptoms_in_text(text: str) -> set[str]:
    """Symptom keys whose keywords appear in free text (case-insensitive, whole words)."""
    text = text.lower()
    found = set()
    for key, sym in catalog()["symptoms"].items():
        for kw in sym.get("keywords", []):
            if re.search(r"(?<!\w)" + re.escape(kw.lower()) + r"(?!\w)", text):
                found.add(key)
                break
    return found


def _free_text(a: HealthCheckAnswers) -> str:
    return " \n ".join([a.other_symptoms, a.impact_details, a.notes, a.other_conditions])


def _risk_factors(a: HealthCheckAnswers, s: dict) -> tuple[int, list[str]]:
    rp = s["risk_points"]
    points, reasons = 0, []
    if a.age is not None and a.age >= 80:
        points += rp["age_80_plus"]
        reasons.append("Age 80 or over")
    elif a.age is not None and a.age >= 65:
        points += rp["age_65_plus"]
        reasons.append("Age 65 or over")
    b = bmi(a)
    if b is not None:
        if b >= 40:
            points += rp["bmi_40_plus"]
            reasons.append(f"BMI {b} (40 or over)")
        elif b >= 30:
            points += rp["bmi_30_plus"]
            reasons.append(f"BMI {b} (30 or over)")
        elif b < 18.5:
            points += rp["bmi_under_18_5"]
            reasons.append(f"BMI {b} (under 18.5)")
    n_prior = len(a.prior_conditions) + (1 if a.other_conditions.strip() else 0)
    if n_prior:
        points += rp["per_prior_condition"] * min(n_prior, rp["max_prior_conditions"])
        reasons.append(f"{n_prior} prior health condition{'s' if n_prior > 1 else ''}")
    if a.smoking == "current":
        points += rp["current_smoker"]
        reasons.append("Smokes now")
    if a.alcohol == "over_14":
        points += rp["alcohol_over_14_units"]
        reasons.append("Drinks more than 14 units a week")
    if a.activity == "sedentary":
        points += rp["sedentary"]
        reasons.append("Mostly inactive")
    return points, reasons


def _band(score: int, s: dict) -> str:
    for name, low in sorted(s["bands"].items(), key=lambda kv: -kv[1]):
        if score >= low:
            return name
    return "mild"


def _duration_fits(duration: str, wanted: str) -> bool:
    if wanted == "short":
        return duration in _SHORT
    if wanted == "long":
        return duration in _LONG
    return True


def possible_conditions(a: HealthCheckAnswers, symptom_keys: set[str], s: dict) -> list[PossibleCondition]:
    """The top conditions whose symptoms best match what the person reported."""
    cs = s["conditions"]
    labels = {k: v["label"] for k, v in catalog()["symptoms"].items()}
    b = bmi(a)
    results = []
    for c in catalog()["conditions"]:
        weights = c["symptoms"]
        matched = [k for k in weights if k in symptom_keys]
        if not matched:
            continue
        match = sum(weights[k] for k in matched) / sum(weights.values())
        reasons = ["Patient reported: " + ", ".join(labels[k].lower() for k in matched)]

        risk = c.get("risk", {})
        risk_hits = []
        if "age_over" in risk and a.age is not None and a.age > risk["age_over"]:
            risk_hits.append(f"age over {risk['age_over']}")
        if "bmi_over" in risk and b is not None and b > risk["bmi_over"]:
            risk_hits.append(f"BMI over {risk['bmi_over']}")
        if risk.get("smoker") and a.smoking == "current":
            risk_hits.append("smoking")
        names = catalog()["prior_conditions"]
        risk_hits += [names[k].lower() for k in risk.get("conditions", []) if k in a.prior_conditions]
        if risk_hits:
            match += cs["risk_bonus"] * len(risk_hits)
            reasons.append("Risk factors: " + ", ".join(risk_hits))

        if not _duration_fits(a.duration, c.get("duration", "any")):
            match *= cs["duration_mismatch"]
            reasons.append(
                "Less likely given the duration ("
                + ("this is usually short-lived" if c["duration"] == "short" else "this is usually long-term")
                + ")"
            )

        match = min(match, 1.0)
        if match >= cs["min_match"]:
            results.append(PossibleCondition(c["name"], c["about"], c["see"], round(match, 2), reasons))

    results.sort(key=lambda r: (-r.match, r.name))
    return results[: cs["top_n"]]


def score(a: HealthCheckAnswers, settings: dict | None = None) -> Report:
    """Read every answer and build the report: severity score, band, advice and possible conditions."""
    s = (settings or load_settings())["health_check"]
    mx = s["max_points"]
    syms = catalog()["symptoms"]

    ticked = {k for k in a.symptoms if k in syms}
    from_text = symptoms_in_text(_free_text(a)) - ticked
    all_keys = ticked | from_text

    risk_points, risk_reasons = _risk_factors(a, s)
    parts = {
        "pain": round(max(0, min(a.pain, 10)) / 10 * mx["pain"]),
        "symptoms": min(sum(syms[k]["weight"] for k in all_keys), mx["symptoms"]),
        "impact": min(s["impact_points"].get(a.impact, 0), mx["impact"]),
        "duration": min(s["duration_points"].get(a.duration, 0), mx["duration"]),
        "risk": min(risk_points, mx["risk"]),
    }
    total = sum(parts.values())

    red_flag_keys = sorted(k for k in all_keys if syms[k].get("red_flag"))
    if red_flag_keys:
        total = max(total, s["red_flag_floor"])
    total = max(0, min(100, total))
    band = _band(total, s)

    urgent = []
    if [k for k in red_flag_keys if k != "self_harm_thoughts"]:
        urgent.append(RED_FLAG_ADVICE)
    if "self_harm_thoughts" in red_flag_keys:
        urgent.append(SELF_HARM_ADVICE)

    order = list(syms)  # keep the catalogue order so reports read consistently
    return Report(
        answers=a,
        score=total,
        band=band,
        parts=parts,
        bmi=bmi(a),
        symptoms=[syms[k]["label"] for k in order if k in all_keys],
        symptoms_from_text=[syms[k]["label"] for k in order if k in from_text],
        red_flags=[syms[k]["label"] for k in red_flag_keys],
        risk_factors=risk_reasons,
        conditions=possible_conditions(a, all_keys, s),
        advice=BAND_ADVICE[band],
        urgent=urgent,
    )


_PATIENT_URGENT = {RED_FLAG_ADVICE: PATIENT_RED_FLAG_ADVICE, SELF_HARM_ADVICE: PATIENT_SELF_HARM_ADVICE}
_PATIENT_REASONS = [
    ("Patient reported: ", "You reported: "),
    ("Less likely given the duration (", "Less likely for how long you've had it ("),
]


def for_patient(r: Report) -> Report:
    """The same report (same score, band and conditions) with advice and reasons worded for the patient."""

    def reword(text: str) -> str:
        for gp, patient in _PATIENT_REASONS:
            text = text.replace(gp, patient)
        return text

    return replace(
        r,
        advice=PATIENT_BAND_ADVICE[r.band],
        urgent=[_PATIENT_URGENT.get(u, u) for u in r.urgent],
        conditions=[replace(c, reasons=[reword(x) for x in c.reasons]) for c in r.conditions],
    )


def report_text(r: Report, reader: str = "gp") -> str:
    """The report as plain text (Markdown), for downloading. `reader` is "gp" (the practice) or "patient"."""
    w = WORDING[reader]
    if reader == "patient":
        r = for_patient(r)
    a = r.answers
    prior = [catalog()["prior_conditions"][k] for k in a.prior_conditions]
    if a.other_conditions.strip():
        prior.append(a.other_conditions.strip())
    lines = [
        "# Health check report",
        "",
        f"**Severity score: {r.score}/100 ({BAND_LABELS[r.band]})**",
        "",
        *[f"> **Urgent:** {u}" for u in r.urgent],
        *([""] if r.urgent else []),
        f"**{w['action']}:** {r.advice}",
        "",
        f"## {w['about']}",
        f"- Age: {a.age if a.age is not None else 'not given'} · Gender: {a.gender}",
        f"- Weight: {f'{a.weight_kg:g} kg' if a.weight_kg else 'not given'} · "
        f"Height: {f'{a.height_cm:g} cm' if a.height_cm else 'not given'} · BMI: {r.bmi if r.bmi else 'n/a'}",
        f"- Prior conditions: {', '.join(prior) if prior else 'none'}",
        f"- Activity: {ACTIVITY.get(a.activity, a.activity)}",
        f"- Smoking: {SMOKING.get(a.smoking, a.smoking)} · Alcohol: {ALCOHOL.get(a.alcohol, a.alcohol)}",
        *([f"- Other habits: {a.other_habits.strip()}"] if a.other_habits.strip() else []),
        "",
        f"## {w['problem']}",
        f"- Pain: {a.pain}/10",
        f"- How long: {DURATION.get(a.duration, a.duration)}",
        f"- Effect on work and daily life: {IMPACT.get(a.impact, a.impact)}",
        *([f"  - {a.impact_details.strip()}"] if a.impact_details.strip() else []),
        f"- Symptoms: {', '.join(r.symptoms) if r.symptoms else 'none listed'}",
        *([f"  - {w['from_text']}: {', '.join(r.symptoms_from_text)}"] if r.symptoms_from_text else []),
        *([f"- {w['own_words']}: {a.other_symptoms.strip()}"] if a.other_symptoms.strip() else []),
        *([f"- Notes: {a.notes.strip()}"] if a.notes.strip() else []),
        "",
        "## How the score adds up",
        f"- Pain {r.parts['pain']} + symptoms {r.parts['symptoms']} + daily life {r.parts['impact']} "
        f"+ how long {r.parts['duration']} + risk factors {r.parts['risk']}"
        + (" (raised to the red-flag minimum)" if r.red_flags and r.score > sum(r.parts.values()) else ""),
        *([f"- Risk factors: {', '.join(r.risk_factors)}"] if r.risk_factors else []),
        "",
        f"## {w['conditions']}",
    ]
    if r.conditions:
        for i, c in enumerate(r.conditions, 1):
            lines += [f"{i}. **{c.name}** ({round(c.match * 100)}% match): {c.about} *{w['route']}: {c.see}.*"]
            lines += [f"   - {reason}" for reason in c.reasons]
    else:
        lines.append(w["no_match"])
    lines += ["", f"*{w['disclaimer']}*"]
    return "\n".join(lines)


# Hand-written synthetic examples: the first three reports in the GP inbox.
# Made up: they describe no real person.
DEMO_SUBMISSIONS: list[tuple[str, HealthCheckAnswers]] = [
    (
        "Demo A (synthetic)",
        HealthCheckAnswers(
            pain=7, age=68, gender="Female", weight_kg=82, height_cm=162, prior_conditions=["arthritis"],
            activity="light", smoking="former", alcohol="occasional", impact="moderate",
            impact_details="Stopped volunteering at the charity shop, can't manage the stairs at home.",
            symptoms=["joint_pain", "joint_stiffness", "reduced_mobility", "poor_sleep"],
            duration="over_1_year", notes="Right knee is worst, swells after walking.",
        ),
    ),
    (
        "Demo B (synthetic)",
        HealthCheckAnswers(
            pain=3, age=29, gender="Male", weight_kg=75, height_cm=180, activity="moderate", smoking="never",
            alcohol="within_14", impact="mild", symptoms=["fever", "cough", "muscle_pain", "fatigue", "sore_throat"],
            duration="1_to_7_days", notes="Started after a work trip.",
        ),
    ),
    (
        "Demo C (synthetic)",
        HealthCheckAnswers(
            pain=6, age=57, gender="Male", weight_kg=98, height_cm=175,
            prior_conditions=["high_blood_pressure", "diabetes"], activity="sedentary", smoking="current",
            alcohol="over_14", impact="moderate", symptoms=["shortness_of_breath", "fatigue"],
            other_symptoms="Tight chest when I walk up hills, goes away when I rest.", duration="1_to_4_weeks",
        ),
    ),
]


@dataclass
class Submission:
    """One health check in the GP inbox."""

    ref: str
    received: date
    answers: HealthCheckAnswers


def synthetic_submissions(settings: dict | None = None) -> list[Submission]:
    """A seeded batch of made-up health checks for the GP inbox, newest first.

    The three hand-written DEMO_SUBMISSIONS come first, then `health_check.synthetic.n`
    generated ones. Each generated patient is built around one condition from
    config/conditions.yaml: some of its symptoms, a fitting duration and, some of the
    time, its risk factors, plus random background details. Same seed, same inbox.
    """
    s_all = settings or load_settings()
    cfg = s_all["health_check"]["synthetic"]
    as_of = date.fromisoformat(str(s_all["synthetic"]["as_of_date"]))
    rng = random.Random(cfg["seed"])
    cat = catalog()
    sym_order = list(cat["symptoms"])
    background = [k for k, v in cat["symptoms"].items() if not v.get("red_flag")]
    prior_keys = list(cat["prior_conditions"])

    subs = [Submission(f"HC-{i + 1:04d}", as_of - timedelta(days=i), a) for i, (_, a) in enumerate(DEMO_SUBMISSIONS)]
    for _ in range(cfg["n"]):
        cond = rng.choice(cat["conditions"])
        ranked = sorted(cond["symptoms"], key=lambda k: -cond["symptoms"][k])
        picked = [ranked[0]] + rng.sample(ranked[1:], rng.randint(0, min(3, len(ranked) - 1)))
        if rng.random() < cfg["background_symptom_prob"]:
            picked.append(rng.choice(background))
        symptoms = [k for k in sym_order if k in set(picked)]

        risk = cond.get("risk", {})
        if "age_over" in risk:
            age = rng.randint(max(18, risk["age_over"] - 10), min(95, risk["age_over"] + 30))
        else:
            age = rng.randint(18, 85)
        gender = rng.choices(GENDERS, weights=[48, 47, 2, 1, 2])[0]
        height = round(rng.gauss({"Female": 164, "Male": 177}.get(gender, 170), 7))
        bmi_target = rng.uniform(20, 33) + (5 if "bmi_over" in risk and rng.random() < 0.5 else 0)
        weight = round(bmi_target * (height / 100) ** 2, 1)

        prior = [k for k in risk.get("conditions", []) if rng.random() < 0.5]
        prior += [k for k in rng.sample(prior_keys, rng.choice([0, 0, 1])) if k not in prior]
        if risk.get("smoker") and rng.random() < 0.5:
            smoking = "current"
        else:
            smoking = rng.choices(list(SMOKING), [60, 25, 15])[0]

        wanted = cond.get("duration", "any")
        fits = [d for d in DURATION if _duration_fits(d, wanted)]
        pain = rng.randint(1, 9)
        impact = list(IMPACT)[max(0, min(3, pain // 3 + rng.choice([-1, 0, 0, 1])))]

        subs.append(
            Submission(
                ref=f"HC-{len(subs) + 1:04d}",
                received=as_of - timedelta(days=rng.randint(0, cfg["days_back"])),
                answers=HealthCheckAnswers(
                    pain=pain,
                    age=age,
                    gender=gender,
                    weight_kg=weight,
                    height_cm=height,
                    prior_conditions=prior,
                    activity=rng.choices(list(ACTIVITY), [25, 40, 25, 10])[0],
                    smoking=smoking,
                    alcohol=rng.choices(list(ALCOHOL), [25, 35, 30, 10])[0],
                    impact=impact,
                    symptoms=symptoms,
                    duration=rng.choice(fits),
                ),
            )
        )
    subs.sort(key=lambda x: (x.received, x.ref), reverse=True)
    return subs
