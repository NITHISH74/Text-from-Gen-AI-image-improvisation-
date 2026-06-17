"""Unified Phase 1 + Phase 2 + Phase 3 report construction."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from tagan.vlm.schemas import VLMAnalysis


def build_unified_report(
    *,
    phase_1_report: dict[str, Any],
    vlm_analysis: VLMAnalysis | None,
    runtime_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct a unified report while preserving phase ownership."""

    phase_1 = deepcopy(phase_1_report)
    phase_2 = phase_1.pop("policy_validation", None)
    runtime = phase_1.pop("runtime", runtime_metadata)
    if vlm_analysis is None:
        vlm_analysis = {
            "caption": "",
            "objects": [],
            "scene": "",
            "text_regions": [],
            "layout": {
                "title_position": "unknown",
                "text_density": 0.0,
                "visual_balance": 0.0,
                "disclaimer_placement": "unknown",
                "logo_placement": "unknown",
            },
            "prompt_alignment_score": 0,
            "object_validation_score": 0,
            "layout_score": 0,
            "scene_alignment_score": 0,
            "issues": [],
            "suggestions": [],
            "adapter": "",
            "fallback_used": False,
        }

    summary = _summary(phase_1, phase_2, vlm_analysis, runtime)
    report = {
        "phase_1_report": phase_1,
        "phase_2_report": phase_2,
        "vlm_analysis": vlm_analysis,
        "unified_summary": summary,
    }
    if runtime is not None:
        report["runtime"] = runtime
    return report


def _summary(
    phase_1: dict[str, Any],
    phase_2: dict[str, Any] | None,
    vlm_analysis: VLMAnalysis,
    runtime: dict[str, Any] | None,
) -> str:
    parts = [f"Creative QA status: {phase_1.get('status', 'unknown')}"]
    if phase_2:
        parts.append(f"Content rules status: {phase_2.get('status', 'unknown')}")
    if runtime:
        parts.append(f"Runtime mode: {runtime.get('selected_mode', 'unknown')}")
    parts.append(
        "VLM fallback used"
        if vlm_analysis.get("fallback_used")
        else "VLM fallback not used"
    )
    return "; ".join(parts) + "."
