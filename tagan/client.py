"""High-level TAGAN public API."""

from __future__ import annotations

import warnings
from typing import Any

from tagan.core.analyzer import analyze_creative
from tagan.runtime.backend_selector import BackendMode, BackendSelection, select_backend
from tagan.runtime.system_detector import SystemCapabilityReport, detect_system_capabilities
from tagan.schemas.report_schema import CreativeReport, RuntimeMetadata


class TAGAN:
    """CPU-first analyzer facade with optional VLM backends."""

    def __init__(
        self,
        mode: BackendMode = "auto",
        *,
        capabilities: SystemCapabilityReport | None = None,
        languages: list[str] | None = None,
        small_text: bool = False,
    ) -> None:
        self.languages = languages
        self.small_text = small_text
        self.requested_mode = mode
        self.capabilities = capabilities or detect_system_capabilities()
        self.backend: BackendSelection = select_backend(mode, self.capabilities)
        if self.backend.warning:
            warnings.warn(self.backend.warning, RuntimeWarning, stacklevel=2)

    def analyze(
        self,
        image: str,
        prompt: str,
        rules_path: str | None = None,
    ) -> CreativeReport:
        """Analyze a creative image using the selected runtime backend."""

        return analyze_creative(
            image,
            prompt,
            rules_path=rules_path,
            languages=self.languages,
            small_text=self.small_text,
            enable_vlm_fallback=self.backend.vlm_enabled,
            vlm_adapter=None if self.backend.adapter == "heuristic" else self.backend.adapter,
            real_vlm_enabled=self.backend.vlm_enabled,
            model_cache_dir=self.capabilities.model_cache_dir,
            include_runtime=True,
            runtime_metadata=self.runtime_metadata(),
        )

    def fix(
        self,
        image: str,
        prompt: str,
        rules_path: str | None = None,
        output_path: str | None = None,
        *,
        overwrite: bool = False,
        inpaint: bool = False,
    ) -> dict[str, Any]:
        """Analyze, auto-fix, and revalidate a creative image."""

        from tagan.auto_fix.engine import fix_creative

        return fix_creative(
            image=image,
            prompt=prompt,
            rules_path=rules_path,
            languages=self.languages,
            small_text=self.small_text,
            output_path=output_path,
            overwrite=overwrite,
            inpaint=inpaint,
            enable_vlm_fallback=self.backend.vlm_enabled,
            vlm_adapter=None if self.backend.adapter == "heuristic" else self.backend.adapter,
            real_vlm_enabled=self.backend.vlm_enabled,
            model_cache_dir=self.capabilities.model_cache_dir,
            runtime_metadata=self.runtime_metadata(),
        )

    def runtime_metadata(self) -> RuntimeMetadata:
        """Return the runtime block attached to analysis reports."""

        return {
            "requested_mode": self.backend.requested_mode,
            "selected_mode": self.backend.selected_mode,
            "vlm_enabled": self.backend.vlm_enabled,
            "adapter": self.backend.adapter,
            "fallback_reason": self.backend.fallback_reason,
        }

    def capability_report(self) -> dict[str, Any]:
        """Return detected capabilities for diagnostics and support."""

        return self.capabilities.to_dict()
