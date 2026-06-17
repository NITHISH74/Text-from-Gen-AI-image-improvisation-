"""Typed structures for TAGAN Phase 3 VLM analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypedDict


class TextRegion(TypedDict):
    """Text found by the VLM layer."""

    content: str
    position: str
    confidence: float


class LayoutSummary(TypedDict):
    """Spatial organization summary."""

    title_position: str
    text_density: float
    visual_balance: float
    disclaimer_placement: str
    logo_placement: str


class ImageUnderstanding(TypedDict):
    """Structured VLM image-understanding output."""

    caption: str
    objects: list[str]
    scene: str
    text_regions: list[TextRegion]
    layout: LayoutSummary


class VLMIssue(TypedDict):
    """VLM validation issue."""

    type: str
    severity: Literal["low", "medium", "high", "critical"]
    message: str
    evidence: dict[str, Any]


class VLMSuggestion(TypedDict):
    """VLM suggestion."""

    issue_type: str
    message: str


class VLMAnalysis(TypedDict):
    """Top-level Phase 3 VLM analysis block."""

    caption: str
    objects: list[str]
    scene: str
    text_regions: list[TextRegion]
    layout: LayoutSummary
    prompt_alignment_score: int
    object_validation_score: int
    layout_score: int
    scene_alignment_score: int
    issues: list[VLMIssue]
    suggestions: list[VLMSuggestion]
    adapter: str
    fallback_used: bool


@dataclass(frozen=True)
class ValidationScore:
    """Reusable VLM validation score object."""

    score: int
    issues: list[VLMIssue] = field(default_factory=list)
    suggestions: list[VLMSuggestion] = field(default_factory=list)


def empty_layout() -> LayoutSummary:
    return {
        "title_position": "unknown",
        "text_density": 0.0,
        "visual_balance": 0.5,
        "disclaimer_placement": "unknown",
        "logo_placement": "unknown",
    }


def empty_understanding() -> ImageUnderstanding:
    return {
        "caption": "",
        "objects": [],
        "scene": "",
        "text_regions": [],
        "layout": empty_layout(),
    }

