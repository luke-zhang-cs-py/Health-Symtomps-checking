"""Tests for config/questionnaire.yaml and waitwatch/question_bank.py."""

import copy

import pytest
import yaml

from waitwatch import scoring as sc
from waitwatch.config import load_settings
from waitwatch.question_bank import DEFAULT_BANK_PATH, QuestionBankError, load_question_bank, parse_question_bank

RAW = yaml.safe_load(DEFAULT_BANK_PATH.read_text(encoding="utf-8"))
BANK = load_question_bank()
RULES = sc.ScoringRules.from_settings(load_settings())

CORE_ITEMS = {
    "pain_avg": (0, 10), "daily_activity": (1, 5), "sleep_disruption": (1, 5), "mood_low": (0, 3),
    "mood_interest": (0, 3), "work_caring": (1, 5), "global_change": (0, 2), "more_medication": (0, 1),
}

DUMMY = {
    "label": {"en": "Dermatology", "pl": "Dermatologia"},
    "modelled_on": "test only",
    "nisra_names": ["Dermatology"],
    "fallback_share": 0.2,
    "items": [
        {"id": f"skin_{i}", "text": {"en": f"Skin question {i}", "pl": f"Pytanie {i}"}, "type": "scale",
         "min": 0, "max": 4, "direction": "higher_is_worse", "domain": "specialty"}
        for i in range(3)
    ],
    "consistency_pairs": [["skin_0", "skin_1"]],
}
DUMMY_FLAG = [{"id": "rf_bleeding_mole", "text": {"en": "Is a mole bleeding?", "pl": "Czy znamię krwawi?"},
               "label": {"en": "bleeding mole", "pl": "krwawiące znamię"}}]


def with_dummy(raw=RAW):
    out = copy.deepcopy(raw)
    out["specialty_modules"]["dermatology"] = copy.deepcopy(DUMMY)
    out["red_flags"]["by_specialty"]["dermatology"] = copy.deepcopy(DUMMY_FLAG)
    return out


def test_core_module_matches_spec():
    items = {it.id: it for it in BANK.core_items}
    assert set(items) == set(CORE_ITEMS)
    for iid, (lo, hi) in CORE_ITEMS.items():
        assert (items[iid].min, items[iid].max) == (lo, hi)


def test_five_specialties_with_3_to_5_items_and_red_flags():
    assert set(BANK.specialties) == {"orthopaedics", "ent", "ophthalmology", "gynaecology", "gastroenterology"}
    for mod in BANK.specialties.values():
        assert 3 <= len(mod.items) <= 5
        assert mod.red_flags, f"{mod.key} has no red flags"


def test_red_flags_marked_as_examples_needing_sign_off():
    assert BANK.red_flag_sign_off == "EXAMPLES — REQUIRES CLINICAL SIGN-OFF"
    assert "EXAMPLES — REQUIRES CLINICAL SIGN-OFF" in DEFAULT_BANK_PATH.read_text(encoding="utf-8")


def test_every_item_has_both_languages_direction_and_domain():
    for spec in BANK.specialties:
        for it in BANK.items_for(spec):
            assert it.text["en"] and it.text["pl"]
            assert it.direction in ("higher_is_worse", "higher_is_better")
            assert it.domain in BANK.domains


def test_domain_weights_must_sum_to_one():
    bad = copy.deepcopy(RAW)
    bad["domains"]["pain"]["weight"] = 0.5
    with pytest.raises(QuestionBankError, match="sum to 1.0"):
        parse_question_bank(bad)


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda r: r["core_module"]["items"][0].update(domain="nope"), "not defined"),
        (lambda r: r["core_module"]["items"][0].update(type="slider"), "type must be"),
        (lambda r: r["core_module"]["items"][0]["text"].pop("pl"), "every language"),
        (lambda r: r["red_flags"]["by_specialty"].pop("ent"), "no entry for 'ent'"),
        (lambda r: r["red_flags"].update(sign_off="ok"), "SIGN-OFF"),
        (lambda r: r["specialty_modules"]["ent"]["items"].pop(), None),  # 3 items is still fine
        (lambda r: r["specialty_modules"]["ent"]["items"].extend(copy.deepcopy(r["specialty_modules"]["ent"]["items"][:2])), "duplicate id"),
    ],
)
def test_bank_validation_gives_clear_errors(mutate, message):
    bad = copy.deepcopy(RAW)
    mutate(bad)
    if message is None:
        parse_question_bank(bad)
    else:
        with pytest.raises(QuestionBankError, match=message):
            parse_question_bank(bad)


def test_dummy_specialty_via_yaml_only_classifies(tmp_path):
    """Adding a specialty needs only YAML: write a new file, load it, classify a check-in."""
    path = tmp_path / "questionnaire.yaml"
    path.write_text(yaml.safe_dump(with_dummy(), allow_unicode=True), encoding="utf-8")
    bank = load_question_bank(path)
    assert "dermatology" in bank.specialties

    def answers(level):
        return {it.id: round(it.min + level * (it.max - it.min)) for it in bank.items_for("dermatology")}

    history = [sc.CheckIn(6 * i, {**answers(0.2), "global_change": 1, "more_medication": 0}) for i in range(4)]
    ok = sc.classify(sc.CheckIn(24, {**answers(0.2), "global_change": 1, "more_medication": 0}), history[0], history, "dermatology", bank, RULES)
    assert ok.status == sc.STABLE and ok.domain_scores["specialty"] is not None
    urgent = sc.classify(sc.CheckIn(24, answers(0.2), {"rf_bleeding_mole": True}), history[0], history, "dermatology", bank, RULES)
    assert urgent.status == sc.URGENT_SELF_REFER and "bleeding mole" in urgent.reasons[0]
