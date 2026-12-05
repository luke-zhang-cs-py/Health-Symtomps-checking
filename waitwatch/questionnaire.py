"""The PLACEHOLDER 12-item function questionnaire.

This is NOT the Oxford Hip Score or Oxford Knee Score. Those are licensed
and must not be used without a licence. The wording below was written by
the team for the prototype and has not been validated.

Scoring: each item is answered 0–4, where 4 means "no difficulty" and
0 means "unable / extreme difficulty". The total is the sum of the 12
items, so it runs from 0 to 48 and HIGHER IS BETTER.

How to swap in a different questionnaire later
----------------------------------------------
1. Replace ITEMS (and STEM / RESPONSE_OPTIONS if the answer scale changes).
2. Update `questionnaire.related_pairs`, `item_min` and `item_max` in
   config/settings.yaml, and re-check the flagging thresholds there.
3. Run `pytest`. tests/test_flagging.py checks that every related pair
   refers to a real item key.
Nothing else in the code refers to individual items by name.

The Polish (PL) text is a first draft and must be checked by a native
speaker before anyone sees it.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    """One question: a stable key used in data files, plus its text per language."""

    key: str
    text: dict[str, str]


LANGUAGES = ("en", "pl")

STEM = {
    "en": "In the past week, how much has your hip or knee problem made it harder to…",
    "pl": "W ostatnim tygodniu, jak bardzo problem z biodrem lub kolanem utrudniał Ci…",
}

ITEMS: tuple[Item, ...] = (
    Item("rest", {"en": "rest or sit still", "pl": "odpoczynek lub siedzenie"}),
    Item("sleep", {"en": "sleep at night", "pl": "sen w nocy"}),
    Item("walk_home", {"en": "walk around your home", "pl": "chodzenie po domu"}),
    Item(
        "walk_outside",
        {
            "en": "walk outside for 15 minutes or more",
            "pl": "chodzenie na zewnątrz przez 15 minut lub dłużej",
        },
    ),
    Item("stairs", {"en": "go up or down stairs", "pl": "wchodzenie i schodzenie po schodach"}),
    Item("chair", {"en": "get up from a chair", "pl": "wstawanie z krzesła"}),
    Item("washing", {"en": "wash and dry yourself", "pl": "mycie się i wycieranie"}),
    Item("socks", {"en": "put on socks or shoes", "pl": "zakładanie skarpet lub butów"}),
    Item("household", {"en": "do household tasks", "pl": "prace domowe"}),
    Item("shopping", {"en": "go shopping or run errands", "pl": "zakupy lub załatwianie spraw"}),
    Item(
        "transport",
        {
            "en": "get in or out of a car or bus",
            "pl": "wsiadanie do samochodu lub autobusu i wysiadanie",
        },
    ),
    Item("enjoy", {"en": "enjoy everyday life", "pl": "cieszenie się codziennym życiem"}),
)

ITEM_KEYS: tuple[str, ...] = tuple(item.key for item in ITEMS)

# (value, text per language). Listed best first, which is the order shown on screen.
RESPONSE_OPTIONS: tuple[tuple[int, dict[str, str]], ...] = (
    (4, {"en": "Not at all", "pl": "Wcale"}),
    (3, {"en": "A little", "pl": "Trochę"}),
    (2, {"en": "Moderately", "pl": "Umiarkowanie"}),
    (1, {"en": "A lot", "pl": "Bardzo"}),
    (0, {"en": "Unable / extremely", "pl": "Nie jestem w stanie / skrajnie"}),
)

ITEM_MIN = 0
ITEM_MAX = 4
MAX_SCORE = ITEM_MAX * len(ITEMS)  # 48


def item_text(key: str, lang: str = "en") -> str:
    """Return the wording of one item in the chosen language ("en" or "pl")."""
    for item in ITEMS:
        if item.key == key:
            return item.text[lang]
    raise KeyError(f"Unknown questionnaire item: {key!r}")


def response_label(value: int, lang: str = "en") -> str:
    """Return the text shown for an answer value, e.g. 4 -> "Not at all"."""
    for v, text in RESPONSE_OPTIONS:
        if v == value:
            return text[lang]
    raise ValueError(f"Not a valid answer value: {value!r}")


def validate_responses(responses: dict[str, int]) -> None:
    """Check a completed questionnaire and raise ValueError if anything is wrong.

    Every item must be answered exactly once with a whole number from
    ITEM_MIN to ITEM_MAX, and no unknown items may be present.
    """
    missing = [k for k in ITEM_KEYS if k not in responses]
    extra = [k for k in responses if k not in ITEM_KEYS]
    if missing:
        raise ValueError(f"Unanswered items: {missing}")
    if extra:
        raise ValueError(f"Unknown items: {extra}")
    for key, value in responses.items():
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"Answer to {key!r} must be a whole number, got {value!r}")
        if not ITEM_MIN <= value <= ITEM_MAX:
            raise ValueError(f"Answer to {key!r} must be {ITEM_MIN}–{ITEM_MAX}, got {value}")


def score(responses: dict[str, int]) -> int:
    """Add up the 12 answers into a total from 0 to 48 (higher = better function).

    Raises ValueError if the questionnaire is incomplete or has invalid answers.
    """
    validate_responses(responses)
    return sum(responses[k] for k in ITEM_KEYS)
