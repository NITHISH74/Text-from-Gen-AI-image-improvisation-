"""CPU-first runtime backend selection tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

import tagan.core.analyzer as analyzer_module
from tagan import TAGAN
from tagan.core.ocr import OCRResult
from tagan.runtime.backend_selector import select_backend
from tagan.runtime.system_detector import SystemCapabilityReport
from tagan.vlm.unified_report import build_unified_report


def _capabilities(
    *,
    ram_gb: float = 32.0,
    cuda: bool = False,
    vram_gb: float = 0.0,
    packages: dict[str, bool] | None = None,
    cached: dict[str, bool] | None = None,
) -> SystemCapabilityReport:
    return SystemCapabilityReport(
        os_name="Windows",
        platform="test-platform",
        python_version="3.12.0",
        total_ram_gb=ram_gb,
        cuda_available=cuda,
        gpu_name="Test GPU" if cuda else None,
        vram_gb=vram_gb,
        optional_packages=packages
        or {
            "torch": True,
            "transformers": True,
            "accelerate": True,
            "qwen_vl_utils": True,
            "safetensors": True,
        },
        cached_models=cached or {"florence": True, "qwen": True},
        model_cache_dir=None,
    )


def _ocr_entry(text: str = "Fresh Start") -> dict:
    return {
        "text": text,
        "confidence": 0.97,
        "bbox": [[10.0, 10.0], [100.0, 10.0], [100.0, 40.0], [10.0, 40.0]],
    }


def _stub_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_extract_text(image_path: str) -> OCRResult:
        return OCRResult(
            extracted_text=[_ocr_entry()],
            engine="easyocr",
            average_confidence=0.97,
            low_confidence=False,
            vlm_fallback_recommended=False,
        )

    monkeypatch.setattr(analyzer_module, "extract_text", fake_extract_text)


def test_cpu_only_auto_selects_core() -> None:
    selection = select_backend("auto", _capabilities(cuda=False, vram_gb=0))

    assert selection.selected_mode == "core"
    assert not selection.vlm_enabled
    assert selection.adapter == "heuristic"


def test_low_ram_selects_core_even_with_gpu() -> None:
    selection = select_backend("auto", _capabilities(ram_gb=12, cuda=True, vram_gb=8))

    assert selection.selected_mode == "core"
    assert selection.fallback_reason == "System RAM is below 16 GB; using core CPU OCR/rules backend."


def test_gpu_with_8gb_vram_selects_lightweight_when_available() -> None:
    selection = select_backend("auto", _capabilities(cuda=True, vram_gb=8))

    assert selection.selected_mode == "lightweight"
    assert selection.vlm_enabled
    assert selection.adapter == "florence"


def test_gpu_with_16gb_vram_selects_advanced_when_available() -> None:
    selection = select_backend("auto", _capabilities(cuda=True, vram_gb=16))

    assert selection.selected_mode == "advanced"
    assert selection.vlm_enabled
    assert selection.adapter == "qwen"


def test_unavailable_requested_backend_falls_back_with_warning() -> None:
    capabilities = _capabilities(
        cuda=True,
        vram_gb=16,
        packages={"torch": False, "transformers": False, "accelerate": False, "qwen_vl_utils": False, "safetensors": False},
        cached={"florence": False, "qwen": False},
    )

    with pytest.warns(RuntimeWarning, match="advanced backend is unavailable"):
        tagan = TAGAN(mode="advanced", capabilities=capabilities)

    assert tagan.backend.selected_mode == "core"
    assert not tagan.backend.vlm_enabled


def test_tagan_auto_works_without_vlm_dependencies(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "poster.png"
    Image.new("RGB", (320, 180), "#ffffff").save(image_path)
    _stub_ocr(monkeypatch)
    capabilities = _capabilities(
        cuda=False,
        packages={"torch": False, "transformers": False, "accelerate": False, "qwen_vl_utils": False, "safetensors": False},
        cached={"florence": False, "qwen": False},
    )

    tagan = TAGAN(mode="auto", capabilities=capabilities)
    report = tagan.analyze(str(image_path), 'Poster with headline "Fresh Start"')

    assert report["status"] in {"pass", "review_required"}
    assert report["runtime"] == {
        "requested_mode": "auto",
        "selected_mode": "core",
        "vlm_enabled": False,
        "adapter": "heuristic",
        "fallback_reason": "CUDA is unavailable; using core CPU OCR/rules backend.",
    }


def test_tagan_core_report_includes_runtime_metadata(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "poster.png"
    Image.new("RGB", (320, 180), "#ffffff").save(image_path)
    _stub_ocr(monkeypatch)

    tagan = TAGAN(mode="core", capabilities=_capabilities(cuda=True, vram_gb=16))
    report = tagan.analyze(str(image_path), 'Poster with headline "Fresh Start"')

    assert report["runtime"]["requested_mode"] == "core"
    assert report["runtime"]["selected_mode"] == "core"
    assert not report["runtime"]["vlm_enabled"]


def test_unified_report_can_include_runtime_metadata() -> None:
    runtime = {
        "requested_mode": "auto",
        "selected_mode": "core",
        "vlm_enabled": False,
        "adapter": "heuristic",
        "fallback_reason": "",
    }

    report = build_unified_report(
        phase_1_report={
            "image_path": "poster.png",
            "prompt": "Poster",
            "extracted_text": [],
            "issues": [],
            "suggestions": [],
            "scores": {
                "text_accuracy": 100,
                "prompt_alignment": 100,
                "readability": 100,
                "visual_quality": 100,
                "overall": 100,
            },
            "status": "pass",
        },
        vlm_analysis=None,
        runtime_metadata=runtime,
    )

    assert report["runtime"] == runtime
    assert "Runtime mode: core" in report["unified_summary"]


def test_importing_tagan_does_not_import_heavy_vlm_modules() -> None:
    code = (
        "import json, sys; import tagan; "
        "print(json.dumps({name: name in sys.modules for name in ['torch', 'transformers', 'qwen_vl_utils']}))"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        check=True,
        capture_output=True,
        text=True,
    )

    loaded = json.loads(result.stdout)
    assert loaded == {"torch": False, "transformers": False, "qwen_vl_utils": False}
