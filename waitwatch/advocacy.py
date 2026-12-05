"""Turn a patient's check-in history into evidence a GP can act on and send.

Pure functions, no Streamlit, no AI: the letter and note are fixed templates
filled with numbers the scoring engine already produced. The GP edits them
before sending.

The letter asks the hospital team to *review* the patient's clinical
priority. It never changes waiting-list position itself: that decision stays
with the hospital clinicians, and the letter says so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Mapping

import pandas as pd

from waitwatch import scoring as sc
from waitwatch.question_bank import QuestionBank

# What a GP can record about a patient. Keys are stored; labels are shown.
GP_ACTIONS = {
    "confirmed": "Confirmed deterioration",
    "not_confirmed": "Reviewed: no deterioration, no action needed",
    "priority_request": "Asked the hospital to review clinical priority",
    "appointment": "Booked a practice appointment",
    "medication_review": "Medication or pain relief review",
    "other_referral": "Referred to another service (e.g. physio, MSK, pain clinic)",
    "contacted": "Contacted the patient (checked answers or gave safety-net advice)",
}


@dataclass(frozen=True)
class Evidence:
    """The facts behind a patient's current status, ready to quote."""

    patient_id: str
    specialty_label: str
    weeks_waited: int
    date_added: Any
    status: str
    first_date: Any
    first_composite: float | None
    latest_date: Any
    latest_composite: float | None
    deterioration_index: float | None
    slope: float | None
    n_checkins: int
    reliable_domains: list[tuple[str, float]] = field(default_factory=list)
    functional_impact: float | None = None
    more_medication: bool | None = None
    red_flags: list[str] = field(default_factory=list)

    @property
    def composite_change(self) -> float | None:
        """Change in the overall score from the first scored check-in to the latest (positive = worse)."""
        if self.first_composite is None or self.latest_composite is None:
            return None
        return self.latest_composite - self.first_composite


def build_evidence(patient: Mapping[str, Any], history: pd.DataFrame, bank: QuestionBank, rules: sc.ScoringRules) -> Evidence:
    """Collect the evidence for one patient from their scored check-ins (oldest first).

    `history` is the patient's rows from the classifications table. Red-flag
    check-ins have no scores, so the score figures come from the scored ones.
    """
    history = history.sort_values("week", kind="stable")
    scored = history[history["composite"].notna()]
    latest_row = history.iloc[-1] if len(history) else None
    latest_scored = scored.iloc[-1] if len(scored) else None
    reliable = []
    if latest_scored is not None:
        for key, dom in bank.domains.items():
            rci = latest_scored.get(f"rci_{key}")
            if dom.reliable_change and pd.notna(rci) and sc.is_reliable_deterioration(float(rci), rules.rci_threshold):
                reliable.append((dom.label["en"], float(rci)))
    flags = sorted({f for f in history.get("red_flags", pd.Series(dtype=str)).fillna("") for f in f.split("; ") if f})

    def num(row, col):
        return None if row is None or pd.isna(row.get(col)) else float(row[col])

    return Evidence(
        patient_id=str(patient["patient_id"]),
        specialty_label=bank.specialties[patient["specialty"]].label["en"],
        weeks_waited=int(patient["weeks_waited"]),
        date_added=patient["date_added"],
        status=str(latest_row["status"]) if latest_row is not None else "",
        first_date=scored.iloc[0]["date"] if len(scored) else None,
        first_composite=num(scored.iloc[0] if len(scored) else None, "composite"),
        latest_date=latest_scored["date"] if latest_scored is not None else None,
        latest_composite=num(latest_scored, "composite"),
        deterioration_index=num(latest_scored, "deterioration_index"),
        slope=num(latest_scored, "slope"),
        n_checkins=len(scored),
        reliable_domains=reliable,
        functional_impact=num(latest_scored, "functional_impact"),
        more_medication=None if latest_scored is None or pd.isna(latest_scored.get("more_medication"))
        else bool(latest_scored["more_medication"]),
        red_flags=flags,
    )


def evidence_lines(ev: Evidence, rules: sc.ScoringRules) -> list[str]:
    """The evidence as short bullet points, in the order a clinician reads them."""
    lines = []
    if ev.red_flags:
        lines.append(f"Red flag reported: {', '.join(ev.red_flags)}. The patient was told to seek care the same day.")
    if ev.first_composite is not None and ev.latest_composite is not None and ev.n_checkins >= 2:
        lines.append(
            f"Overall symptom score {ev.first_composite:.0f} → {ev.latest_composite:.0f} out of 100 "
            f"(higher = worse) between {ev.first_date} and {ev.latest_date}, over {ev.n_checkins} check-ins."
        )
    if ev.reliable_domains:
        doms = ", ".join(f"{name.lower()} (RCI {rci:.1f})" for name, rci in ev.reliable_domains)
        lines.append(f"Reliable deterioration beyond measurement error (RCI ≥ {rules.rci_threshold:g}) in: {doms}.")
    if ev.slope is not None and ev.slope > 0:
        lines.append(f"Still worsening: about {ev.slope:.1f} points every {rules.slope_per_weeks:g} weeks over recent check-ins.")
    if ev.functional_impact is not None:
        lines.append(f"Daily activities and work or caring limited at {100 * ev.functional_impact:.0f}% of the maximum.")
    if ev.more_medication:
        lines.append("Needed more medication or pain relief since the previous check-in.")
    if ev.deterioration_index is not None:
        lines.append(f"Deterioration index {ev.deterioration_index:.0f}/100 (review threshold {rules.flag_index:.0f}).")
    return lines


def hospital_letter(
    ev: Evidence,
    patient: Mapping[str, Any],
    rules: sc.ScoringRules,
    *,
    gp_name: str = "",
    practice: str = "",
    gp_note: str = "",
    gp_confirmed: bool = False,
    today: date | None = None,
) -> str:
    """Draft a letter asking the hospital team to review the patient's clinical priority.

    Factual and short: who, how long they have waited, the evidence, the GP's
    own assessment, and the request. The GP edits it before sending.
    """
    today = today or date.today()
    sex = str(patient.get("sex", "")).lower()
    who = f"{patient.get('age', '')}-year-old {sex}".strip()
    bullets = "\n".join(f"- {line}" for line in evidence_lines(ev, rules)) or "- No scored check-ins yet."
    assessment = (
        "I have reviewed these answers and I agree that the patient's condition has meaningfully deteriorated."
        if gp_confirmed
        else "I have reviewed these answers."
    )
    if gp_note.strip():
        assessment += f" {gp_note.strip()}"
    return f"""{practice or "[Practice name]"}
{today:%d %B %Y}

To: Consultant and waiting list team, {ev.specialty_label}, {patient.get("trust", "")} HSC Trust

Re: Request to review clinical priority while waiting
Patient: {ev.patient_id} (synthetic record), {who}
On the waiting list since {ev.date_added} ({ev.weeks_waited} weeks)

Dear colleague,

I am writing to ask you to review the clinical priority of this patient, whose condition has got worse while
they wait for treatment.

Since joining the list, the patient has reported their symptoms through regular WaitWatch NI check-ins. The
evidence from those check-ins is:

{bullets}

{assessment}

Please could you review whether the patient's clinical priority should change, or whether they need to be
seen sooner. I understand that prioritisation decisions remain with the hospital clinical team.

I am happy to discuss. Thank you for your help.

Yours sincerely,

{gp_name or "[Your name]"}
General Practitioner, {practice or "[Practice name]"}

---
Evidence from WaitWatch NI patient-reported check-ins (prototype, synthetic data). Scores are 0–100, higher
is worse. RCI = reliable change index against the patient's first check-in.
"""


def record_note(ev: Evidence, rules: sc.ScoringRules, actions: list[str] | None = None, gp_note: str = "") -> str:
    """A short note for the GP clinical record: status, key evidence and what was done."""
    lines = [f"WaitWatch NI review ({ev.specialty_label}, waiting {ev.weeks_waited} weeks): status {ev.status}."]
    lines += evidence_lines(ev, rules)
    if actions:
        lines.append("Action: " + "; ".join(GP_ACTIONS.get(a, a) for a in actions) + ".")
    if gp_note.strip():
        lines.append(f"GP note: {gp_note.strip()}")
    return " ".join(lines)
