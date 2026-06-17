"""Shared helper functions for Phase 4 auto-fix modules."""

from __future__ import annotations

from typing import Any

from tagan.auto_fix.schemas import PlannedFix


def source_text_from_fix(fix: PlannedFix | dict[str, Any]) -> str:
    """Extract the original visible text associated with a fix."""

    evidence = dict(fix.get("evidence") or {})
    value = evidence.get("detected_text") or evidence.get("text") or ""
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value)


def first_disclaimer(content_rules: dict[str, Any] | None) -> str:
    """Return the first configured disclaimer text from flexible rules JSON."""

    values = (content_rules or {}).get("required_disclaimers") or (content_rules or {}).get("required_text") or []
    if isinstance(values, str):
        return values.strip()
    if isinstance(values, list) and values:
        first = values[0]
        if isinstance(first, dict):
            return str(first.get("text") or "").strip()
        return str(first).strip()
    return ""
