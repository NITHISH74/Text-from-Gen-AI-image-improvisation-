"""Abstract VLM adapter interface."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

from tagan.vlm.schemas import ImageUnderstanding


class BaseVLM(ABC):
    """Interface implemented by all VLM adapters."""

    model_name: str

    def __init__(
        self,
        model_name: str | None = None,
        *,
        real_vlm_enabled: bool | None = None,
        model_cache_dir: str | None = None,
        local_files_only: bool = True,
    ) -> None:
        if model_name:
            self.model_name = model_name
        self.real_vlm_enabled = (
            os.environ.get("TAGAN_ENABLE_REAL_VLM") == "1"
            if real_vlm_enabled is None
            else real_vlm_enabled
        )
        self.model_cache_dir = model_cache_dir or os.environ.get("TAGAN_MODEL_CACHE_DIR")
        self.local_files_only = local_files_only
        self.load_error = ""

    @abstractmethod
    def load_model(self) -> None:
        """Load model resources, caching where possible."""

    @abstractmethod
    def analyze_image(self, image_path: str, prompt: str = "") -> ImageUnderstanding:
        """Return structured image understanding."""
