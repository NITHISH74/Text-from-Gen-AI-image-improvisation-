"""Text validation for optional content rules."""

from __future__ import annotations

from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
from tagan.policy.utils import best_similarity, compact_tokens, contains_phrase, normalize_compact, normalize_term, tokenize


class TextValidator(BaseValidator):
    """Validate required names, forbidden terms, and allowed secondary text."""

    priority = 10

    def validate(self, context: dict) -> ValidationResult:
        visible_text = context.get("visible_text", [])
        combined_text = context.get("combined_text", "")
        tokens = tokenize(combined_text)
        compact_text = normalize_compact(combined_text)
        issues: list[ValidationIssue] = []
        suggestions: list[ValidationSuggestion] = []
        suppressed_secondary: set[str] = set()

        required_terms = self.rules.normalized_required_terms
        if self.rules.required_name and not any(contains_phrase(combined_text, term) for term in required_terms):
            candidates = list(tokens) + visible_text + ([combined_text] if combined_text else [])
            best_token, score = best_similarity(self.rules.required_name, candidates)
            if best_token and score >= 0.72:
                issues.append(
                    ValidationIssue(
                        type="required_name_spelling",
                        severity="high",
                        message="Required name appears misspelled.",
                        evidence={
                            "expected_name": self.rules.required_name,
                            "detected_term": best_token,
                            "detected_text": best_token,
                            "similarity": round(score, 4),
                        },
                    )
                )
                suppressed_secondary.add(normalize_compact(best_token))
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="required_name_spelling",
                        message=f"Use the approved required name spelling '{self.rules.required_name}'.",
                    )
                )
            else:
                evidence = {"required_name": self.rules.required_name, "detected_text": visible_text}
                if best_token:
                    evidence["detected_text"] = best_token
                    evidence["similarity"] = round(score, 4)
                    suppressed_secondary.add(normalize_compact(best_token))
                issues.append(
                    ValidationIssue(
                        type="required_name_missing",
                        severity="medium",
                        message="Approved required name was not found in detected text.",
                        evidence=evidence,
                    )
                )
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="required_name_missing",
                        message="Add the approved required name or update the rules if this asset intentionally omits it.",
                    )
                )

        visible_compact = {text: normalize_compact(text) for text in visible_text}
        compact_candidates = compact_tokens(combined_text)
        for term in self.rules.forbidden_terms:
            compact_term = normalize_compact(term)
            if not compact_term:
                continue
            matched_text = next(
                (text for text, compact in visible_compact.items() if compact_term and compact_term in compact),
                term,
            )
            fuzzy_match = False
            if term in self.rules.fuzzy_forbidden_terms:
                _, fuzzy_score = best_similarity(compact_term, compact_candidates)
                fuzzy_match = fuzzy_score >= 0.90
            if compact_term in compact_text or fuzzy_match:
                issues.append(
                    ValidationIssue(
                        type="forbidden_term",
                        severity="critical",
                        message=f"Forbidden term detected: '{term}'.",
                        evidence={"forbidden_term": term, "detected_text": matched_text},
                    )
                )
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="forbidden_term",
                        message=f"Remove forbidden term '{term}' from the creative.",
                    )
                )
                suppressed_secondary.add(normalize_compact(matched_text))

        allowed_secondary = self.rules.optional_secondary_copy
        if allowed_secondary and visible_text:
            allowed_text = set(required_terms)
            allowed_text.update(normalize_term(item) for item in self.rules.required_disclaimers)
            allowed_text.update(normalize_term(item) for item in allowed_secondary)
            for text in visible_text:
                normalized_text = normalize_term(text)
                compact = normalize_compact(text)
                if not normalized_text:
                    continue
                if compact in suppressed_secondary:
                    continue
                if any(contains_phrase(text, allowed) or contains_phrase(allowed, text) for allowed in allowed_text):
                    continue
                _, required_term_similarity = best_similarity(text, required_terms)
                if required_term_similarity >= 0.72:
                    continue
                if any(char.isdigit() for char in normalized_text):
                    continue
                issues.append(
                    ValidationIssue(
                        type="secondary_text_not_allowed",
                        severity="medium",
                        message="Detected secondary text is outside the allowed message list.",
                        evidence={"detected_text": text, "allowed_secondary_copy": allowed_secondary},
                    )
                )
                suggestions.append(
                    ValidationSuggestion(
                        issue_type="secondary_text_not_allowed",
                        message=f"Confirm whether '{text}' is approved secondary copy.",
                    )
                )

        return ValidationResult(issues=issues, suggestions=suggestions)
