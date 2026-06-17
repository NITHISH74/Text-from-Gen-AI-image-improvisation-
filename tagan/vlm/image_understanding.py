"""Image-understanding orchestration."""

from __future__ import annotations

from tagan.vlm.schemas import ImageUnderstanding
from tagan.vlm.vlm_manager import VLMManager


class ImageUnderstandingExtractor:
    """Extract captions, objects, scene, text regions, and layout summaries."""

    def __init__(self, manager: VLMManager | None = None) -> None:
        self.manager = manager or VLMManager()

    def extract(self, image_path: str, prompt: str = "", adapter_name: str | None = None) -> ImageUnderstanding:
        return self.manager.get_adapter(adapter_name).analyze_image(image_path, prompt)

