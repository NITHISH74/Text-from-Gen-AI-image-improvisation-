"""Fallback routing contract for future VLM analysis."""

from __future__ import annotations

from dataclasses import dataclass

from tagan.core.visual_quality import VisualQualityResult
from tagan.schemas.report_schema import ExtractedText, Issue, Suggestion


@dataclass(frozen=True)
class FallbackDecision:
    """Phase 1 placeholder decision for Phase 2 VLM routing."""

    recommended: bool
    reasons: list[str]
    interface: str = "vlm_fallback_pending_phase_2"


def should_route_to_vlm(
    *,
    extracted_text: list[ExtractedText],
    low_confidence: bool,
    issues: list[Issue],
    visual_quality: VisualQualityResult,
) -> FallbackDecision:
    """Decide whether a creative should be sent to the future VLM fallback."""

    reasons: list[str] = []
    if low_confidence:
        reasons.append("OCR confidence is low or no text was extracted.")
    if any(issue["type"] in {"unreadable_text", "ocr_unavailable"} for issue in issues):
        reasons.append("Text readability or OCR availability issue was detected.")
    if any(issue["type"] == "visual_quality_issue" for issue in issues):
        reasons.append("Visual quality issue may affect text QA.")
    if any(entry["confidence"] < 0.4 for entry in extracted_text):
        reasons.append("OCR returned corrupted or very low-confidence text.")
    if visual_quality.overall < 65:
        reasons.append("Visual quality score is below fallback threshold.")

    return FallbackDecision(recommended=bool(reasons), reasons=reasons)


def fallback_suggestion(decision: FallbackDecision) -> Suggestion | None:
    """Create a report suggestion for a fallback decision."""

    if not decision.recommended:
        return None
    return {
        "issue_type": "unreadable_text",
        "message": (
            "Route this creative to the VLM fallback interface "
            f"({decision.interface}) before final approval."
        ),
    }

