"""Content policy/rules validation orchestrator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tagan.policy.base import (
    BaseValidator,
    ValidationIssue,
    ValidationResult,
    ValidationSuggestion,
    score_from_issues,
    status_from_score_and_issues,
)
from tagan.policy.color_validator import ColorValidator
from tagan.policy.disclaimer_validator import DisclaimerValidator
from tagan.policy.offer_validator import OfferValidator
from tagan.policy.report_builder import ReportBuilder
from tagan.policy.rules import ContentRules, load_content_rules
from tagan.policy.text_validator import TextValidator
from tagan.policy.utils import normalize_term
from tagan.policy.utils import normalize_compact
from tagan.schemas.report_schema import ExtractedText


class PolicyValidator:
    """Validate visual assets against optional content rules."""

    def __init__(self, rules: ContentRules) -> None:
        self.rules = rules
        self.validators: list[BaseValidator] = sorted(
            [
                TextValidator(rules),
                DisclaimerValidator(rules),
                OfferValidator(rules),
                ColorValidator(rules),
            ],
            key=lambda validator: validator.priority,
        )

    @classmethod
    def from_path(cls, rules_path: str) -> "PolicyValidator":
        return cls(load_content_rules(rules_path))

    def validate(
        self,
        *,
        image_path: str,
        prompt: str,
        extracted_text: list[ExtractedText],
    ) -> dict[str, Any]:
        visible_text = [entry["text"] for entry in extracted_text]
        combined_text = " ".join(visible_text)
        context = {
            "image_path": str(Path(image_path).expanduser().resolve()),
            "prompt": prompt,
            "extracted_text": extracted_text,
            "visible_text": visible_text,
            "combined_text": combined_text,
            "normalized_text": normalize_term(combined_text),
        }

        issues: list[ValidationIssue] = []
        suggestions: list[ValidationSuggestion] = []
        for validator in self.validators:
            result = validator.run(context)
            issues.extend(result.issues)
            suggestions.extend(result.suggestions)
            if any(issue.severity == "critical" for issue in result.issues):
                break

        issues = _dedupe_issues(issues)
        suggestions = _dedupe_suggestions(suggestions)
        score = score_from_issues(issues)
        status = status_from_score_and_issues(score, issues)

        result = ValidationResult(
            issues=issues,
            suggestions=suggestions,
            score=score,
            status=status,
        )
        return ReportBuilder.build_policy_validation(self.rules, result)

def _dedupe_issues(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    issues = _suppress_lower_priority_secondary_issues(issues)
    seen: set[tuple[str, str, str]] = set()
    deduped: list[ValidationIssue] = []
    for issue in sorted(issues, key=lambda item: _issue_priority(item.type)):
        key = (issue.type, issue.severity, issue.message)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(issue)
    return deduped


def _issue_priority(issue_type: str) -> int:
    priorities = {
        "forbidden_term": 0,
        "required_name_spelling": 1,
        "required_name_missing": 2,
        "required_disclaimer_missing": 3,
        "disclaimer_placement_invalid": 4,
        "disclaimer_legibility_issue": 5,
        "offer_price_missing_or_invalid": 6,
        "offer_date_missing_or_invalid": 7,
        "offer_date_not_future": 8,
        "color_palette_mismatch": 9,
        "secondary_text_not_allowed": 20,
    }
    return priorities.get(issue_type, 50)


def _suppress_lower_priority_secondary_issues(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    higher_priority_types = {
        "forbidden_term",
        "required_name_spelling",
        "required_name_missing",
        "required_disclaimer_missing",
        "disclaimer_placement_invalid",
        "disclaimer_legibility_issue",
    }
    suppressed_texts = {
        normalize_compact(str(issue.evidence.get("detected_text", "")))
        for issue in issues
        if issue.type in higher_priority_types and issue.evidence.get("detected_text")
    }
    if not suppressed_texts:
        return issues
    filtered: list[ValidationIssue] = []
    for issue in issues:
        if issue.type == "secondary_text_not_allowed":
            detected = normalize_compact(str(issue.evidence.get("detected_text", "")))
            if detected and detected in suppressed_texts:
                continue
        filtered.append(issue)
    return filtered


def _dedupe_suggestions(suggestions: list[ValidationSuggestion]) -> list[ValidationSuggestion]:
    seen: set[tuple[str, str]] = set()
    deduped: list[ValidationSuggestion] = []
    for suggestion in suggestions:
        key = (suggestion.issue_type, suggestion.message)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(suggestion)
    return deduped
