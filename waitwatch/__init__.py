"""WaitWatch NI core logic. All data handled here is synthetic.

Modules:
    config         load config/settings.yaml
    questionnaire  the placeholder 12-item questionnaire and its scoring
    flagging       deterministic, rule-based flagging (no ML, no LLM)
    synthetic      seeded synthetic patient generator
    simulation     two-year forward simulation, check-ins ON vs OFF
"""
