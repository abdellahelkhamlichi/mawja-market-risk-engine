"""Paths and settings."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("MAWJA_HOME", Path(__file__).resolve().parents[2]))
RAW = Path(os.environ.get("MAWJA_DATA", ROOT / "data" / "raw"))
EVIDENCE = ROOT / "artifacts" / "evidence"


@lru_cache
def settings() -> dict:
    return yaml.safe_load((ROOT / "configs" / "mawja.yaml").read_text())


@lru_cache
def sources() -> dict:
    return yaml.safe_load((ROOT / "configs" / "sources.yaml").read_text())
