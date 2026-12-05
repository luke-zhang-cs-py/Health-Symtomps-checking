"""Tests for the multi-specialty synthetic sample and the NISRA specialty-mix reader."""

import copy

import pandas as pd
import pytest
import yaml

from waitwatch import scoring as sc
from waitwatch.question_bank import DEFAULT_BANK_PATH, load_question_bank
from waitwatch.synthetic import generate_multispecialty_dataset, load_specialty_mix, read_nisra_specialty_counts

BANK = load_question_bank()
N = 200


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    empty = tmp_path_factory.mktemp("no_nisra")
    return generate_multispecialty_dataset(seed=11, n=N, nisra_dir=empty)


def test_same_seed_gives_identical_data(data, tmp_path):
    again = generate_multispecialty_dataset(seed=11, n=N, nisra_dir=tmp_path)
    for name in ("patients", "checkins", "classifications", "reviews"):
        pd.testing.assert_frame_equal(data[name], again[name])


def test_different_seed_gives_different_data(data, tmp_path):
    other = generate_multispecialty_dataset(seed=12, n=N, nisra_dir=tmp_path)
    assert not data["patients"].equals(other["patients"])


def test_patients_cover_bank_specialties_with_valid_fields(data):
    p = data["patients"]
    assert set(p["specialty"]) <= set(BANK.specialties) and p["specialty"].nunique() >= 4
    assert p["deprivation_quintile"].between(1, 5).all()
    assert (p.loc[p["specialty"] == "gynaecology", "sex"] == "female").all()


def test_answers_stay_within_each_items_range(data):
    c = data["checkins"]
    for spec in BANK.specialties:
        rows = c[c["patient_id"].isin(data["patients"].loc[data["patients"]["specialty"] == spec, "patient_id"]) & c["answered"]]
        for it in BANK.items_for(spec):
            assert rows[it.id].between(it.min, it.max).all(), it.id


def test_every_path_is_exercised(data):
    statuses = set(data["classifications"]["status"])
    assert statuses == set(sc.STATUSES), statuses


def test_about_two_percent_report_a_red_flag():
    d = generate_multispecialty_dataset(seed=3, n=1000, nisra_dir="/nonexistent")
    share = d["patients"]["sim_red_flag"].mean()
    assert 0.01 <= share <= 0.035
    urgent = d["classifications"]["status"].eq(sc.URGENT_SELF_REFER).sum()
    assert urgent >= 0.5 * d["patients"]["sim_red_flag"].sum()


def test_human_check_comes_from_noisy_and_exaggerating_responders(data):
    c = data["classifications"].merge(data["patients"][["patient_id", "sim_archetype"]], on="patient_id")
    hc = c[c["status"] == sc.HUMAN_CHECK]
    assert hc["sim_archetype"].isin(["noisy", "exaggerator"]).mean() > 0.8


def test_review_items_one_per_flagged_patient(data):
    flagged = set(data["classifications"].loc[data["classifications"]["status"] == sc.FLAG_FOR_REVIEW, "patient_id"])
    assert set(data["reviews"]["patient_id"]) == flagged and data["reviews"]["patient_id"].is_unique


# --- NISRA specialty mix -------------------------------------------------------


def write_nisra_like(path):
    """A small workbook shaped like a NISRA release: title rows, a header row, trust columns and a Total."""
    rows = [
        ["Northern Ireland Waiting Time Statistics: Outpatient", None, None, None],
        ["Table 4: Patients waiting by specialty", None, None, None],
        [None, None, None, None],
        ["Specialty", "Belfast", "Western", "Total"],
        ["Trauma & Orthopaedics", 100, 300, 400],
        ["ENT", 50, 50, 100],
        ["Ophthalmology", 150, 150, 300],
        ["Gynaecology", 60, 40, 100],
        ["Gastroenterology", 70, 30, 100],
        ["Dermatology", 500, 500, 1000],
        ["Total", 930, 1070, 2000],
    ]
    with pd.ExcelWriter(path) as xl:
        pd.DataFrame([["notes"]]).to_excel(xl, sheet_name="Contents", header=False, index=False)
        pd.DataFrame(rows).to_excel(xl, sheet_name="Table 4", header=False, index=False)


def test_reads_specialty_counts_from_a_nisra_style_table(tmp_path):
    write_nisra_like(tmp_path / "nisra.xlsx")
    counts = read_nisra_specialty_counts(tmp_path / "nisra.xlsx")
    assert counts["trauma and orthopaedics"] == 400 and counts["ent"] == 100
    assert "total" not in counts


def test_specialty_mix_follows_nisra_counts(tmp_path):
    write_nisra_like(tmp_path / "nisra.xlsx")
    shares, source = load_specialty_mix(BANK, tmp_path)
    assert "NISRA" in source
    assert shares["orthopaedics"] == pytest.approx(0.4) and shares["ophthalmology"] == pytest.approx(0.3)
    assert sum(shares.values()) == pytest.approx(1.0)


def test_missing_nisra_file_falls_back_with_clear_warning(tmp_path, capsys):
    shares, source = load_specialty_mix(BANK, tmp_path)
    assert "PLACEHOLDER" in source
    assert "WARNING" in capsys.readouterr().err
    assert shares == pytest.approx({k: 1 / len(BANK.specialties) for k in BANK.specialties})


def test_unparseable_nisra_file_falls_back_with_clear_warning(tmp_path, capsys):
    (tmp_path / "broken.xlsx").write_bytes(b"this is not a spreadsheet")
    shares, source = load_specialty_mix(BANK, tmp_path)
    assert "PLACEHOLDER" in source
    err = capsys.readouterr().err
    assert "broken.xlsx" in err and "WARNING" in err


# --- adding a specialty with YAML only, end to end ---------------------------


def test_dummy_specialty_via_yaml_only_end_to_end(tmp_path):
    """New specialty in YAML -> appears in synthetic data -> its check-ins are scored, red flag included."""
    raw = yaml.safe_load(DEFAULT_BANK_PATH.read_text(encoding="utf-8"))
    raw = copy.deepcopy(raw)
    raw["specialty_modules"]["dermatology"] = {
        "label": {"en": "Dermatology", "pl": "Dermatologia"},
        "nisra_names": ["Dermatology"],
        "fallback_share": 0.2,
        "items": [
            {"id": f"skin_{i}", "text": {"en": f"Skin question {i}", "pl": f"Pytanie {i}"}, "type": "scale",
             "min": 0, "max": 4, "direction": "higher_is_worse", "domain": "specialty"} for i in range(4)
        ],
        "consistency_pairs": [],
    }
    raw["red_flags"]["by_specialty"]["dermatology"] = [
        {"id": "rf_bleeding_mole", "text": {"en": "Is a mole bleeding?", "pl": "Czy znamię krwawi?"},
         "label": {"en": "bleeding mole", "pl": "krwawiące znamię"}}
    ]
    path = tmp_path / "questionnaire.yaml"
    path.write_text(yaml.safe_dump(raw, allow_unicode=True), encoding="utf-8")
    bank = load_question_bank(path)

    write_nisra_like(tmp_path / "nisra.xlsx")  # the file has Dermatology counts, matched via nisra_names
    shares, source = load_specialty_mix(bank, tmp_path)
    assert shares["dermatology"] == pytest.approx(0.5) and "NISRA" in source

    d = generate_multispecialty_dataset(bank=bank, seed=5, n=300, nisra_dir=tmp_path)
    derm = set(d["patients"].loc[d["patients"]["specialty"] == "dermatology", "patient_id"])
    assert len(derm) > 50
    scored = d["classifications"][d["classifications"]["patient_id"].isin(derm)]
    assert len(scored) > 0
    not_urgent = scored[scored["status"] != sc.URGENT_SELF_REFER]  # urgent rows skip scoring by design
    assert not_urgent["domain_specialty"].notna().all()
    assert d["checkins"].loc[d["checkins"]["patient_id"].isin(derm) & d["checkins"]["answered"], "skin_0"].notna().all()
