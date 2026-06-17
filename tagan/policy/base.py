"""Base validation primitives for TAGAN Phase 2."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from tagan.schemas.report_schema import IssueSeverity, ReportStatus


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class ValidationIssue:
    """A content-rules validation issue."""

    type: str
    severity: IssueSeverity
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ValidationSuggestion:
    """A content-rules validation suggestion."""

    issue_type: str
    message: str


@dataclass
class ValidationResult:
    """Standardized validator result object."""

    issues: list[ValidationIssue] = field(default_factory=list)
    suggestions: list[ValidationSuggestion] = field(default_factory=list)
    score: int = 100
    status: ReportStatus = "pass"

    def extend(self, other: "ValidationResult") -> None:
        self.issues.extend(other.issues)
        self.suggestions.extend(other.suggestions)
        self.score = min(self.score, other.score)
        self.status = _worst_status(self.status, other.status)


def _worst_status(left: ReportStatus, right: ReportStatus) -> ReportStatus:
    order = {"pass": 0, "review_required": 1, "fail": 2}
    return left if order[left] >= order[right] else right


def score_from_issues(issues: list[ValidationIssue]) -> int:
    """Calculate a compliance score from issue severity."""

    penalties = {"critical": 45, "high": 25, "medium": 12, "low": 5}
    score = 100 - sum(penalties[issue.severity] for issue in issues)
    return max(0, min(100, score))


def status_from_score_and_issues(score: int, issues: list[ValidationIssue]) -> ReportStatus:
    """Map score and severity to pass/review/fail."""

    if any(issue.severity == "critical" for issue in issues):
        return "fail"
    if score < 50:
        return "fail"
    if issues or score < 80:
        return "review_required"
    return "pass"


class BaseValidator(ABC):
    """Abstract base class for single-purpose content-rules validators."""

    priority: int = 50

    def __init__(self, rules: Any) -> None:
        self.rules = rules
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    def run(self, context: dict[str, Any]) -> ValidationResult:
        """Run validation with consistent error handling."""

        try:
            result = self.validate(context)
        except Exception as exc:  # Defensive boundary for production QA.
            self.logger.exception("Validator failed: %s", self.__class__.__name__)
            issue = ValidationIssue(
                type="validator_error",
                severity="critical",
                message=f"{self.__class__.__name__} failed during content-rules validation.",
                evidence={"error": str(exc)},
            )
            result = ValidationResult(issues=[issue])

        result.score = score_from_issues(result.issues)
        result.status = status_from_score_and_issues(result.score, result.issues)
        return result

    @abstractmethod
    def validate(self, context: dict[str, Any]) -> ValidationResult:
        """Validate one aspect of the configured content rules."""
