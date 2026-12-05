"""Load and check the multi-specialty question bank in config/questionnaire.yaml.

Everything about the questions (wording, scales, which domain they belong
to, red flags, specialties) lives in the YAML file. This module only reads it
and checks it is complete and consistent, so that adding a specialty needs a
YAML change and nothing else.

If the file has a mistake, load_question_bank() raises QuestionBankError with
a message that says exactly what is wrong and where.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from waitwatch.config import REPO_ROOT
from waitwatch.scoring import validate_weights

DEFAULT_BANK_PATH = REPO_ROOT / "config" / "questionnaire.yaml"
ITEM_TYPES = ("scale", "choice", "yes_no")
DIRECTIONS = ("higher_is_worse", "higher_is_better")
LANGUAGES = ("en", "pl")
_ID = re.compile(r"^[a-z][a-z0-9_]*$")


class QuestionBankError(ValueError):
    """The question bank YAML is incomplete or inconsistent."""


@dataclass(frozen=True)
class Domain:
    """A group of items scored together, e.g. "pain" or "mood"."""

    key: str
    label: dict[str, str]
    weight: float
    sd: float
    test_retest_r: float
    reliable_change: bool


@dataclass(frozen=True)
class Item:
    """One question. `value_labels` holds the on-screen answer text for each value, when the YAML gives it."""

    id: str
    text: dict[str, str]
    type: str
    min: int
    max: int
    direction: str
    domain: str
    value_labels: tuple[tuple[int, dict[str, str]], ...] = ()
    anchors: dict[str, dict[str, str]] | None = None

    @property
    def higher_is_worse(self) -> bool:
        """True when a bigger answer means the patient is worse."""
        return self.direction == "higher_is_worse"

    def label_for(self, value: int, lang: str = "en") -> str:
        """The answer text for a value, or the number itself if the scale has no labels."""
        for v, text in self.value_labels:
            if v == value:
                return text[lang]
        return str(value)


@dataclass(frozen=True)
class RedFlag:
    """A yes/no warning-sign question. Any "yes" means: seek care today."""

    id: str
    text: dict[str, str]
    label: dict[str, str]


@dataclass(frozen=True)
class SpecialtyModule:
    """The extra questions, red flags and settings for one specialty."""

    key: str
    label: dict[str, str]
    modelled_on: str
    nisra_names: tuple[str, ...]
    fallback_share: float
    items: tuple[Item, ...]
    consistency_pairs: tuple[tuple[str, str], ...]
    red_flags: tuple[RedFlag, ...]


@dataclass(frozen=True)
class QuestionBank:
    """The whole question bank: domains, core items and one module per specialty."""

    version: int
    domains: dict[str, Domain]
    core_items: tuple[Item, ...]
    core_consistency_pairs: tuple[tuple[str, str], ...]
    specialties: dict[str, SpecialtyModule]
    red_flag_sign_off: str

    def items_for(self, specialty: str) -> tuple[Item, ...]:
        """Core items followed by the specialty's own items."""
        return self.core_items + self.specialty(specialty).items

    def red_flags_for(self, specialty: str) -> tuple[RedFlag, ...]:
        """The specialty's red-flag questions (asked first)."""
        return self.specialty(specialty).red_flags

    def consistency_pairs_for(self, specialty: str) -> tuple[tuple[str, str], ...]:
        """Related item pairs checked for consistency: core pairs plus the specialty's."""
        return self.core_consistency_pairs + self.specialty(specialty).consistency_pairs

    def specialty(self, key: str) -> SpecialtyModule:
        """Look up a specialty module, with a clear error for unknown names."""
        try:
            return self.specialties[key]
        except KeyError:
            raise KeyError(f"Unknown specialty {key!r}. Known: {sorted(self.specialties)}") from None

    def item(self, item_id: str) -> Item:
        """Find any item (core or specialty) by id."""
        for it in self.core_items:
            if it.id == item_id:
                return it
        for mod in self.specialties.values():
            for it in mod.items:
                if it.id == item_id:
                    return it
        raise KeyError(f"Unknown item {item_id!r}")

    @property
    def domain_weights(self) -> dict[str, float]:
        """Composite-score weight for each domain."""
        return {k: d.weight for k, d in self.domains.items()}


# ---------------------------------------------------------------------------
# Loading and validation
# ---------------------------------------------------------------------------


def load_question_bank(path: str | Path | None = None) -> QuestionBank:
    """Read the question bank YAML, check it thoroughly and return a QuestionBank.

    With no argument it reads config/questionnaire.yaml. The result for the
    default file is cached.
    """
    path = Path(path) if path else DEFAULT_BANK_PATH
    return _load_cached(str(path.resolve()))


@lru_cache(maxsize=8)
def _load_cached(path: str) -> QuestionBank:
    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return parse_question_bank(raw, source=path)


def parse_question_bank(raw: dict[str, Any], source: str = "<dict>") -> QuestionBank:
    """Build and check a QuestionBank from an already-parsed YAML dictionary."""

    def fail(msg: str) -> None:
        raise QuestionBankError(f"{source}: {msg}")

    if not isinstance(raw, dict):
        fail("the file must contain a YAML mapping")
    for key in ("domains", "core_module", "specialty_modules", "red_flags"):
        if key not in raw:
            fail(f"missing top-level section {key!r}")

    # Domains
    domains: dict[str, Domain] = {}
    for key, d in raw["domains"].items():
        for field in ("label", "weight", "sd", "test_retest_r", "reliable_change"):
            if field not in d:
                fail(f"domain {key!r} is missing {field!r}")
        if not 0 <= d["test_retest_r"] < 1:
            fail(f"domain {key!r}: test_retest_r must be at least 0 and below 1, got {d['test_retest_r']}")
        if d["sd"] <= 0:
            fail(f"domain {key!r}: sd must be positive, got {d['sd']}")
        _check_langs(d["label"], f"domain {key!r} label", fail)
        domains[key] = Domain(key, dict(d["label"]), float(d["weight"]), float(d["sd"]),
                              float(d["test_retest_r"]), bool(d["reliable_change"]))
    try:
        validate_weights({k: d.weight for k, d in domains.items()}, "Domain weights in questionnaire.yaml")
    except ValueError as e:
        fail(str(e))

    seen_ids: set[str] = set()

    def parse_items(raw_items: list, where: str) -> tuple[Item, ...]:
        if not raw_items:
            fail(f"{where} has no items")
        return tuple(_parse_item(it, where, domains, seen_ids, fail) for it in raw_items)

    core = raw["core_module"]
    core_items = parse_items(core.get("items"), "core_module")
    core_ids = {it.id for it in core_items}
    for required in ("daily_activity", "work_caring", "more_medication", "global_change"):
        if required not in core_ids:
            fail(f"core_module must include item {required!r} (the scoring engine uses it)")
    core_pairs = _parse_pairs(core.get("consistency_pairs", []), core_ids, "core_module", fail)

    rf = raw["red_flags"]
    if "by_specialty" not in rf:
        fail("red_flags needs a 'by_specialty' mapping")
    if "REQUIRES CLINICAL SIGN-OFF" not in str(rf.get("sign_off", "")):
        fail("red_flags.sign_off must say 'EXAMPLES — REQUIRES CLINICAL SIGN-OFF'")

    specialties: dict[str, SpecialtyModule] = {}
    if not raw["specialty_modules"]:
        fail("specialty_modules is empty")
    for key, m in raw["specialty_modules"].items():
        where = f"specialty_modules.{key}"
        if not _ID.match(key):
            fail(f"{where}: specialty keys must be lowercase letters, digits and underscores")
        for field in ("label", "items", "nisra_names", "fallback_share"):
            if field not in m:
                fail(f"{where} is missing {field!r}")
        items = parse_items(m["items"], where)
        if not 3 <= len(items) <= 5:
            fail(f"{where} must have 3 to 5 items, has {len(items)}")
        if key not in rf["by_specialty"]:
            fail(f"red_flags.by_specialty has no entry for {key!r} (use an empty list if it has none)")
        flags = []
        for f in rf["by_specialty"][key] or []:
            for field in ("id", "text", "label"):
                if field not in f:
                    fail(f"red flag in {key!r} is missing {field!r}")
            if f["id"] in seen_ids:
                fail(f"duplicate id {f['id']!r}")
            seen_ids.add(f["id"])
            _check_langs(f["text"], f"red flag {f['id']!r} text", fail)
            _check_langs(f["label"], f"red flag {f['id']!r} label", fail)
            flags.append(RedFlag(f["id"], dict(f["text"]), dict(f["label"])))
        ids_here = core_ids | {it.id for it in items}
        specialties[key] = SpecialtyModule(
            key=key,
            label=dict(m["label"]),
            modelled_on=str(m.get("modelled_on", "")),
            nisra_names=tuple(m["nisra_names"]),
            fallback_share=float(m["fallback_share"]),
            items=items,
            consistency_pairs=_parse_pairs(m.get("consistency_pairs", []), ids_here, where, fail),
            red_flags=tuple(flags),
        )
    unknown = set(rf["by_specialty"]) - set(specialties)
    if unknown:
        fail(f"red_flags.by_specialty mentions specialties with no module: {sorted(unknown)}")

    return QuestionBank(
        version=int(raw.get("version", 0)),
        domains=domains,
        core_items=core_items,
        core_consistency_pairs=core_pairs,
        specialties=specialties,
        red_flag_sign_off=str(rf["sign_off"]),
    )


def _parse_item(it: dict, where: str, domains: dict, seen_ids: set, fail) -> Item:
    for field in ("id", "text", "type", "min", "max", "direction", "domain"):
        if field not in it:
            fail(f"an item in {where} is missing {field!r} ({it.get('id', 'no id')})")
    iid = it["id"]
    if not _ID.match(iid):
        fail(f"item id {iid!r} in {where} must be lowercase letters, digits and underscores")
    if iid in seen_ids:
        fail(f"duplicate id {iid!r}")
    seen_ids.add(iid)
    _check_langs(it["text"], f"item {iid!r} text", fail)
    if it["type"] not in ITEM_TYPES:
        fail(f"item {iid!r}: type must be one of {ITEM_TYPES}, got {it['type']!r}")
    if it["direction"] not in DIRECTIONS:
        fail(f"item {iid!r}: direction must be one of {DIRECTIONS}, got {it['direction']!r}")
    if it["domain"] not in domains:
        fail(f"item {iid!r}: domain {it['domain']!r} is not defined under 'domains:'")
    lo, hi = it["min"], it["max"]
    if not (isinstance(lo, int) and isinstance(hi, int)) or lo >= hi:
        fail(f"item {iid!r}: min and max must be whole numbers with min < max, got {lo}, {hi}")
    if it["type"] == "yes_no" and (lo, hi) != (0, 1):
        fail(f"item {iid!r}: yes_no items must have min 0 and max 1")

    value_labels: list[tuple[int, dict]] = []
    if it["type"] == "choice":
        opts = it.get("options") or []
        values = [o.get("value") for o in opts]
        if values != list(range(lo, hi + 1)):
            fail(f"item {iid!r}: options must have values {list(range(lo, hi + 1))} in order, got {values}")
        for o in opts:
            _check_langs(o, f"item {iid!r} option {o.get('value')}", fail)
            value_labels.append((o["value"], {k: o[k] for k in LANGUAGES}))
    elif it["type"] == "yes_no":
        value_labels = [(0, {"en": "No", "pl": "Nie"}), (1, {"en": "Yes", "pl": "Tak"})]
    elif it.get("labels"):
        labels = it["labels"]
        if len(labels) != hi - lo + 1:
            fail(f"item {iid!r}: needs {hi - lo + 1} labels (one per value {lo}–{hi}), has {len(labels)}")
        for i, lab in enumerate(labels):
            _check_langs(lab, f"item {iid!r} label {lo + i}", fail)
            value_labels.append((lo + i, dict(lab)))
    anchors = it.get("anchors")
    if anchors is not None:
        for end in ("min", "max"):
            if end not in anchors:
                fail(f"item {iid!r}: anchors needs {end!r}")
            _check_langs(anchors[end], f"item {iid!r} anchor {end}", fail)
    return Item(iid, dict(it["text"]), it["type"], lo, hi, it["direction"], it["domain"],
                tuple(value_labels), anchors)


def _parse_pairs(raw_pairs, valid_ids: set, where: str, fail) -> tuple[tuple[str, str], ...]:
    pairs = []
    for p in raw_pairs or []:
        if len(p) != 2 or not all(x in valid_ids for x in p):
            fail(f"{where}: consistency pair {p} must name two items available to that module")
        pairs.append((p[0], p[1]))
    return tuple(pairs)


def _check_langs(d, what: str, fail) -> None:
    if not isinstance(d, dict) or any(not d.get(lang) for lang in LANGUAGES):
        fail(f"{what} needs text for every language {LANGUAGES}")
