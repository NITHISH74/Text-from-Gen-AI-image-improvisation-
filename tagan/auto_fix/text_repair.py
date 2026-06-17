"""Text Repair Engine for TAGAN Phase 4."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from tagan.auto_fix.schemas import PlannedFix
from tagan.core.validator import normalize_text


@dataclass
class TextRepairResult:
    """Normalized repair intents after spelling, prompt, and policy correction."""

    replacements: list[PlannedFix] = field(default_factory=list)
    removals: list[PlannedFix] = field(default_factory=list)
    insertions: list[PlannedFix] = field(default_factory=list)
    layout_adjustments: list[PlannedFix] = field(default_factory=list)


class TextRepairEngine:
    """Correct visible text and normalize repair actions for rendering."""

    def repair(self, fixes: list[PlannedFix], *, prompt: str = "") -> TextRepairResult:
        result = TextRepairResult()
        for fix in fixes:
            normalized = dict(fix)
            action = normalized["action"]
            replacement = str(normalized.get("replacement_text", "")).strip()
            if action in {"replace_text", "policy_correct"}:
                if not replacement:
                    replacement = self._repair_from_evidence(normalized, prompt)
                if replacement:
                    normalized["replacement_text"] = replacement
                    result.replacements.append(normalized)  # type: ignore[arg-type]
                else:
                    normalized["action"] = "remove_text"
                    result.removals.append(normalized)  # type: ignore[arg-type]
            elif action == "remove_text":
                result.removals.append(normalized)  # type: ignore[arg-type]
            elif action == "insert_text":
                if not replacement:
                    replacement = str(normalized.get("target_text", "")).strip()
                if replacement:
                    normalized["replacement_text"] = replacement
                    result.insertions.append(normalized)  # type: ignore[arg-type]
            elif action == "layout_adjust":
                result.layout_adjustments.append(normalized)  # type: ignore[arg-type]
        return result

    def _repair_from_evidence(self, fix: dict[str, Any], prompt: str) -> str:
        evidence = dict(fix.get("evidence") or {})
        for key in ("expected_text", "candidate_correction", "required_text", "expected_name"):
            value = str(evidence.get(key) or "").strip()
            if value:
                return value
        token = str(evidence.get("token") or "").strip()
        text = str(evidence.get("text") or "").strip()
        if token and text:
            return _replace_token(text, token, _spellcheck(token) or token)
        prompt_copy = " ".join(prompt.split()).strip()
        if prompt_copy and normalize_text(prompt_copy):
            return prompt_copy
        return ""


def _spellcheck(token: str) -> str:
    try:
        from spellchecker import SpellChecker
    except Exception:
        return ""
    correction = SpellChecker().correction(token)
    return str(correction or "").strip()


def _replace_token(text: str, token: str, replacement: str) -> str:
    if not token or not replacement:
        return text
    return re.sub(rf"\b{re.escape(token)}\b", replacement, text, count=1)
