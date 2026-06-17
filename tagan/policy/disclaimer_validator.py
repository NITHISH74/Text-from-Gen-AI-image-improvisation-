"""Required disclaimer validation."""

from __future__ import annotations

from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
from tagan.policy.rules import DisclaimerRule
from tagan.policy.utils import best_similarity, contains_phrase, normalize_term


class DisclaimerValidator(BaseValidator):
    """Check required disclaimer phrases."""

    priority = 20

    def validate(self, context: dict) -> ValidationResult:
        extracted_text = context.get("extracted_text", [])
        issues: list[ValidationIssue] = []
        suggestions: list[ValidationSuggestion] = []

        for rule in self.rules.disclaimer_rules:
            match = _find_disclaimer_match(rule, extracted_text)
            if match is None:
                if not rule.required:
                    continue
                near_text, near_score = best_similarity(rule.text, [entry["text"] for entry in extracted_text])
                evidence = {"required_disclaimer": rule.text}
                if near_text and near_score >= 0.72:
                    evidence["detected_text"] = near_text
                    evidence["similarity"] = round(near_score, 4)
                issues.append(
                    ValidationIssue(
                        type="required_disclaimer_missing",
                        severity="high",
                        message=f"Required disclaimer is missing: '{rule.text}'.",
                        evidence=evidence,
                    )
                )
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="required_disclaimer_missing",
                        message=f"Add the required disclaimer '{rule.text}'.",
                    )
                )
                continue

            region = _region_for_match(match)
            if rule.allowed_regions and region not in set(rule.allowed_regions):
                issues.append(
                    ValidationIssue(
                        type="disclaimer_placement_invalid",
                        severity="high",
                        message="Required disclaimer is present but outside allowed placement regions.",
                        evidence={
                            "disclaimer": rule.text,
                            "detected_text": match["text"],
                            "detected_region": region,
                            "allowed_regions": list(rule.allowed_regions),
                        },
                    )
                )
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="disclaimer_placement_invalid",
                        message=f"Move disclaimer '{rule.text}' to an allowed region.",
                    )
                )

            height_ratio = _height_ratio(match)
            confidence = float(match.get("confidence", 0.0))
            if confidence < rule.min_confidence or height_ratio < rule.min_text_height_ratio:
                issues.append(
                    ValidationIssue(
                        type="disclaimer_legibility_issue",
                        severity="medium",
                        message="Required disclaimer is present but may be too small or unreadable.",
                        evidence={
                            "disclaimer": rule.text,
                            "detected_text": match["text"],
                            "confidence": round(confidence, 4),
                            "min_confidence": rule.min_confidence,
                            "text_height_ratio": round(height_ratio, 4),
                            "min_text_height_ratio": rule.min_text_height_ratio,
                        },
                    )
                )
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="disclaimer_legibility_issue",
                        message="Increase disclaimer size and ensure OCR confidence meets the configured requirements.",
                    )
                )

        return ValidationResult(issues=issues, suggestions=suggestions)


def _find_disclaimer_match(rule: DisclaimerRule, extracted_text: list[dict]) -> dict | None:
    for entry in extracted_text:
        text = str(entry.get("text", ""))
        if contains_phrase(text, rule.text) or normalize_term(text) == normalize_term(rule.text):
            return entry
    return None


def _height_ratio(entry: dict) -> float:
    bbox = entry.get("bbox") or []
    if not bbox:
        return 0.0
    ys = [point[1] for point in bbox if len(point) >= 2]
    image_height = entry.get("image_height") or entry.get("height") or 1.0
    return (max(ys) - min(ys)) / image_height if ys else 0.0


def _center(entry: dict) -> tuple[float, float]:
    bbox = entry.get("bbox") or []
    if not bbox:
        return 0.5, 0.5
    xs = [point[0] for point in bbox if len(point) >= 2]
    ys = [point[1] for point in bbox if len(point) >= 2]
    image_width = entry.get("image_width") or entry.get("width") or 1.0
    image_height = entry.get("image_height") or entry.get("height") or 1.0
    return ((min(xs) + max(xs)) / 2 / image_width, (min(ys) + max(ys)) / 2 / image_height)


def _region_for_match(entry: dict) -> str:
    x_center, y_center = _center(entry)
    if y_center >= 0.82 and x_center >= 0.62:
        return "bottom_right"
    if y_center >= 0.82:
        return "footer"
    if y_center >= 0.66:
        return "lower_third"
    if y_center <= 0.33:
        return "header"
    return "middle"
