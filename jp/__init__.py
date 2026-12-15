"""Job Partner Kit — Agent-native, Character-First job-search automation framework."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERSONA_EXAMPLE_DIR = ROOT / "persona.example"
STATE_DIR = ROOT / "state"
DASHBOARD_DIR = ROOT / "dashboard"
DB_PATH = STATE_DIR / "jp.db"
LOCK_PATH = STATE_DIR / "lock.json"


def resolve_persona_dir() -> Path:
    """Use user's local persona/ when present, falling back to persona.example/."""
    local_dir = ROOT / "persona"
    if (local_dir / "character.json").exists():
        return local_dir
    return PERSONA_EXAMPLE_DIR
