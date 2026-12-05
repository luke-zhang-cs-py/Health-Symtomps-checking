"""Load the project settings from config/settings.yaml.

Every tunable number lives in that YAML file, so code should call
load_settings() instead of hard-coding values.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SETTINGS_PATH = REPO_ROOT / "config" / "settings.yaml"


@lru_cache(maxsize=8)
def _load(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_settings(path: str | Path | None = None) -> dict[str, Any]:
    """Read the settings file and return it as a nested dictionary.

    With no argument it reads config/settings.yaml at the repo root. The
    result is cached, so treat it as read-only: copy it (copy.deepcopy)
    before changing values for an experiment.
    """
    return _load(str(path or DEFAULT_SETTINGS_PATH))
