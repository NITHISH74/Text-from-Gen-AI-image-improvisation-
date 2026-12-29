"""Shared text utilities for deterministic auto-fix planning."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from tagan.core.validator import extract_expected_text, normalize_text


PROMPT_COPY_HINTS = (
    "sale",
    "off",
    "ends",
    "limited",
    "webinar",
    "event",
    "launch",
    "register",
    "free",
    "buy",
    "save",
)


def infer_prompt_copy(prompt: str) -> list[str]:
    """Infer the visible copy Phase 4 should preserve or restore."""

    expected = extract_expected_text(prompt)
    if expected:
        return _dedupe(expected)

    quoted = re.findall(r"[\"']([^\"']{2,120})[\"']", prompt)
    if quoted:
        return _dedupe(quoted)

    cleaned = " ".join(prompt.replace("\n", " ").split()).strip(" .,:;")
    lower = cleaned.lower()
    if 2 <= len(cleaned) <= 90 and any(hint in lower for hint in PROMPT_COPY_HINTS):
        return [cleaned]
    return []


def best_text_match(text: str, candidates: list[str]) -> tuple[str | None, float]:
    """Return the candidate closest to text after TAGAN text normalization."""

    normalized = normalize_text(text)
    best: tuple[str | None, float] = (None, 0.0)
    for candidate in candidates:
        candidate_normalized = normalize_text(candidate)
        if not normalized and not candidate_normalized:
            score = 1.0
        elif not normalized or not candidate_normalized:
            score = 0.0
        elif normalized in candidate_normalized or candidate_normalized in normalized:
            score = 1.0
        else:
            score = SequenceMatcher(None, normalized, candidate_normalized).ratio()
        if score > best[1]:
            best = (candidate, score)
    return best


def text_present(text: str, visible_text: list[str], *, threshold: float = 0.82) -> bool:
    """Check whether visible OCR text already contains text."""

    _, score = best_text_match(text, visible_text + ([" ".join(visible_text)] if len(visible_text) > 1 else []))
    return score >= threshold


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for value in values:
        key = normalize_text(value)
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(value.strip())
    return deduped

def copy_key(text: str) -> str:
    """Fold whitespace and case without losing accents, currency or digits."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())
