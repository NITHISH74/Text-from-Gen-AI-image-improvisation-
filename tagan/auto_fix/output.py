"""Output generation for TAGAN Phase 4."""

from __future__ import annotations

from typing import Any

from tagan.auto_fix.schemas import AppliedFix, AutoFixResult


class OutputGenerator:
    """Build the public Auto-Fix result contract."""

    def build(
        self,
        *,
        original_report: dict[str, Any],
        fixed_report: dict[str, Any],
        issues_found: list[dict[str, Any]],
        fixes_applied: list[AppliedFix],
        confidence: float,
        fixed_image: str,
        unified_report: dict[str, Any],
    ) -> AutoFixResult:
        original_score = _score(original_report)
        fixed_score = _score(fixed_report)
        return {
            "original_score": original_score,
            "fixed_score": fixed_score,
            "issues_found": issues_found,
            "fixes_applied": fixes_applied,
            "confidence": round(confidence, 4),
            "fixed_image": fixed_image,
            "report": {
                **unified_report,
                "final_validation": fixed_report,
                "phase_4_report": {
                    "fixes_applied": fixes_applied,
                    "issue_resolution_rate": _issue_resolution_rate(original_report, fixed_report),
                    "confidence": round(confidence, 4),
                },
            },
        }


def _score(report: dict[str, Any]) -> int:
    scores = report.get("scores") or {}
    try:
        base = int(scores.get("overall", 0))
    except (TypeError, ValueError):
        base = 0
    policy = report.get("policy_validation")
    if isinstance(policy, dict):
        try:
            rules_score = int(policy.get("rules_compliance_score", base))
        except (TypeError, ValueError):
            rules_score = base
        return round((base + rules_score) / 2)
    return base

def _issue_resolution_rate(original_report: dict[str, Any], fixed_report: dict[str, Any]) -> float:
    original_count = _issue_count(original_report)
    if original_count == 0:
        return 1.0
    resolved = max(0, original_count - _issue_count(fixed_report))
    return round(resolved / original_count, 4)


def _issue_count(report: dict[str, Any]) -> int:
    count = len(report.get("issues") or [])
    policy = report.get("policy_validation")
    if isinstance(policy, dict):
        count += len(policy.get("issues") or [])
    return count
