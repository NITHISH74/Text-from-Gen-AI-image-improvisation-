"""Phase 4 Auto-Fix Engine orchestration."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from PIL import Image

from tagan.auto_fix.acceptance import assess
from tagan.auto_fix.output import OutputGenerator
from tagan.auto_fix.planner import AutoFixPlanner
from tagan.auto_fix.policy_auto_fix import PolicyAutoFix
from tagan.auto_fix.safe_render import render
from tagan.auto_fix.schemas import AppliedFix, AutoFixResult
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
        self.text_removal = text_removal
        self.text_reinsertion = text_reinsertion or SmartTextReinsertion()
        self.output_generator = output_generator or OutputGenerator()

    def fix(
        self,
        *,
        image: str,
        prompt: str,
        rules_path: str | None = None,
        output_path: str | None = None,
        overwrite: bool = False,
        inpaint: bool = False,
        languages: list[str] | None = None,
        small_text: bool = False,
        enable_vlm_fallback: bool = True,
        vlm_adapter: str | None = None,
        real_vlm_enabled: bool | None = False,
        model_cache_dir: str | None = None,
        runtime_metadata: RuntimeMetadata | None = None,
    ) -> AutoFixResult:
        loaded_image = load_image(image)
        fixed_path = (
            Path(output_path).expanduser().resolve()
            if output_path
            else _default_output_path(loaded_image.path)
        )
        if fixed_path.exists():
            if fixed_path.samefile(loaded_image.path):
                raise ValueError("The output cannot replace the source image")
            if output_path and not overwrite:
                raise FileExistsError(f"Output exists: {fixed_path}")
            if not output_path:
                fixed_path = fixed_path.with_name(
                    f"{loaded_image.path.stem}_{uuid4().hex}_tagan_fixed{fixed_path.suffix}"
                )
        source_vlm: list[dict] = []
        original_report = analyze_creative(
            str(loaded_image.path),
            prompt,
            _source_vlm=source_vlm,
            rules_path=rules_path,
            enable_vlm_fallback=enable_vlm_fallback,
            vlm_adapter=vlm_adapter,
            real_vlm_enabled=real_vlm_enabled,
            model_cache_dir=model_cache_dir,
            languages=languages,
            small_text=small_text,
            include_runtime=runtime_metadata is not None,
            runtime_metadata=runtime_metadata,
        )
        vlm_analysis = (
            source_vlm[0]
            if source_vlm
            else self._vlm_analysis(
                image_path=str(loaded_image.path),
                prompt=prompt,
                enabled=enable_vlm_fallback,
                adapter=vlm_adapter,
                real_vlm_enabled=real_vlm_enabled,
                model_cache_dir=model_cache_dir,
            )
        )
        content_rules = _load_content_rules_json(rules_path)
        plan, candidate, alpha, fixes_applied, skipped = self.propose(
            loaded_image.path, fixed_path.suffix, original_report, vlm_analysis, content_rules, inpaint
        )
        fixed_path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=fixed_path.parent) as directory:
            staged = Path(directory) / fixed_path.name
            if alpha is not None:
                candidate = candidate.copy()
                candidate.putalpha(alpha)
            candidate.save(staged)
            fixed_report = analyze_creative(
                str(staged),
                prompt,
                rules_path=rules_path,
                enable_vlm_fallback=enable_vlm_fallback,
                vlm_adapter=vlm_adapter,
                real_vlm_enabled=real_vlm_enabled,
                model_cache_dir=model_cache_dir,
                languages=languages,
                small_text=small_text,
                include_runtime=runtime_metadata is not None,
                runtime_metadata=runtime_metadata,
            )
            rejection = assess(
                original_report,
                fixed_report,
                fixes_applied,
                plan["target_text"],
                loaded_image.path,
                staged,
            )
            decision = "accepted"
            if rejection:
                decision = "rolled_back" if fixes_applied else "unchanged"
                fixes_applied = []
                if staged.suffix.lower() == loaded_image.path.suffix.lower():
                    shutil.copyfile(loaded_image.path, staged)
                elif decision == "rolled_back":
                    with Image.open(loaded_image.path) as original:
                        original.convert("RGBA" if alpha is not None else "RGB").save(staged)
                fixed_report = dict(original_report)
            if output_path and overwrite:
                os.replace(staged, fixed_path)
            elif os.name == "nt":
                # Windows rename fails if the destination exists, including on FAT.
                staged.rename(fixed_path)
            else:
                # Publish atomically without clobbering a concurrently created file.
                os.link(staged, fixed_path)
            fixed_report["image_path"] = str(fixed_path)
        unified_report = build_unified_report(
            phase_1_report=original_report,
            vlm_analysis=vlm_analysis,
            runtime_metadata=runtime_metadata,
        )
        phase_confidence = min(plan["confidence"], _applied_confidence(fixes_applied))
        result = self.output_generator.build(
            original_report=original_report,
            fixed_report=fixed_report,
            issues_found=plan["issues_found"],
            fixes_applied=fixes_applied,
            confidence=phase_confidence,
            fixed_image=str(fixed_path),
            unified_report=unified_report,
        )

        result["report"]["phase_4_report"].update(
            decision=decision,
            skipped=skipped,
            rejection_reasons=rejection if decision == "rolled_back" else [],
        )
        return result

    def propose(self, source_path, output_suffix, original_report, vlm_analysis, content_rules, inpaint):
        """Produce an unverified candidate. Only fix() may publish a repair."""
        plan = self.planner.create_plan(
            phase_1_report=original_report,
            vlm_analysis=vlm_analysis,
            content_rules=content_rules,
        )
        normalized_fixes = self.policy_auto_fix.normalize(plan["fixes"], content_rules)
        repair = self.text_repair.repair(normalized_fixes, prompt=original_report["prompt"])

        with Image.open(source_path) as source:
            working = source.convert("RGB").copy()
            alpha = None
            if output_suffix.lower() in {".png", ".webp", ".tif", ".tiff"} and (
                "A" in source.getbands() or "transparency" in source.info
            ):
                alpha = source.convert("RGBA").getchannel("A")
        candidate, fixes_applied, skipped = render(
            working,
            alpha,
            repair,
            original_report,
            plan["target_text"],
            vlm_analysis,
            inpaint,
            self.text_reinsertion,
            self.text_removal,
        )
        return plan, candidate, alpha, fixes_applied, skipped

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
    overwrite: bool = False,
    inpaint: bool = False,
    languages: list[str] | None = None,
    small_text: bool = False,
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
        overwrite=overwrite,
        inpaint=inpaint,
        languages=languages,
        small_text=small_text,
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


def _applied_confidence(fixes: list[AppliedFix]) -> float:
    if not fixes:
        return 1.0
    return round(sum(fix["confidence"] for fix in fixes) / len(fixes), 4)
