"""Prompt/image alignment validation for Phase 3."""

from __future__ import annotations

import re

from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion


class PromptAlignmentValidator:
    """Validate that key prompt concepts are represented in VLM understanding."""

    def validate(self, prompt: str, understanding: ImageUnderstanding) -> ValidationScore:
        prompt_terms = _key_terms(prompt)
        represented = _represented_terms(understanding)
        if not prompt_terms:
            return ValidationScore(score=100)
        missing = sorted(term for term in prompt_terms if term not in represented)
        score = max(0, int(round(100 * (1 - (len(missing) / len(prompt_terms))))))
        issues: list[VLMIssue] = []
        suggestions: list[VLMSuggestion] = []
        if missing:
            issues.append(
                {
                    "type": "prompt_mismatch",
                    "severity": "medium",
                    "message": "Some key prompt concepts are not represented in image understanding.",
                    "evidence": {"missing_terms": missing},
                }
            )
            suggestions.append(
                {
                    "issue_type": "prompt_mismatch",
                    "message": "Review whether the image content reflects the missing prompt concepts.",
                }
            )
        return ValidationScore(score=score, issues=issues, suggestions=suggestions)


def _key_terms(prompt: str) -> set[str]:
    stop = {"with", "and", "for", "the", "a", "an", "image", "poster", "creative", "ad", "advertisement"}
    return {term for term in re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}", prompt.lower()) if term not in stop}


def _represented_terms(understanding: ImageUnderstanding) -> set[str]:
    text = " ".join(
        [understanding["caption"], understanding["scene"]]
        + understanding["objects"]
        + [region["content"] for region in understanding["text_regions"]]
    ).lower()
    return set(re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}", text))

