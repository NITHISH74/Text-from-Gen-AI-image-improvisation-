"""Object validation using structured VLM output."""

from __future__ import annotations

import re

from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion


OBJECT_TERMS = {"shoe", "phone", "car", "food", "product", "logo", "badge", "watch"}


class ObjectValidator:
    """Check whether expected prompt objects appear in VLM object output."""

    def validate(self, prompt: str, understanding: ImageUnderstanding) -> ValidationScore:
        expected = {term for term in OBJECT_TERMS if term in prompt.lower()}
        if not expected:
            return ValidationScore(score=100)
        detected = {item.lower() for item in understanding["objects"]}
        missing = sorted(term for term in expected if not any(term in item for item in detected))
        score = max(0, int(round(100 * (1 - (len(missing) / len(expected))))))
        issues: list[VLMIssue] = []
        suggestions: list[VLMSuggestion] = []
        if missing:
            issues.append(
                {
                    "type": "missing_object",
                    "severity": "high",
                    "message": "Expected prompt objects were not detected.",
                    "evidence": {"missing_objects": missing, "detected_objects": sorted(detected)},
                }
            )
            suggestions.append(
                {"issue_type": "missing_object", "message": "Regenerate or review the creative for missing objects."}
            )
        return ValidationScore(score=score, issues=issues, suggestions=suggestions)

