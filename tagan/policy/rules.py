"""Content rule loading and normalization."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tagan.policy.utils import normalize_term, parse_color


@dataclass(frozen=True)
class OfferRules:
    """Rules for offer, price, and date validation."""

    required_fields: set[str] = field(default_factory=set)
    allowed_formats: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DateRules:
    """Date validation rules."""

    format: str | None = None
    future_only: bool = False


@dataclass(frozen=True)
class DisclaimerRule:
    """Rules for one required or optional disclaimer."""

    text: str
    required: bool = True
    allowed_regions: tuple[str, ...] = ()
    min_confidence: float = 0.0
    min_text_height_ratio: float = 0.0


@dataclass(frozen=True)
class ContentRules:
    """Normalized optional content rules used by Phase 2 validators."""

    required_name: str = ""
    allowed_required_terms: set[str] = field(default_factory=set)
    forbidden_terms: set[str] = field(default_factory=set)
    fuzzy_forbidden_terms: set[str] = field(default_factory=set)
    required_disclaimers: set[str] = field(default_factory=set)
    disclaimer_rules: tuple[DisclaimerRule, ...] = ()
    allowed_colors: set[str] = field(default_factory=set)
    allowed_color_rgb: tuple[tuple[int, int, int], ...] = ()
    color_mode: str = "tolerant"
    color_tolerance: float = 40.0
    max_non_allowed_color_ratio: float = 0.25
    neutral_colors_allowed: bool = True
    offer_rules: OfferRules = field(default_factory=OfferRules)
    date_rules: DateRules = field(default_factory=DateRules)
    optional_secondary_copy: list[str] = field(default_factory=list)

    @property
    def normalized_required_terms(self) -> set[str]:
        terms = {normalize_term(term) for term in self.allowed_required_terms}
        if self.required_name:
            terms.add(normalize_term(self.required_name))
        return {term for term in terms if term}


def _strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return []


def _set(value: Any) -> set[str]:
    return {item for item in _strings(value)}


def _forbidden_terms(value: Any) -> tuple[set[str], set[str]]:
    terms: set[str] = set()
    fuzzy_terms: set[str] = set()
    if value is None:
        return terms, fuzzy_terms
    values = value if isinstance(value, list) else [value]
    for item in values:
        if isinstance(item, dict):
            text = str(item.get("text") or "").strip()
            if not text:
                continue
            terms.add(text)
            if bool(item.get("fuzzy", False)):
                fuzzy_terms.add(text)
        elif str(item).strip():
            terms.add(str(item))
    return terms, fuzzy_terms


def _disclaimer_rules(value: Any) -> tuple[set[str], tuple[DisclaimerRule, ...]]:
    texts: set[str] = set()
    rules: list[DisclaimerRule] = []
    if value is None:
        return texts, tuple()
    values = value if isinstance(value, list) else [value]
    for item in values:
        if isinstance(item, dict):
            text = str(item.get("text") or "").strip()
            if not text:
                continue
            texts.add(text)
            allowed_regions = tuple(_strings(item.get("allowed_regions")))
            rules.append(
                DisclaimerRule(
                    text=text,
                    required=bool(item.get("required", True)),
                    allowed_regions=allowed_regions,
                    min_confidence=float(item.get("min_confidence", 0.0) or 0.0),
                    min_text_height_ratio=float(item.get("min_text_height_ratio", 0.0) or 0.0),
                )
            )
        elif str(item).strip():
            text = str(item)
            texts.add(text)
            rules.append(DisclaimerRule(text=text))
    return texts, tuple(rules)


def _number(value: Any, default: float) -> float:
    return default if value is None or value == "" else float(value)


def load_content_rules(path: str) -> ContentRules:
    """Load a Phase 2 content-rules JSON file."""

    rules_path = Path(path).expanduser().resolve()
    with rules_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    offer_data = data.get("offer_rules") or {}
    date_data = data.get("date_rules") or {}
    allowed_colors = _set(data.get("allowed_colors"))
    allowed_color_rgb = tuple(
        parsed for color in allowed_colors if (parsed := parse_color(color)) is not None
    )
    forbidden_terms, fuzzy_forbidden_terms = _forbidden_terms(
        data.get("forbidden_terms") or data.get("forbidden_text")
    )
    required_disclaimers, disclaimer_rules = _disclaimer_rules(
        data.get("required_disclaimers") or data.get("required_text")
    )
    color_mode = str(data.get("color_mode") or "tolerant").lower()
    default_tolerance = 12.0 if color_mode == "strict" else 40.0

    return ContentRules(
        required_name=str(data.get("required_name") or ""),
        allowed_required_terms=_set(data.get("allowed_required_terms") or data.get("allowed_terms")),
        forbidden_terms=forbidden_terms,
        fuzzy_forbidden_terms=fuzzy_forbidden_terms,
        required_disclaimers=required_disclaimers,
        disclaimer_rules=disclaimer_rules,
        allowed_colors=allowed_colors,
        allowed_color_rgb=allowed_color_rgb,
        color_mode=color_mode,
        color_tolerance=_number(data.get("color_tolerance"), default_tolerance),
        max_non_allowed_color_ratio=_number(data.get("max_non_allowed_color_ratio"), 0.25),
        neutral_colors_allowed=bool(data.get("neutral_colors_allowed", True)),
        offer_rules=OfferRules(
            required_fields={normalize_term(item) for item in _strings(offer_data.get("required_fields"))},
            allowed_formats=_strings(offer_data.get("allowed_formats")),
        ),
        date_rules=DateRules(
            format=str(date_data.get("format")) if date_data.get("format") else None,
            future_only=bool(date_data.get("future_only", False)),
        ),
        optional_secondary_copy=_strings(data.get("optional_secondary_copy")),
    )
