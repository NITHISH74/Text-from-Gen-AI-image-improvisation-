"""Scoring helpers for Creative QA reports."""

from __future__ import annotations

from tagan.core.visual_quality import VisualQualityResult
from tagan.core.validator import ValidationResult
from tagan.schemas.report_schema import ExtractedText, Issue, ReportStatus, Scores


def _clamp_score(value: float) -> int:
    return max(0, min(100, int(round(value))))


def _issue_penalty(issues: list[Issue], issue_type: str, penalty: int) -> int:
    return sum(penalty for issue in issues if issue["type"] == issue_type)


def calculate_scores(
    *,
    extracted_text: list[ExtractedText],
    average_confidence: float,
    validation: ValidationResult,
    visual_quality: VisualQualityResult,
) -> Scores:
    """Calculate normalized Phase 1 scores."""

    spelling_penalty = _issue_penalty(validation.issues, "spelling_mistake", 8)
    missing_penalty = _issue_penalty(validation.issues, "missing_expected_text", 18)
    irrelevant_penalty = _issue_penalty(validation.issues, "irrelevant_text", 12)
    rules_penalty = _issue_penalty(validation.issues, "content_rules_mismatch", 20)
    ocr_penalty = _issue_penalty(validation.issues, "ocr_unavailable", 35)

    text_accuracy = _clamp_score(
        100 * validation.expected_text_found_ratio
        - spelling_penalty
        - missing_penalty
        - irrelevant_penalty
        - ocr_penalty
    )

    prompt_alignment = _clamp_score(
        100 * validation.expected_text_found_ratio
        - (validation.irrelevant_text_ratio * 35)
        - rules_penalty
        - missing_penalty
    )

    if extracted_text:
        readability_base = average_confidence * 100
    elif validation.expected_text:
        readability_base = 25
    else:
        readability_base = 90
    readability = _clamp_score(
        readability_base
        - _issue_penalty(validation.issues, "unreadable_text", 25)
        - ocr_penalty
    )

    visual_quality_score = visual_quality.overall
    overall = _clamp_score((text_accuracy + prompt_alignment + readability + visual_quality_score) / 4)

    return {
        "text_accuracy": text_accuracy,
        "prompt_alignment": prompt_alignment,
        "readability": readability,
        "visual_quality": visual_quality_score,
        "overall": overall,
    }


def determine_status(scores: Scores, issues: list[Issue]) -> ReportStatus:
    """Convert scores and issue severity into pass/review/fail."""

    if any(issue["severity"] == "critical" for issue in issues):
        return "fail"
    if scores["overall"] < 50:
        return "fail"
    if scores["visual_quality"] < 50:
        return "fail"
    if scores["visual_quality"] < 75:
        return "review_required"
    if issues or scores["overall"] < 80:
        return "review_required"
    return "pass"
