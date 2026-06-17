"""Typed report structures used by TAGAN Phase 1."""

from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict


IssueSeverity = Literal["low", "medium", "high", "critical"]
IssueType = Literal[
    "spelling_mistake",
    "irrelevant_text",
    "missing_expected_text",
    "unreadable_text",
    "content_rules_mismatch",
    "ocr_unavailable",
    "visual_quality_issue",
]
ReportStatus = Literal["pass", "review_required", "fail"]


class ExtractedText(TypedDict):
    """One OCR text observation."""

    text: str
    confidence: float
    bbox: list[list[float]]


class Issue(TypedDict):
    """A detected creative QA issue."""

    type: IssueType
    severity: IssueSeverity
    message: str
    evidence: dict[str, Any]


class Suggestion(TypedDict):
    """A remediation hint for a detected issue."""

    issue_type: IssueType
    message: str


class Scores(TypedDict):
    """Normalized report scores from 0 to 100."""

    text_accuracy: int
    prompt_alignment: int
    readability: int
    visual_quality: int
    overall: int


class RuntimeMetadata(TypedDict):
    """Runtime backend metadata for TAGAN API reports."""

    requested_mode: str
    selected_mode: str
    vlm_enabled: bool
    adapter: str
    fallback_reason: str


class CreativeReport(TypedDict):
    """Top-level Creative QA report returned by analyze_creative."""

    image_path: str
    prompt: str
    extracted_text: list[ExtractedText]
    issues: list[Issue]
    suggestions: list[Suggestion]
    scores: Scores
    status: ReportStatus
    policy_validation: NotRequired[dict[str, Any]]
    runtime: NotRequired[RuntimeMetadata]


def empty_report(image_path: str, prompt: str) -> CreativeReport:
    """Create a report shell that matches the public API contract."""

    return {
        "image_path": image_path,
        "prompt": prompt,
        "extracted_text": [],
        "issues": [],
        "suggestions": [],
        "scores": {
            "text_accuracy": 0,
            "prompt_alignment": 0,
            "readability": 0,
            "visual_quality": 0,
            "overall": 0,
        },
        "status": "review_required",
    }
