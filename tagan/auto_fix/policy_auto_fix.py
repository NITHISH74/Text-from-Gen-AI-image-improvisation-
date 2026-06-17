"""Content policy/rules auto-fix helpers for TAGAN Phase 4."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from tagan.auto_fix.helpers import first_disclaimer, source_text_from_fix
from tagan.auto_fix.schemas import PlannedFix


MONTHS = {
    "jan": "01",
    "january": "01",
    "feb": "02",
    "february": "02",
    "mar": "03",
    "march": "03",
    "apr": "04",
    "april": "04",
    "may": "05",
    "jun": "06",
    "june": "06",
    "jul": "07",
    "july": "07",
    "aug": "08",
    "august": "08",
    "sep": "09",
    "september": "09",
    "oct": "10",
    "october": "10",
    "nov": "11",
    "november": "11",
    "dec": "12",
    "december": "12",
}


class PolicyAutoFix:
    """Correct prohibited terms, invalid offer dates, and missing required text."""

    def normalize(self, fixes: list[PlannedFix], content_rules: dict[str, Any] | None = None) -> list[PlannedFix]:
        normalized: list[PlannedFix] = []
        for fix in fixes:
            copy = dict(fix)
            issue_type = copy["issue_type"]
            replacement = str(copy.get("replacement_text", "")).strip()
            if issue_type == "forbidden_term" and not replacement:
                replacement = str((content_rules or {}).get("required_name") or "").strip()
            if issue_type in {"required_disclaimer_missing", "disclaimer_placement_invalid"} and not replacement:
                replacement = first_disclaimer(content_rules)
            if issue_type in {"offer_date_missing_or_invalid", "offer_date_not_future"}:
                replacement = _normalize_date(replacement or source_text_from_fix(copy)) or replacement
            if replacement:
                copy["replacement_text"] = replacement
            normalized.append(copy)  # type: ignore[arg-type]
        return normalized

def _normalize_date(value: str) -> str:
    current_year = date.today().year
    match = re.search(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:,\s*(\d{4}))?\b", value)
    if not match:
        return value
    month = MONTHS.get(match.group(1).lower())
    if not month:
        return value
    day = int(match.group(2))
    year = int(match.group(3) or current_year)
    return f"{month}/{day:02d}/{year}"
