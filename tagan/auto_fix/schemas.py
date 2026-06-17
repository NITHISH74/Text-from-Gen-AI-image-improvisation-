"""Typed structures for TAGAN Phase 4."""

from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict


FixCategory = Literal[
    "Text Errors",
    "OCR Errors",
    "Prompt Misalignment",
    "Layout Issues",
    "Readability Issues",
    "Content Rules Issues",
    "Missing Disclaimer Issues",
]
FixAction = Literal["remove_text", "replace_text", "insert_text", "layout_adjust", "policy_correct"]


class PlannedFix(TypedDict):
    """One repair action created by the Auto-Fix Planner."""

    category: FixCategory
    action: FixAction
    issue_type: str
    severity: str
    source: str
    message: str
    target_text: NotRequired[str]
    replacement_text: NotRequired[str]
    bbox: NotRequired[list[list[float]]]
    confidence: float
    evidence: dict[str, Any]


class FixPlan(TypedDict):
    """Complete Phase 4 execution plan."""

    issues_found: list[dict[str, Any]]
    fixes: list[PlannedFix]
    target_text: list[str]
    confidence: float


class AppliedFix(TypedDict):
    """Repair operation applied to the output image."""

    action: str
    category: str
    source_text: str
    replacement_text: str
    bbox: list[list[float]]
    confidence: float
    artifact_risk: str


class AutoFixResult(TypedDict):
    """Public result returned by tagan.fix/TAGAN.fix."""

    original_score: int
    fixed_score: int
    issues_found: list[dict[str, Any]]
    fixes_applied: list[AppliedFix]
    confidence: float
    fixed_image: str
    report: dict[str, Any]
