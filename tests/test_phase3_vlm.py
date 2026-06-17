"""Phase 3 VLM Intelligence Layer tests."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from tagan.core.ocr import OCRResult
from tagan.schemas.report_schema import ExtractedText
from tagan.vlm.base_vlm import BaseVLM
from tagan.vlm.layout_validator import LayoutValidator
from tagan.vlm.object_validator import ObjectValidator
from tagan.vlm.prompt_alignment import PromptAlignmentValidator
from tagan.vlm.scene_validator import SceneValidator
from tagan.vlm.schemas import ImageUnderstanding
from tagan.vlm.unified_report import build_unified_report
from tagan.vlm.vlm_manager import VLMManager


class FakeVLM(BaseVLM):
    model_name = "fake-vlm"

    def load_model(self) -> None:
        return None

    def analyze_image(self, image_path: str, prompt: str = "") -> ImageUnderstanding:
        return {
            "caption": "A luxury shoe advertisement with a prominent logo and discount badge.",
            "objects": ["shoe", "logo", "discount badge"],
            "scene": "luxury advertising scene",
            "text_regions": [{"content": "SALE 20%", "position": "top", "confidence": 0.8}],
            "layout": {
                "title_position": "top",
                "text_density": 0.35,
                "visual_balance": 0.8,
                "disclaimer_placement": "footer",
                "logo_placement": "prominent",
            },
        }


class MismatchVLM(FakeVLM):
    model_name = "mismatch-vlm"

    def analyze_image(self, image_path: str, prompt: str = "") -> ImageUnderstanding:
        result = super().analyze_image(image_path, prompt)
        result["objects"] = ["market stall"]
        result["scene"] = "cheap discount market"
        result["layout"] = {
            "title_position": "scattered",
            "text_density": 0.9,
            "visual_balance": 0.2,
            "disclaimer_placement": "missing",
            "logo_placement": "missing",
        }
        return result


def _image(tmp_path: Path) -> Path:
    path = tmp_path / "creative.png"
    Image.new("RGB", (320, 180), "#1e6678").save(path)
    return path


def _manager(adapter: type[BaseVLM] = FakeVLM) -> VLMManager:
    manager = VLMManager(default_adapter="fake")
    manager.register_adapter("fake", adapter)
    manager.register_adapter("alternate", MismatchVLM)
    return manager


def test_object_validation_detects_expected_objects(tmp_path: Path) -> None:
    understanding = _manager().get_adapter("fake").analyze_image(str(_image(tmp_path)), "Luxury shoe ad")

    result = ObjectValidator().validate("Luxury shoe ad with discount badge", understanding)

    assert result.score == 100
    assert result.issues == []


def test_object_validation_flags_missing_objects(tmp_path: Path) -> None:
    understanding = _manager(MismatchVLM).get_adapter("fake").analyze_image(str(_image(tmp_path)), "Luxury shoe ad")

    result = ObjectValidator().validate("Luxury shoe ad with product logo", understanding)

    assert result.score < 100
    assert "missing_object" in {issue["type"] for issue in result.issues}


def test_prompt_alignment_scores_matching_and_mismatched_prompts(tmp_path: Path) -> None:
    understanding = _manager().get_adapter("fake").analyze_image(str(_image(tmp_path)), "Luxury shoe ad")

    matching = PromptAlignmentValidator().validate("luxury shoe logo", understanding)
    mismatched = PromptAlignmentValidator().validate("family food restaurant", understanding)

    assert matching.score > mismatched.score
    assert "prompt_mismatch" in {issue["type"] for issue in mismatched.issues}


def test_scene_validation_detects_context_mismatch(tmp_path: Path) -> None:
    understanding = _manager(MismatchVLM).get_adapter("fake").analyze_image(str(_image(tmp_path)), "Luxury watch ad")

    result = SceneValidator().validate("Luxury watch advertisement", understanding)

    assert result.score < 100
    assert "missing_context" in {issue["type"] for issue in result.issues}


def test_layout_validation_flags_dense_unbalanced_layout(tmp_path: Path) -> None:
    understanding = _manager(MismatchVLM).get_adapter("fake").analyze_image(str(_image(tmp_path)), "Sale poster")

    result = LayoutValidator().validate(understanding)

    assert result.score < 100
    assert {"layout_dense_text", "layout_unbalanced", "title_position_unclear"}.issubset(
        {issue["type"] for issue in result.issues}
    )


def test_vlm_fallback_routing_threshold_and_merging(tmp_path: Path) -> None:
    manager = _manager()
    weak_ocr = OCRResult(
        extracted_text=[{"text": "SALE 20%", "confidence": 0.3, "bbox": []}],
        engine="easyocr",
        average_confidence=0.3,
        low_confidence=True,
        vlm_fallback_recommended=True,
    )

    assert manager.should_use_vlm(weak_ocr)
    analysis = manager.analyze(str(_image(tmp_path)), "Luxury shoe ad", fallback_used=True)
    merged = manager.merge_ocr_with_vlm(weak_ocr, analysis)

    assert merged.engine == "easyocr+vlm"
    assert [entry["text"] for entry in merged.extracted_text].count("SALE 20%") == 1


def test_vlm_fallback_not_used_when_ocr_confident() -> None:
    manager = _manager()
    strong_ocr = OCRResult(
        extracted_text=[{"text": "SALE 20%", "confidence": 0.95, "bbox": []}],
        engine="easyocr",
        average_confidence=0.95,
        low_confidence=False,
        vlm_fallback_recommended=False,
    )

    assert not manager.should_use_vlm(strong_ocr)


def test_adapter_switching(tmp_path: Path) -> None:
    manager = _manager()

    fake = manager.analyze(str(_image(tmp_path)), "Luxury shoe ad", adapter_name="fake")
    alternate = manager.analyze(str(_image(tmp_path)), "Luxury shoe ad", adapter_name="alternate")

    assert fake["adapter"] == "fake-vlm"
    assert alternate["adapter"] == "mismatch-vlm"
    assert fake["scene"] != alternate["scene"]


def test_unified_report_generation() -> None:
    phase_1_report = {
        "image_path": "sample.png",
        "prompt": "Luxury shoe ad",
        "extracted_text": [],
        "issues": [],
        "suggestions": [],
        "scores": {"text_accuracy": 100, "prompt_alignment": 100, "readability": 100, "visual_quality": 100, "overall": 100},
        "status": "pass",
        "policy_validation": {
            "required_name": "Bright Pixel",
            "rules_compliance_score": 100,
            "issues": [],
            "suggestions": [],
            "status": "pass",
        },
    }
    vlm_analysis = {
        "caption": "A luxury shoe advertisement.",
        "objects": ["shoe"],
        "scene": "luxury advertising scene",
        "text_regions": [],
        "layout": {
            "title_position": "top",
            "text_density": 0.2,
            "visual_balance": 0.9,
            "disclaimer_placement": "footer",
            "logo_placement": "prominent",
        },
        "prompt_alignment_score": 100,
        "object_validation_score": 100,
        "layout_score": 100,
        "scene_alignment_score": 100,
        "issues": [],
        "suggestions": [],
        "adapter": "fake-vlm",
        "fallback_used": True,
    }

    report = build_unified_report(phase_1_report=phase_1_report, vlm_analysis=vlm_analysis)

    assert set(report) == {"phase_1_report", "phase_2_report", "vlm_analysis", "unified_summary"}
    assert report["phase_2_report"]["required_name"] == "Bright Pixel"
    assert "VLM fallback used" in report["unified_summary"]

