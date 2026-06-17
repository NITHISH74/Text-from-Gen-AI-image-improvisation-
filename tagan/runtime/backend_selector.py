"""Backend selection policy for CPU-first TAGAN execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

from tagan.runtime.system_detector import SystemCapabilityReport, detect_system_capabilities


BackendMode = Literal["core", "lightweight", "advanced", "auto"]
SelectedMode = Literal["core", "lightweight", "advanced"]


@dataclass(frozen=True)
class BackendSelection:
    """Selected runtime backend and fallback metadata."""

    requested_mode: BackendMode
    selected_mode: SelectedMode
    vlm_enabled: bool
    adapter: str
    fallback_reason: str = ""
    warning: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return metadata suitable for inclusion in analysis reports."""

        return asdict(self)


def select_backend(
    requested_mode: BackendMode = "auto",
    capabilities: SystemCapabilityReport | None = None,
) -> BackendSelection:
    """Select the best available backend for a capability report."""

    if requested_mode not in {"core", "lightweight", "advanced", "auto"}:
        raise ValueError("TAGAN mode must be one of: core, lightweight, advanced, auto")

    capability_report = capabilities or detect_system_capabilities()
    if requested_mode == "core":
        return BackendSelection(
            requested_mode=requested_mode,
            selected_mode="core",
            vlm_enabled=False,
            adapter="heuristic",
        )

    target = _hardware_target(capability_report) if requested_mode == "auto" else requested_mode
    selection = _select_available(requested_mode, target, capability_report)
    return selection


def _hardware_target(capabilities: SystemCapabilityReport) -> SelectedMode:
    if not capabilities.cuda_available or capabilities.total_ram_gb < 16:
        return "core"
    if 4 <= capabilities.vram_gb < 16:
        return "lightweight"
    if capabilities.vram_gb >= 16:
        return "advanced"
    return "core"


def _select_available(
    requested_mode: BackendMode,
    target: SelectedMode,
    capabilities: SystemCapabilityReport,
) -> BackendSelection:
    if target != "core" and (
        capabilities.total_ram_gb < 16 or not capabilities.cuda_available or capabilities.vram_gb < 4
    ):
        fallback = _core_reason(capabilities)
        return BackendSelection(
            requested_mode=requested_mode,
            selected_mode="core",
            vlm_enabled=False,
            adapter="heuristic",
            fallback_reason=fallback,
            warning=fallback,
        )

    if target == "core":
        return BackendSelection(
            requested_mode=requested_mode,
            selected_mode="core",
            vlm_enabled=False,
            adapter="heuristic",
            fallback_reason=_core_reason(capabilities) if requested_mode != "core" else "",
            warning=_core_warning(requested_mode, capabilities),
        )

    ranked_modes = ["advanced", "lightweight", "core"] if target == "advanced" else ["lightweight", "core"]
    for mode in ranked_modes:
        if mode == "core":
            fallback = _unavailable_reason(target, capabilities)
            return BackendSelection(
                requested_mode=requested_mode,
                selected_mode="core",
                vlm_enabled=False,
                adapter="heuristic",
                fallback_reason=fallback,
                warning=fallback,
            )
        if _vlm_available(mode, capabilities):
            warning = ""
            if mode != target:
                warning = f"Requested {target} backend was unavailable; falling back to {mode}."
            return BackendSelection(
                requested_mode=requested_mode,
                selected_mode=mode,
                vlm_enabled=True,
                adapter=_adapter_for_mode(mode),
                fallback_reason=warning,
                warning=warning,
            )

    fallback = _unavailable_reason(target, capabilities)
    return BackendSelection(
        requested_mode=requested_mode,
        selected_mode="core",
        vlm_enabled=False,
        adapter="heuristic",
        fallback_reason=fallback,
        warning=fallback,
    )


def _vlm_available(mode: SelectedMode, capabilities: SystemCapabilityReport) -> bool:
    if mode == "core":
        return True
    packages = capabilities.optional_packages
    if not (packages.get("torch") and packages.get("transformers")):
        return False
    if mode == "lightweight":
        return bool(capabilities.cached_models.get("florence"))
    return bool(
        packages.get("accelerate")
        and packages.get("qwen_vl_utils")
        and capabilities.cached_models.get("qwen")
        and capabilities.cuda_available
        and capabilities.vram_gb >= 16
    )


def _adapter_for_mode(mode: SelectedMode) -> str:
    if mode == "lightweight":
        return "florence"
    if mode == "advanced":
        return "qwen"
    return "heuristic"


def _core_reason(capabilities: SystemCapabilityReport) -> str:
    if capabilities.total_ram_gb < 16:
        return "System RAM is below 16 GB; using core CPU OCR/rules backend."
    if not capabilities.cuda_available:
        return "CUDA is unavailable; using core CPU OCR/rules backend."
    if capabilities.vram_gb < 4:
        return "GPU VRAM is below 4 GB; using core CPU OCR/rules backend."
    return "Core backend selected by runtime policy."


def _core_warning(requested_mode: BackendMode, capabilities: SystemCapabilityReport) -> str:
    if requested_mode == "auto":
        return ""
    return _core_reason(capabilities)


def _unavailable_reason(target: SelectedMode, capabilities: SystemCapabilityReport) -> str:
    missing_packages = sorted(
        package for package, installed in capabilities.optional_packages.items() if not installed
    )
    missing_model = {
        "lightweight": "florence",
        "advanced": "qwen",
    }.get(target)
    parts = [f"{target} backend is unavailable locally."]
    if missing_packages:
        parts.append(f"Missing optional packages: {', '.join(missing_packages)}.")
    if missing_model and not capabilities.cached_models.get(missing_model):
        parts.append(f"Required model cache is missing for {missing_model}.")
    parts.append("Falling back to core mode without downloading model weights.")
    return " ".join(parts)
