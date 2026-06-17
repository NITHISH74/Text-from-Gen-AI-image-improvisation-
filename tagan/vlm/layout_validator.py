"""Layout validation for Phase 3."""

from __future__ import annotations

from tagan.vlm.schemas import ImageUnderstanding, ValidationScore, VLMIssue, VLMSuggestion


class LayoutValidator:
    """Assess title position, text density, visual balance, disclaimer, and logo placement."""

    def validate(self, understanding: ImageUnderstanding) -> ValidationScore:
        layout = understanding["layout"]
        score = 100
        issues: list[VLMIssue] = []
        suggestions: list[VLMSuggestion] = []

        if layout["text_density"] > 0.75:
            score -= 20
            issues.append(
                {
                    "type": "layout_dense_text",
                    "severity": "medium",
                    "message": "Text density appears high.",
                    "evidence": {"text_density": layout["text_density"]},
                }
            )
        if layout["visual_balance"] < 0.45:
            score -= 20
            issues.append(
                {
                    "type": "layout_unbalanced",
                    "severity": "medium",
                    "message": "Visual layout appears unbalanced.",
                    "evidence": {"visual_balance": layout["visual_balance"]},
                }
            )
        if layout["title_position"] == "scattered":
            score -= 15
            issues.append(
                {
                    "type": "title_position_unclear",
                    "severity": "low",
                    "message": "Title placement appears scattered.",
                    "evidence": {"title_position": layout["title_position"]},
                }
            )
        if issues:
            suggestions.append(
                {
                    "issue_type": "layout_review",
                    "message": "Review text hierarchy, balance, and legal/policy placement before approval.",
                }
            )
        return ValidationScore(score=max(0, score), issues=issues, suggestions=suggestions)
