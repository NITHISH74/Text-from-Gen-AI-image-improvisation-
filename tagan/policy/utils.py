"""Utility functions for content-rules validation."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Iterable


COLOR_NAMES = {
    "black": "#000000",
    "blue": "#0000ff",
    "green": "#008000",
    "orange": "#ffa500",
    "purple": "#800080",
    "red": "#ff0000",
    "white": "#ffffff",
    "yellow": "#ffff00",
}


def normalize_term(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9$%./-]+", " ", value.lower())
    cleaned = re.sub(r"\bs(?=\d)", "$", cleaned)
    cleaned = re.sub(r"(?<=\d)o(?=\d)", "0", cleaned)
    cleaned = re.sub(r"(?<=\d)i(?=\d)", "1", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_compact(value: str) -> str:
    """Normalize for joined, spaced, or hyphenated term matching."""

    return re.sub(r"[^a-z0-9]+", "", normalize_term(value))


def tokenize(value: str) -> set[str]:
    return {token for token in re.split(r"[^a-z0-9$%./-]+", normalize_term(value)) if token}


def compact_tokens(value: str) -> set[str]:
    tokens = tokenize(value)
    compacted = {normalize_compact(token) for token in tokens}
    compacted.add(normalize_compact(value))
    return {token for token in compacted if token}


def contains_phrase(haystack: str, phrase: str) -> bool:
    normalized_haystack = f" {normalize_term(haystack)} "
    normalized_phrase = f" {normalize_term(phrase)} "
    return normalized_phrase in normalized_haystack


def best_similarity(term: str, candidates: Iterable[str]) -> tuple[str | None, float]:
    best_term: str | None = None
    best_score = 0.0
    normalized = normalize_term(term)
    for candidate in candidates:
        candidate_normalized = normalize_term(candidate)
        if not candidate_normalized:
            continue
        score = SequenceMatcher(None, normalized, candidate_normalized).ratio()
        if score > best_score:
            best_term = candidate
            best_score = score
    return best_term, best_score


def parse_color(value: str) -> tuple[int, int, int] | None:
    color = COLOR_NAMES.get(value.lower(), value)
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return None
    return (
        int(color[1:3], 16),
        int(color[3:5], 16),
        int(color[5:7], 16),
    )


def color_distance(left: tuple[int, int, int], right: tuple[int, int, int]) -> float:
    return sum((left[index] - right[index]) ** 2 for index in range(3)) ** 0.5
