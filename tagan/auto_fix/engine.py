"""Phase 4 Auto-Fix Engine orchestration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image

from tagan.auto_fix.policy_auto_fix import PolicyAutoFix
from tagan.auto_fix.layout import rect_from_bbox
from tagan.auto_fix.output import OutputGenerator
from tagan.auto_fix.planner import AutoFixPlanner
from tagan.auto_fix.schemas import AppliedFix, AutoFixResult, PlannedFix
from tagan.auto_fix.text_reinsertion import SmartTextReinsertion
from tagan.auto_fix.text_removal import SmartTextRemoval
from tagan.auto_fix.text_repair import TextRepairEngine
from tagan.core.analyzer import analyze_creative
from tagan.schemas.report_schema import RuntimeMetadata
from tagan.utils.image_loader import load_image
from tagan.vlm.unified_report import build_unified_report


class AutoFixEngine:
    """Unified Phase 1 + Phase 2 + Phase 3 + Phase 4 pipeline."""

    def __init__(
        self,
        *,
        planner: AutoFixPlanner | None = None,
        policy_auto_fix: PolicyAutoFix | None = None,
        text_repair: TextRepairEngine | None = None,
        text_removal: SmartTextRemoval | None = None,
        text_reinsertion: SmartTextReinsertion | None = None,
        output_generator: OutputGenerator | None = None,
    ) -> None:
        self.planner = planner or AutoFixPlanner()
        self.policy_auto_fix = policy_auto_fix or PolicyAutoFix()
        self.text_repair = text_repair or TextRepairEngine()
        self.text_removal = text_removal or SmartTextRemoval()
        self.text_reinsertion = text_reinsertion or SmartTextReinsertion()
        self.output_generator = output_generator or OutputGenerator()

    def fix(
        self,
        *,
        image: str,
        prompt: str,
        rules_path: str | None = None,
        output_path: str | None = None,
        enable_vlm_fallback: bool = True,
        vlm_adapter: str | None = None,
        real_vlm_enabled: bool | None = False,
        model_cache_dir: str | None = None,
        runtime_metadata: RuntimeMetadata | None = None,
    ) -> AutoFixResult:
        loaded_image = load_image(image)
        original_report = analyze_creative(
            str(loaded_image.path),
            prompt,
            rules_path=rules_path,
            enable_vlm_fallback=enable_vlm_fallback,
            vlm_adapter=vlm_adapter,
            real_vlm_enabled=real_vlm_enabled,
            model_cache_dir=model_cache_dir,
            include_runtime=runtime_metadata is not None,
            runtime_metadata=runtime_metadata,
        )
        vlm_analysis = self._vlm_analysis(
            image_path=str(loaded_image.path),
            prompt=prompt,
            enabled=enable_vlm_fallback,
            adapter=vlm_adapter,
            real_vlm_enabled=real_vlm_enabled,
            model_cache_dir=model_cache_dir,
        )
        content_rules = _load_content_rules_json(rules_path)
        plan = self.planner.create_plan(
            phase_1_report=original_report,
            vlm_analysis=vlm_analysis,
            content_rules=content_rules,
        )
        normalized_fixes = self.policy_auto_fix.normalize(plan["fixes"], content_rules)
        repair = self.text_repair.repair(normalized_fixes, prompt=prompt)

        with Image.open(loaded_image.path) as source:
            working = source.convert("RGB").copy()
        removal_fixes = repair.removals + repair.replacements
        removal = self.text_removal.remove(working, removal_fixes)
        occupied = _occupied_rects(original_report, removal_fixes)
        reinsertion_fixes = repair.replacements + repair.insertions
        reinsertion = self.text_reinsertion.insert(removal.image, reinsertion_fixes, occupied=occupied)

        fixed_path = Path(output_path).expanduser().resolve() if output_path else _default_output_path(loaded_image.path)
        fixed_path.parent.mkdir(parents=True, exist_ok=True)
        reinsertion.image.save(fixed_path)
        fixes_applied = _merge_applied(removal.applied, reinsertion.applied)

        fixed_report = analyze_creative(
            str(fixed_path),
            prompt,
            rules_path=rules_path,
            enable_vlm_fallback=enable_vlm_fallback,
            vlm_adapter=vlm_adapter,
            real_vlm_enabled=real_vlm_enabled,
            model_cache_dir=model_cache_dir,
            include_runtime=runtime_metadata is not None,
            runtime_metadata=runtime_metadata,
        )
        unified_report = build_unified_report(
            phase_1_report=original_report,
            vlm_analysis=vlm_analysis,
            runtime_metadata=runtime_metadata,
        )
        phase_confidence = min(plan["confidence"], _applied_confidence(fixes_applied))
        return self.output_generator.build(
            original_report=original_report,
            fixed_report=fixed_report,
            issues_found=plan["issues_found"],
            fixes_applied=fixes_applied,
            confidence=phase_confidence,
            fixed_image=str(fixed_path),
            unified_report=unified_report,
        )

    def _vlm_analysis(
        self,
        *,
        image_path: str,
        prompt: str,
        enabled: bool,
        adapter: str | None,
        real_vlm_enabled: bool | None,
        model_cache_dir: str | None,
    ) -> dict[str, Any] | None:
        if not enabled:
            return None
        from tagan.vlm.vlm_manager import VLMManager

        manager = VLMManager(
            default_adapter=adapter or "florence",
            real_vlm_enabled=real_vlm_enabled,
            model_cache_dir=model_cache_dir,
            local_files_only=True,
        )
        return manager.analyze(image_path, prompt, fallback_used=False)


def fix_creative(
    image: str,
    prompt: str,
    rules_path: str | None = None,
    *,
    output_path: str | None = None,
    enable_vlm_fallback: bool = True,
    vlm_adapter: str | None = None,
    real_vlm_enabled: bool | None = False,
    model_cache_dir: str | None = None,
    runtime_metadata: RuntimeMetadata | None = None,
) -> AutoFixResult:
    """Run TAGAN's complete validation and auto-fix pipeline."""

    return AutoFixEngine().fix(
        image=image,
        prompt=prompt,
        rules_path=rules_path,
        output_path=output_path,
        enable_vlm_fallback=enable_vlm_fallback,
        vlm_adapter=vlm_adapter,
        real_vlm_enabled=real_vlm_enabled,
        model_cache_dir=model_cache_dir,
        runtime_metadata=runtime_metadata,
    )


def _default_output_path(image_path: Path) -> Path:
    return Path.cwd() / ".tagan_outputs" / f"{image_path.stem}_tagan_fixed{image_path.suffix}"


def _load_content_rules_json(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    rules_path = Path(path).expanduser().resolve()
    with rules_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data if isinstance(data, dict) else None


def _occupied_rects(original_report: dict[str, Any], removed_fixes: list[PlannedFix]) -> list[tuple[int, int, int, int]]:
    removed = {str(fix.get("evidence", {}).get("detected_text") or fix.get("evidence", {}).get("text") or "") for fix in removed_fixes}
    occupied: list[tuple[int, int, int, int]] = []
    for entry in original_report.get("extracted_text", []):
        if str(entry.get("text", "")) in removed:
            continue
        rect = rect_from_bbox(entry.get("bbox"))
        if rect:
            occupied.append(rect)
    return occupied


def _merge_applied(removals: list[AppliedFix], insertions: list[AppliedFix]) -> list[AppliedFix]:
    merged = list(removals)
    for insertion in insertions:
        if insertion["action"] == "replace_text":
            for removal in removals:
                if removal["bbox"] == insertion["bbox"] or removal["source_text"] == insertion["source_text"]:
                    removal["action"] = "replace_text"
                    removal["replacement_text"] = insertion["replacement_text"]
                    break
        merged.append(insertion)
    return merged


def _applied_confidence(fixes: list[AppliedFix]) -> float:
    if not fixes:
        return 1.0
    return round(sum(fix["confidence"] for fix in fixes) / len(fixes), 4)
