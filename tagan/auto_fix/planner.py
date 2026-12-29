"""Auto-Fix Planner for TAGAN Phase 4."""

from __future__ import annotations

from typing import Any

from tagan.auto_fix.schemas import FixCategory, FixPlan, PlannedFix
from tagan.auto_fix.text_utils import best_text_match, copy_key, infer_prompt_copy, text_present


PHASE_1_CATEGORIES: dict[str, FixCategory] = {
    "spelling_mistake": "Text Errors",
    "irrelevant_text": "Prompt Misalignment",
    "missing_expected_text": "Prompt Misalignment",
    "unreadable_text": "Readability Issues",
    "ocr_unavailable": "OCR Errors",
    "visual_quality_issue": "Readability Issues",
    "content_rules_mismatch": "Content Rules Issues",
}
PHASE_2_CATEGORIES: dict[str, FixCategory] = {
    "forbidden_term": "Content Rules Issues",
    "required_name_spelling": "Content Rules Issues",
    "required_name_missing": "Content Rules Issues",
    "required_disclaimer_missing": "Missing Disclaimer Issues",
    "disclaimer_placement_invalid": "Missing Disclaimer Issues",
    "disclaimer_legibility_issue": "Missing Disclaimer Issues",
    "offer_price_missing_or_invalid": "Content Rules Issues",
    "offer_date_missing_or_invalid": "Content Rules Issues",
    "offer_date_not_future": "Content Rules Issues",
    "color_palette_mismatch": "Content Rules Issues",
    "secondary_text_not_allowed": "Content Rules Issues",
}
PHASE_3_CATEGORIES: dict[str, FixCategory] = {
    "prompt_mismatch": "Prompt Misalignment",
    "missing_object": "Prompt Misalignment",
    "missing_context": "Prompt Misalignment",
    "layout_dense_text": "Layout Issues",
    "layout_unbalanced": "Layout Issues",
    "title_position_unclear": "Layout Issues",
}


class AutoFixPlanner:
    """Convert validation issues from Phases 1-3 into ordered fix actions."""

    def create_plan(
        self,
        *,
        phase_1_report: dict[str, Any],
        vlm_analysis: dict[str, Any] | None = None,
        content_rules: dict[str, Any] | None = None,
    ) -> FixPlan:
        prompt = str(phase_1_report.get("prompt", ""))
        visible_entries = list(phase_1_report.get("extracted_text", []))
        visible_text = [str(entry.get("text", "")) for entry in visible_entries]
        target_text = infer_prompt_copy(prompt)
        plan: list[PlannedFix] = []
        found: list[dict[str, Any]] = []

        for issue in phase_1_report.get("issues", []):
            found.append({"source": "phase_1", **issue})
            planned = self._phase_1_fix(issue, target_text, visible_entries)
            if planned:
                plan.append(planned)

        phase_2 = phase_1_report.get("policy_validation")
        if isinstance(phase_2, dict):
            for issue in phase_2.get("issues", []):
                found.append({"source": "phase_2", **issue})
                planned = self._phase_2_fix(issue, content_rules, visible_entries)
                if planned:
                    plan.append(planned)

        if vlm_analysis:
            for issue in vlm_analysis.get("issues", []):
                found.append({"source": "phase_3", **issue})
                planned = self._phase_3_fix(issue)
                if planned:
                    plan.append(planned)

        for text in target_text:
            if not text_present(text, visible_text):
                plan.append(
                    self._planned(
                        category="Prompt Misalignment",
                        action="insert_text",
                        issue_type="missing_expected_text",
                        severity="high",
                        source="phase_4",
                        message=f"Insert prompt-aligned copy: '{text}'.",
                        target_text=text,
                        replacement_text=text,
                        confidence=0.9,
                        evidence={"expected_text": text, "detected_text": visible_text},
                    )
                )

        plan = self._dedupe_plan(plan)
        return {
            "issues_found": found,
            "fixes": plan,
            "target_text": target_text,
            "confidence": _average_confidence(plan),
        }

    def _phase_1_fix(
        self,
        issue: dict[str, Any],
        target_text: list[str],
        visible_entries: list[dict[str, Any]],
    ) -> PlannedFix | None:
        issue_type = str(issue.get("type", ""))
        category = PHASE_1_CATEGORIES.get(issue_type)
        if category is None:
            return None
        evidence = dict(issue.get("evidence", {}))
        detected = _detected_text(evidence)
        expected = str(evidence.get("expected_text") or "").strip()
        replacement = expected or str(evidence.get("candidate_correction") or "").strip()
        bbox = _bbox_for_text(detected, visible_entries)

        if issue_type == "irrelevant_text" and detected:
            replacement, score = best_text_match(detected, target_text)
            if replacement and score >= 0.45:
                return self._planned_from_issue(issue, category, "replace_text", replacement, bbox)
            return self._planned_from_issue(issue, category, "remove_text", "", bbox)
        if issue_type == "missing_expected_text":
            replacement = expected or (target_text[0] if target_text else "")
            return self._planned_from_issue(issue, category, "insert_text", replacement, bbox)
        if issue_type == "spelling_mistake":
            if not replacement and target_text and detected:
                replacement, score = best_text_match(detected, target_text)
                if score < 0.45:
                    replacement = ""
            if replacement:
                return self._planned_from_issue(issue, category, "replace_text", replacement, bbox)
        if issue_type in {"unreadable_text", "ocr_unavailable"} and target_text:
            return self._planned_from_issue(issue, category, "insert_text", target_text[0], bbox)
        return self._planned_from_issue(issue, category, "layout_adjust", replacement, bbox)

    def _phase_2_fix(
        self,
        issue: dict[str, Any],
        content_rules: dict[str, Any] | None,
        visible_entries: list[dict[str, Any]],
    ) -> PlannedFix | None:
        issue_type = str(issue.get("type", ""))
        category = PHASE_2_CATEGORIES.get(issue_type)
        if category is None:
            return None
        evidence = dict(issue.get("evidence", {}))
        detected = _detected_text(evidence)
        bbox = _bbox_for_text(detected, visible_entries)
        replacement = ""

        if issue_type in {
            "required_disclaimer_missing",
            "disclaimer_placement_invalid",
            "disclaimer_legibility_issue",
        }:
            replacement = (
                _required_disclaimer(content_rules) or str(evidence.get("required_text", "")).strip()
            )
            return self._planned_from_issue(issue, category, "insert_text", replacement, bbox)
        if issue_type in {"forbidden_term", "required_name_spelling", "required_name_missing"}:
            replacement = (
                _required_name(content_rules) or str(evidence.get("expected_name") or "").strip()
            )
            return self._planned_from_issue(issue, category, "policy_correct", replacement, bbox)
        if issue_type.startswith("offer_"):
            replacement = _offer_replacement(issue_type, evidence)
            return self._planned_from_issue(issue, category, "policy_correct", replacement, bbox)
        return self._planned_from_issue(issue, category, "layout_adjust", replacement, bbox)

    def _phase_3_fix(self, issue: dict[str, Any]) -> PlannedFix | None:
        issue_type = str(issue.get("type", ""))
        category = PHASE_3_CATEGORIES.get(issue_type)
        if category is None:
            return None
        action = "layout_adjust" if category == "Layout Issues" else "insert_text"
        return self._planned_from_issue(issue, category, action, "")

    def _planned_from_issue(
        self,
        issue: dict[str, Any],
        category: FixCategory,
        action: str,
        replacement_text: str,
        bbox: list[list[float]] | None = None,
    ) -> PlannedFix:
        evidence = dict(issue.get("evidence", {}))
        target_text = str(evidence.get("expected_text") or replacement_text or "").strip()
        return self._planned(
            category=category,
            action=action,
            issue_type=str(issue.get("type", "")),
            severity=str(issue.get("severity", "medium")),
            source=str(issue.get("source", "")) or "validation",
            message=str(issue.get("message", "")),
            target_text=target_text,
            replacement_text=replacement_text,
            bbox=bbox,
            confidence=_confidence_for_issue(issue),
            evidence=evidence,
        )

    def _planned(self, **kwargs: Any) -> PlannedFix:
        fix: PlannedFix = {
            "category": kwargs["category"],
            "action": kwargs["action"],
            "issue_type": kwargs["issue_type"],
            "severity": kwargs["severity"],
            "source": kwargs["source"],
            "message": kwargs["message"],
            "confidence": round(float(kwargs["confidence"]), 4),
            "evidence": dict(kwargs.get("evidence") or {}),
        }
        for key in ("target_text", "replacement_text", "bbox"):
            value = kwargs.get(key)
            if value:
                fix[key] = value
        return fix

    def _dedupe_plan(self, fixes: list[PlannedFix]) -> list[PlannedFix]:
        seen = set()
        deduped = []
        priority = {
            "policy_correct": 0,
            "replace_text": 1,
            "insert_text": 2,
            "remove_text": 3,
            "layout_adjust": 4,
        }
        for fix in sorted(fixes, key=lambda item: (not item.get("bbox"), priority[item["action"]])):
            target = copy_key(fix.get("replacement_text") or fix.get("target_text", ""))
            if target and fix["action"] in {"replace_text", "policy_correct", "insert_text"}:
                key = ("write", target)
            else:
                key = (fix["action"], fix["issue_type"], str(fix.get("bbox")), target)
            if key not in seen:
                seen.add(key)
                deduped.append(fix)
        return deduped


def _detected_text(evidence: dict[str, Any]) -> str:
    value = evidence.get("detected_text") or evidence.get("text") or ""
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value).strip()


def _bbox_for_text(text: str, entries: list[dict[str, Any]]) -> list[list[float]] | None:
    if not text:
        return None
    for entry in entries:
        if str(entry.get("text", "")).strip() == text and entry.get("bbox"):
            return entry["bbox"]
    match, score = best_text_match(text, [str(entry.get("text", "")) for entry in entries])
    if match and score >= 0.65:
        for entry in entries:
            if str(entry.get("text", "")).strip() == match and entry.get("bbox"):
                return entry["bbox"]
    return None


def _required_name(content_rules: dict[str, Any] | None) -> str:
    if not content_rules:
        return ""
    return str(content_rules.get("required_name") or "").strip()


def _required_disclaimer(content_rules: dict[str, Any] | None) -> str:
    if not content_rules:
        return ""
    disclaimers = content_rules.get("required_disclaimers") or content_rules.get("required_text") or []
    if isinstance(disclaimers, str):
        return disclaimers.strip()
    if isinstance(disclaimers, list) and disclaimers:
        first = disclaimers[0]
        if isinstance(first, dict):
            return str(first.get("text") or "").strip()
        return str(first).strip()
    return ""


def _offer_replacement(issue_type: str, evidence: dict[str, Any]) -> str:
    if "date" in issue_type:
        return str(evidence.get("expected_date") or evidence.get("candidate_date") or "").strip()
    if "price" in issue_type:
        return str(evidence.get("expected_price") or evidence.get("candidate_price") or "").strip()
    return ""


def _confidence_for_issue(issue: dict[str, Any]) -> float:
    severity = str(issue.get("severity", "medium"))
    return {"critical": 0.94, "high": 0.9, "medium": 0.82, "low": 0.72}.get(severity, 0.8)


def _average_confidence(plan: list[PlannedFix]) -> float:
    if not plan:
        return 1.0
    return round(sum(fix["confidence"] for fix in plan) / len(plan), 4)
