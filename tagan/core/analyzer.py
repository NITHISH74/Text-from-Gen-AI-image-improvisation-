"""Public Creative QA analyzer for TAGAN Phase 1."""

from __future__ import annotations

from tagan.core.fallback import fallback_suggestion, should_route_to_vlm
from tagan.core.ocr import extract_text
from tagan.core.scoring import calculate_scores, determine_status
from tagan.core.validator import validate_creative_text
from tagan.core.visual_quality import analyze_visual_quality
from tagan.policy import PolicyValidator
from tagan.policy.report_builder import ReportBuilder
from tagan.schemas.report_schema import CreativeReport, RuntimeMetadata, empty_report
from tagan.utils.image_loader import load_image


def analyze_creative(
    image_path: str,
    prompt: str,
    rules_path: str | None = None,
    *,
    enable_vlm_fallback: bool = True,
    vlm_adapter: str | None = None,
    real_vlm_enabled: bool | None = False,
    model_cache_dir: str | None = None,
    include_runtime: bool = False,
    languages: list[str] | None = None,
    small_text: bool = False,
    _source_vlm: list[dict] | None = None,
    runtime_metadata: RuntimeMetadata | None = None,
) -> CreativeReport:
    """Analyze an AI-generated creative image and return a QA report.

    Phase 1 performs deterministic analysis only: image validation, EasyOCR text
    extraction, prompt/text comparison, issue detection, suggestions, scoring,
    and status assignment. It intentionally does not auto-fix image content.
    """

    loaded_image = load_image(image_path)
    report = empty_report(str(loaded_image.path), prompt)
    runtime = dict(runtime_metadata or _default_runtime_metadata(enable_vlm_fallback, vlm_adapter))

    if languages or small_text:
        ocr_result = extract_text(str(loaded_image.path), languages=languages, small_text=small_text)
    else:
        ocr_result = extract_text(str(loaded_image.path))
    if enable_vlm_fallback:
        from tagan.vlm.vlm_manager import VLMManager

        vlm_manager = VLMManager(
            default_adapter=vlm_adapter or "florence",
            real_vlm_enabled=real_vlm_enabled,
            model_cache_dir=model_cache_dir,
            local_files_only=True,
        )
    else:
        vlm_manager = None

    if vlm_manager is not None and vlm_manager.should_use_vlm(ocr_result):
        vlm_analysis = vlm_manager.analyze(str(loaded_image.path), prompt, fallback_used=True)
        if _source_vlm is not None and (not vlm_manager.last_error or real_vlm_enabled is False):
            # Only the routing flag differs for the planner on this same input.
            _source_vlm.append({**vlm_analysis, "fallback_used": False})
        if vlm_manager.last_error and real_vlm_enabled:
            runtime["selected_mode"] = "core"
            runtime["vlm_enabled"] = False
            runtime["adapter"] = "heuristic"
            runtime["fallback_reason"] = vlm_manager.last_error
        verification = ocr_result
        if not vlm_manager.last_error and real_vlm_enabled is not False:
            verification = extract_text(
                str(loaded_image.path), languages=languages, small_text=not small_text
            )
        ocr_result = vlm_manager.merge_ocr_with_vlm(ocr_result, vlm_analysis, verification=verification)

    validation = validate_creative_text(
        prompt=prompt,
        extracted_text=ocr_result.extracted_text,
        average_confidence=ocr_result.average_confidence,
        low_confidence=ocr_result.low_confidence,
        vlm_fallback_recommended=ocr_result.vlm_fallback_recommended,
        ocr_error=ocr_result.error,
        rules_path=rules_path,
    )
    visual_quality = analyze_visual_quality(str(loaded_image.path), ocr_result.extracted_text)
    validation.issues.extend(visual_quality.issues)
    validation.suggestions.extend(visual_quality.suggestions)

    fallback_decision = should_route_to_vlm(
        extracted_text=ocr_result.extracted_text,
        low_confidence=ocr_result.low_confidence,
        issues=validation.issues,
        visual_quality=visual_quality,
    )
    fallback_message = fallback_suggestion(fallback_decision)
    if fallback_message:
        validation.suggestions.append(fallback_message)

    scores = calculate_scores(
        extracted_text=ocr_result.extracted_text,
        average_confidence=ocr_result.average_confidence,
        validation=validation,
        visual_quality=visual_quality,
    )

    report["extracted_text"] = ocr_result.extracted_text
    report["issues"] = validation.issues
    report["suggestions"] = validation.suggestions
    report["scores"] = scores
    report["status"] = determine_status(scores, validation.issues)

    if rules_path:
        policy_validation = PolicyValidator.from_path(rules_path).validate(
            image_path=str(loaded_image.path),
            prompt=prompt,
            extracted_text=ocr_result.extracted_text,
        )
        report = ReportBuilder.attach_policy_validation(report, policy_validation)

    if include_runtime:
        report["runtime"] = {
            "requested_mode": str(runtime.get("requested_mode", "auto")),
            "selected_mode": str(runtime.get("selected_mode", "core")),
            "vlm_enabled": bool(runtime.get("vlm_enabled", False)),
            "adapter": str(runtime.get("adapter", "heuristic")),
            "fallback_reason": str(runtime.get("fallback_reason", "")),
        }

    return report


def _default_runtime_metadata(enable_vlm_fallback: bool, vlm_adapter: str | None) -> RuntimeMetadata:
    return {
        "requested_mode": "legacy",
        "selected_mode": "lightweight" if enable_vlm_fallback else "core",
        "vlm_enabled": enable_vlm_fallback,
        "adapter": vlm_adapter or ("florence" if enable_vlm_fallback else "heuristic"),
        "fallback_reason": "",
    }
