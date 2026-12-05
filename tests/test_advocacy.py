"""Tests for waitwatch/advocacy.py: the evidence summary, hospital letter and record note."""

from datetime import date

import pandas as pd
import pytest

from waitwatch import advocacy as adv
from waitwatch import scoring as sc
from waitwatch.config import load_settings
from waitwatch.question_bank import load_question_bank
from waitwatch.synthetic import generate_multispecialty_dataset

BANK = load_question_bank()
RULES = sc.ScoringRules.from_settings(load_settings())


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    return generate_multispecialty_dataset(seed=21, n=300, nisra_dir=tmp_path_factory.mktemp("none"))


def patient_with(data, status):
    latest = data["classifications"].sort_values("week").groupby("patient_id").tail(1)
    pid = latest.loc[latest["status"] == status, "patient_id"].iloc[0]
    p = data["patients"].set_index("patient_id").loc[pid].to_dict() | {"patient_id": pid}
    hist = data["classifications"][data["classifications"]["patient_id"] == pid]
    return p, hist


def test_evidence_for_flagged_patient_matches_engine(data):
    p, hist = patient_with(data, sc.FLAG_FOR_REVIEW)
    ev = adv.build_evidence(p, hist, BANK, RULES)
    last = hist.sort_values("week").iloc[-1]
    assert ev.status == sc.FLAG_FOR_REVIEW
    assert ev.latest_composite == pytest.approx(last["composite"])
    assert ev.deterioration_index == pytest.approx(last["deterioration_index"])
    for name, rci in ev.reliable_domains:
        assert rci >= RULES.rci_threshold
    assert ev.weeks_waited == p["weeks_waited"]


def test_letter_quotes_the_evidence_and_leaves_the_decision_to_the_hospital(data):
    p, hist = patient_with(data, sc.FLAG_FOR_REVIEW)
    ev = adv.build_evidence(p, hist, BANK, RULES)
    text = adv.hospital_letter(ev, p, RULES, gp_name="Dr Test", practice="Synthetic Practice A",
                               gp_note="Pain now waking her nightly.", gp_confirmed=True, today=date(2026, 11, 30))
    assert "Request to review clinical priority" in text
    assert f"({ev.weeks_waited} weeks)" in text
    assert "prioritisation decisions remain with the hospital clinical team" in text
    assert "I agree that the patient's condition has meaningfully deteriorated" in text
    assert "Pain now waking her nightly." in text
    assert "Dr Test" in text and "Synthetic Practice A" in text and "30 November 2026" in text
    for line in adv.evidence_lines(ev, RULES):
        assert line in text


def test_letter_never_mentions_deprivation(data):
    p, hist = patient_with(data, sc.FLAG_FOR_REVIEW)
    text = adv.hospital_letter(adv.build_evidence(p, hist, BANK, RULES), p, RULES).lower()
    assert "deprivation" not in text and "quintile" not in text


def test_letter_has_placeholders_when_details_missing(data):
    p, hist = patient_with(data, sc.FLAG_FOR_REVIEW)
    text = adv.hospital_letter(adv.build_evidence(p, hist, BANK, RULES), p, RULES)
    assert "[Your name]" in text and "[Practice name]" in text
    assert "I agree" not in text  # not confirmed yet, so it doesn't claim agreement


def test_red_flag_patient_evidence_mentions_the_flag(data):
    p, hist = patient_with(data, sc.URGENT_SELF_REFER)
    ev = adv.build_evidence(p, hist, BANK, RULES)
    assert ev.red_flags
    assert any("Red flag reported" in line for line in adv.evidence_lines(ev, RULES))


def test_record_note_lists_actions_and_note(data):
    p, hist = patient_with(data, sc.FLAG_FOR_REVIEW)
    ev = adv.build_evidence(p, hist, BANK, RULES)
    note = adv.record_note(ev, RULES, ["confirmed", "priority_request"], "Discussed with patient.")
    assert adv.GP_ACTIONS["confirmed"] in note and adv.GP_ACTIONS["priority_request"] in note
    assert "Discussed with patient." in note and ev.specialty_label in note


def test_evidence_with_no_scored_checkins_is_safe():
    p = {"patient_id": "Q1", "specialty": "ent", "weeks_waited": 3, "date_added": "2026-11-01"}
    empty = pd.DataFrame(columns=["week", "date", "status", "composite", "red_flags"])
    ev = adv.build_evidence(p, empty, BANK, RULES)
    assert ev.n_checkins == 0 and ev.composite_change is None
    assert "No scored check-ins yet." in adv.hospital_letter(ev, p, RULES)
