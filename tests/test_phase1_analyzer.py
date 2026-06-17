"""End-to-end Phase 1 tests using generated images and deterministic OCR."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

import tagan.core.analyzer as analyzer_module
from tagan import analyze_creative
from tagan.core.ocr import OCRResult
from tagan.utils.image_loader import ImageLoadError


REQUIRED_PROJECT_FILES = [
    "tagan/__init__.py",
    "tagan/core/analyzer.py",
    "tagan/core/ocr.py",
    "tagan/core/validator.py",
    "tagan/core/scoring.py",
    "tagan/schemas/report_schema.py",
    "tagan/utils/image_loader.py",
    "examples/phase1_demo.py",
    "requirements.txt",
    "README.md",
]
REQUIRED_REPORT_KEYS = {
    "image_path",
    "prompt",
    "extracted_text",
    "issues",
    "suggestions",
    "scores",
    "status",
}
REQUIRED_SCORE_KEYS = {"text_accuracy", "prompt_alignment", "readability", "visual_quality", "overall"}


def _make_image(path: Path, text: str | None, *, low_contrast: bool = False) -> Path:
    background = (245, 245, 245)
    foreground = (235, 235, 235) if low_contrast else (20, 20, 20)
    image = Image.new("RGB", (640, 320), background)
    if text:
        draw = ImageDraw.Draw(image)
        draw.text((60, 130), text, fill=foreground)
    image.save(path)
    return path


@pytest.fixture()
def sample_images(tmp_path: Path) -> dict[str, Path]:
    return {
        "clean_correct": _make_image(tmp_path / "clean_correct.png", "Fresh Start"),
        "spelling_mistake": _make_image(tmp_path / "spelling_mistake.png", "Frresh Start"),
        "no_text": _make_image(tmp_path / "no_text.png", None),
        "low_contrast": _make_image(tmp_path / "low_contrast.png", "SALE NOW", low_contrast=True),
        "prompt_mismatch": _make_image(tmp_path / "prompt_mismatch.png", "Wrong Copy"),
    }


def _ocr_entry(text: str, confidence: float) -> dict:
    return {
        "text": text,
        "confidence": confidence,
        "bbox": [[10.0, 10.0], [100.0, 10.0], [100.0, 40.0], [10.0, 40.0]],
    }


def _stub_ocr(monkeypatch: pytest.MonkeyPatch, mapping: dict[str, OCRResult]) -> None:
    def fake_extract_text(image_path: str) -> OCRResult:
        return mapping[Path(image_path).name]

    monkeypatch.setattr(analyzer_module, "extract_text", fake_extract_text)


def _assert_report_shape(report: dict) -> None:
    assert set(report) == REQUIRED_REPORT_KEYS
    assert isinstance(report["image_path"], str)
    assert isinstance(report["prompt"], str)
    assert isinstance(report["extracted_text"], list)
    assert isinstance(report["issues"], list)
    assert isinstance(report["suggestions"], list)
    assert set(report["scores"]) == REQUIRED_SCORE_KEYS
    assert report["status"] in {"pass", "review_required", "fail"}
    json.dumps(report)


def _issue_types(report: dict) -> set[str]:
    return {issue["type"] for issue in report["issues"]}


def test_required_project_structure_exists() -> None:
    missing = [file_path for file_path in REQUIRED_PROJECT_FILES if not Path(file_path).exists()]
    assert missing == []


def test_analyzer_runs_clean_correct_text(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "clean_correct.png": OCRResult(
                extracted_text=[_ocr_entry("Fresh Start", 0.97)],
                engine="easyocr",
                average_confidence=0.97,
                low_confidence=False,
                vlm_fallback_recommended=False,
            )
        },
    )

    report = analyze_creative(str(sample_images["clean_correct"]), 'Poster with headline "Fresh Start"')

    _assert_report_shape(report)
    assert report["extracted_text"][0]["text"] == "Fresh Start"
    assert report["issues"] == []
    assert report["suggestions"] == []
    assert report["status"] == "pass"
    assert report["scores"]["overall"] >= 90


def test_analyzer_detects_spelling_mistake(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "spelling_mistake.png": OCRResult(
                extracted_text=[_ocr_entry("Frresh Start", 0.95)],
                engine="easyocr",
                average_confidence=0.95,
                low_confidence=False,
                vlm_fallback_recommended=False,
            )
        },
    )

    report = analyze_creative(str(sample_images["spelling_mistake"]), 'Poster with headline "Fresh Start"')

    _assert_report_shape(report)
    assert "spelling_mistake" in _issue_types(report)
    assert report["status"] == "review_required"


def test_analyzer_accepts_no_text_when_prompt_requests_no_text(
    sample_images: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "no_text.png": OCRResult(
                extracted_text=[],
                engine="easyocr",
                average_confidence=0.0,
                low_confidence=True,
                vlm_fallback_recommended=True,
            )
        },
    )

    report = analyze_creative(str(sample_images["no_text"]), "Minimal background with no text")

    _assert_report_shape(report)
    assert report["extracted_text"] == []
    assert report["issues"] == []
    assert report["status"] == "pass"


def test_analyzer_detects_low_contrast_unreadable_text(
    sample_images: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "low_contrast.png": OCRResult(
                extracted_text=[_ocr_entry("SALE NOW", 0.22)],
                engine="easyocr",
                average_confidence=0.22,
                low_confidence=True,
                vlm_fallback_recommended=True,
            )
        },
    )

    report = analyze_creative(str(sample_images["low_contrast"]), 'Poster with headline "SALE NOW"')

    _assert_report_shape(report)
    assert "unreadable_text" in _issue_types(report)
    assert report["status"] in {"review_required", "fail"}
    assert report["scores"]["readability"] < 50


def test_analyzer_detects_prompt_mismatch(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "prompt_mismatch.png": OCRResult(
                extracted_text=[_ocr_entry("Wrong Copy", 0.93)],
                engine="easyocr",
                average_confidence=0.93,
                low_confidence=False,
                vlm_fallback_recommended=False,
            )
        },
    )

    report = analyze_creative(str(sample_images["prompt_mismatch"]), 'Poster with headline "Fresh Start"')

    _assert_report_shape(report)
    assert {"missing_expected_text", "irrelevant_text"}.issubset(_issue_types(report))
    assert report["status"] == "fail"


def test_invalid_image_path_raises_image_load_error() -> None:
    with pytest.raises(ImageLoadError, match="does not exist"):
        analyze_creative("missing-file.png", "Any prompt")


def test_empty_prompt_does_not_crash(sample_images: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "clean_correct.png": OCRResult(
                extracted_text=[_ocr_entry("Fresh Start", 0.97)],
                engine="easyocr",
                average_confidence=0.97,
                low_confidence=False,
                vlm_fallback_recommended=False,
            )
        },
    )

    report = analyze_creative(str(sample_images["clean_correct"]), "")

    _assert_report_shape(report)
    assert report["prompt"] == ""
    assert report["status"] in {"pass", "review_required"}


def test_unsupported_file_type_raises_image_load_error(tmp_path: Path) -> None:
    bad_file = tmp_path / "not_an_image.txt"
    bad_file.write_text("this is not an image", encoding="utf-8")

    with pytest.raises(ImageLoadError, match="Could not load image with Pillow"):
        analyze_creative(str(bad_file), "Any prompt")


def test_ocr_returns_empty_text_for_expected_prompt(
    sample_images: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ocr(
        monkeypatch,
        {
            "no_text.png": OCRResult(
                extracted_text=[],
                engine="easyocr",
                average_confidence=0.0,
                low_confidence=True,
                vlm_fallback_recommended=True,
            )
        },
    )

    report = analyze_creative(str(sample_images["no_text"]), 'Poster with headline "Fresh Start"')

    _assert_report_shape(report)
    assert {"unreadable_text", "missing_expected_text"}.issubset(_issue_types(report))
    assert report["status"] == "fail"
