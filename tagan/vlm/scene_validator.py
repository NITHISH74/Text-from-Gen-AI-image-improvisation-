"""Scene-context validation for Phase 3."""

from __future__ import annotations

from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion


class SceneValidator:
    """Validate scene context against prompt intent."""

    def validate(self, prompt: str, understanding: ImageUnderstanding) -> ValidationScore:
        prompt_lower = prompt.lower()
        scene_lower = understanding["scene"].lower()
        issues: list[VLMIssue] = []
        suggestions: list[VLMSuggestion] = []
        score = 100

        mismatches = [
            ("luxury", ("discount market", "cheap", "budget")),
            ("premium", ("cheap", "budget")),
            ("sale", ("luxury editorial",)),
        ]
        for expected, forbidden_contexts in mismatches:
            if expected in prompt_lower and any(context in scene_lower for context in forbidden_contexts):
                score -= 35
                issues.append(
                    {
                        "type": "missing_context",
                        "severity": "high",
                        "message": "Scene context appears inconsistent with prompt intent.",
                        "evidence": {"expected_context": expected, "scene": understanding["scene"]},
                    }
                )
                suggestions.append(
                    {
                        "issue_type": "missing_context",
                        "message": "Review scene styling and setting against the requested prompt intent.",
                    }
                )
        return ValidationScore(score=max(0, score), issues=issues, suggestions=suggestions)

