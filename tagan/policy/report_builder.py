"""Report construction helpers for Phase 2."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from tagan.policy.base import ValidationIssue, ValidationResult, ValidationSuggestion
from tagan.policy.rules import ContentRules


class ReportBuilder:
    """Build and attach optional content-rules report sections."""

    @staticmethod
    def build_policy_validation(rules: ContentRules, result: ValidationResult) -> dict[str, Any]:
        return {
            "required_name": rules.required_name,
            "rules_compliance_score": result.score,
            "issues": [_issue_to_dict(issue) for issue in result.issues],
            "suggestions": [_suggestion_to_dict(suggestion) for suggestion in result.suggestions],
            "status": result.status,
        }

    @staticmethod
    def attach_policy_validation(report: dict[str, Any], policy_validation: dict[str, Any]) -> dict[str, Any]:
        merged = deepcopy(report)
        merged["policy_validation"] = policy_validation
        return merged


def _issue_to_dict(issue: ValidationIssue) -> dict[str, Any]:
    return {
        "type": issue.type,
        "severity": issue.severity,
        "message": issue.message,
        "evidence": issue.evidence,
    }


def _suggestion_to_dict(suggestion: ValidationSuggestion) -> dict[str, Any]:
    return {
        "issue_type": suggestion.issue_type,
        "message": suggestion.message,
    }
