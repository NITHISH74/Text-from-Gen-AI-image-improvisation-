"""Phase 4 Auto-Fix Engine tests."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from tagan import TAGAN, fix
from tagan.auto_fix.policy_auto_fix import PolicyAutoFix
from tagan.auto_fix.engine import AutoFixEngine, fix_creative
from tagan.auto_fix.layout import LayoutOptimizer
from tagan.auto_fix.output import OutputGenerator
from tagan.auto_fix.planner import AutoFixPlanner
from tagan.auto_fix.text_utils import best_text_match, infer_prompt_copy, text_present
from tagan.auto_fix.text_reinsertion import SmartTextReinsertion
from tagan.auto_fix.text_removal import SmartTextRemoval
from tagan.auto_fix.text_repair import TextRepairEngine
from tagan.runtime.system_detector import SystemCapabilityReport


def _image(path: Path, text: str = "Frresh Start") -> Path:
    image = Image.new("RGB", (640, 320), "#f5f5f5")
    draw = ImageDraw.Draw(image)
    draw.text((60, 130), text, fill="#202020")
    image.save(path)
    return path


def _entry(text: str, confidence: float = 0.96) -> dict:
    return {
        "text": text,
        "confidence": confidence,
        "bbox": [[55.0, 125.0], [210.0, 125.0], [210.0, 158.0], [55.0, 158.0]],
    }


def _broken_report(image_path: str) -> dict:
    return {
        "image_path": image_path,
        "prompt": 'Poster with headline "Fresh Start"',
        "extracted_text": [_entry("Frresh Start")],
        "issues": [
            {
                "type": "spelling_mistake",
                "severity": "medium",
                "message": "Detected text is close to the requested copy but not exact.",
                "evidence": {"expected_text": "Fresh Start", "detected_text": "Frresh Start", "similarity": 0.91},
            }
        ],
        "suggestions": [],
        "scores": {
            "text_accuracy": 72,
            "prompt_alignment": 74,
            "readability": 96,
            "visual_quality": 88,
            "overall": 82,
        },
        "status": "review_required",
        "policy_validation": {
            "required_name": "Bright Pixel",
            "rules_compliance_score": 70,
            "issues": [
                {
                    "type": "required_disclaimer_missing",
                    "severity": "high",
                    "message": "Missing required disclaimer.",
                    "evidence": {"required_text": "Terms apply"},
                }
            ],
            "suggestions": [],
            "status": "review_required",
        },
    }


def _fixed_report(image_path: str) -> dict:
    report = _broken_report(image_path)
    report["extracted_text"] = [_entry("Fresh Start"), _entry("Terms apply", confidence=0.9)]
    report["issues"] = []
    report["scores"] = {
        "text_accuracy": 96,
        "prompt_alignment": 96,
        "readability": 94,
        "visual_quality": 88,
        "overall": 94,
    }
    report["status"] = "pass"
    report["policy_validation"] = {
        "required_name": "Bright Pixel",
        "rules_compliance_score": 100,
        "issues": [],
        "suggestions": [],
        "status": "pass",
    }
    return report


def _content_rules(path: Path) -> Path:
    path.write_text(
        json.dumps(
            {
                "required_name": "Bright Pixel",
                "required_disclaimers": ["Terms apply"],
                "allowed_required_terms": ["Bright Pixel"],
                "allowed_colors": ["#f5f5f5", "#202020"],
            }
        ),
        encoding="utf-8",
    )
    return path


def _capabilities() -> SystemCapabilityReport:
    return SystemCapabilityReport(
        os_name="Windows",
        platform="test",
        python_version="3.12",
        total_ram_gb=16,
        cuda_available=False,
        gpu_name=None,
        vram_gb=0,
        optional_packages={
            "torch": False,
            "transformers": False,
            "accelerate": False,
            "qwen_vl_utils": False,
            "safetensors": False,
        },
        cached_models={"florence": False, "qwen": False},
        model_cache_dir=None,
    )


def test_auto_fix_planner_categorizes_phase_1_2_3_issues() -> None:
    report = _broken_report("poster.png")
    vlm = {
        "issues": [
            {
                "type": "layout_dense_text",
                "severity": "medium",
                "message": "Layout is dense.",
                "evidence": {},
            }
        ]
    }

    plan = AutoFixPlanner().create_plan(
        phase_1_report=report,
        vlm_analysis=vlm,
        content_rules={"required_name": "Bright Pixel", "required_disclaimers": ["Terms apply"]},
    )

    categories = {fix["category"] for fix in plan["fixes"]}
    assert {"Text Errors", "Missing Disclaimer Issues", "Layout Issues"}.issubset(categories)
    assert any(fix["replacement_text"] == "Fresh Start" for fix in plan["fixes"])
    assert plan["confidence"] >= 0.8


def test_text_repair_splits_replacements_insertions_and_removals() -> None:
    fixes = [
        {
            "category": "Text Errors",
            "action": "replace_text",
            "issue_type": "spelling_mistake",
            "severity": "medium",
            "source": "phase_1",
            "message": "",
            "replacement_text": "Fresh Start",
            "confidence": 0.9,
            "evidence": {"detected_text": "Frresh Start"},
        },
        {
            "category": "Prompt Misalignment",
            "action": "remove_text",
            "issue_type": "irrelevant_text",
            "severity": "medium",
            "source": "phase_1",
            "message": "",
            "confidence": 0.8,
            "evidence": {"detected_text": "Wrong Copy"},
        },
        {
            "category": "Missing Disclaimer Issues",
            "action": "insert_text",
            "issue_type": "required_disclaimer_missing",
            "severity": "high",
            "source": "phase_2",
            "message": "",
            "replacement_text": "Terms apply",
            "confidence": 0.9,
            "evidence": {},
        },
    ]

    result = TextRepairEngine().repair(fixes)

    assert result.replacements[0]["replacement_text"] == "Fresh Start"
    assert result.removals[0]["action"] == "remove_text"
    assert result.insertions[0]["replacement_text"] == "Terms apply"


def test_policy_auto_fix_inserts_missing_disclaimer_and_formats_dates() -> None:
    fixes = [
        {
            "category": "Missing Disclaimer Issues",
            "action": "insert_text",
            "issue_type": "required_disclaimer_missing",
            "severity": "high",
            "source": "phase_2",
            "message": "",
            "confidence": 0.9,
            "evidence": {},
        },
        {
            "category": "Content Rules Issues",
            "action": "policy_correct",
            "issue_type": "offer_date_missing_or_invalid",
            "severity": "medium",
            "source": "phase_2",
            "message": "",
            "replacement_text": "June 30",
            "confidence": 0.82,
            "evidence": {},
        },
    ]

    result = PolicyAutoFix().normalize(fixes, {"required_disclaimers": ["Terms apply"]})

    assert result[0]["replacement_text"] == "Terms apply"
    assert result[1]["replacement_text"].startswith("06/30/")


def test_removal_and_reinsertion_modify_image_without_resizing(tmp_path: Path) -> None:
    path = _image(tmp_path / "poster.png")
    original = Image.open(path).convert("RGB")
    fix_item = {
        "category": "Text Errors",
        "action": "replace_text",
        "issue_type": "spelling_mistake",
        "severity": "medium",
        "source": "phase_1",
        "message": "",
        "replacement_text": "Fresh Start",
        "bbox": _entry("Frresh Start")["bbox"],
        "confidence": 0.9,
        "evidence": {"detected_text": "Frresh Start"},
    }

    removed = SmartTextRemoval().remove(original, [fix_item])
    inserted = SmartTextReinsertion(LayoutOptimizer()).insert(removed.image, [fix_item])

    assert inserted.image.size == original.size
    assert ImageChops.difference(original, inserted.image).getbbox() is not None
    assert inserted.applied[0]["replacement_text"] == "Fresh Start"


def test_fix_creative_runs_end_to_end_with_final_validation(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    image_path = _image(tmp_path / "poster.png")
    rules_path = _content_rules(tmp_path / "rules.json")

    def fake_analyze(image_path: str, *args, **kwargs) -> dict:
        if "tagan_fixed" in Path(image_path).stem:
            return _fixed_report(image_path)
        return _broken_report(image_path)

    monkeypatch.setattr("tagan.auto_fix.engine.analyze_creative", fake_analyze)

    result = fix_creative(
        str(image_path),
        'Poster with headline "Fresh Start"',
        rules_path=str(rules_path),
        enable_vlm_fallback=False,
    )

    assert Path(result["fixed_image"]).exists()
    assert result["original_score"] == 76
    assert result["fixed_score"] >= 94
    assert result["confidence"] >= 0.8
    assert result["report"]["phase_4_report"]["fixes_applied"]
    assert result["report"]["final_validation"]["status"] == "pass"


def test_public_fix_alias_and_tagan_fix_use_unified_pipeline(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    image_path = _image(tmp_path / "poster.png")

    def fake_analyze(image_path: str, *args, **kwargs) -> dict:
        return _fixed_report(image_path) if "tagan_fixed" in Path(image_path).stem else _broken_report(image_path)

    monkeypatch.setattr("tagan.auto_fix.engine.analyze_creative", fake_analyze)
    alias_result = fix(str(image_path), 'Poster with headline "Fresh Start"', enable_vlm_fallback=False)
    tagan_result = TAGAN(mode="core", capabilities=_capabilities()).fix(
        str(image_path),
        'Poster with headline "Fresh Start"',
    )

    assert alias_result["fixed_image"].endswith("_tagan_fixed.png")
    assert tagan_result["report"]["runtime"]["selected_mode"] == "core"


def test_lightweight_reliability_loop_is_stable(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    image_paths = [_image(tmp_path / f"poster_{index}.png") for index in range(10)]

    def fake_analyze(image_path: str, *args, **kwargs) -> dict:
        return _fixed_report(image_path) if "tagan_fixed" in Path(image_path).stem else _broken_report(image_path)

    monkeypatch.setattr("tagan.auto_fix.engine.analyze_creative", fake_analyze)
    results = [
        fix_creative(str(path), 'Poster with headline "Fresh Start"', enable_vlm_fallback=False)
        for path in image_paths
    ]

    assert len(results) == 10
    assert all(result["fixed_score"] >= result["original_score"] for result in results)
    assert sum(1 for result in results if Path(result["fixed_image"]).exists()) == 10


def test_prompt_copy_inference_and_matching_edges() -> None:
    assert infer_prompt_copy("50% OFF Sale Ends June 30") == ["50% OFF Sale Ends June 30"]
    assert infer_prompt_copy("Make it say 'Launch Now' and keep it clean") == ["Launch Now"]
    assert infer_prompt_copy("Poster with headline \"Fresh Start\"") == ["Fresh Start"]
    assert infer_prompt_copy("plain background") == []
    assert best_text_match("", [""])[1] == 1.0
    assert best_text_match("", ["Fresh"])[1] == 0.0
    assert best_text_match("Fresh", ["Fresh Start"])[1] == 1.0
    assert text_present("Fresh Start", ["Fresh", "Start"])


def test_planner_covers_prompt_policy_offer_and_unknown_branches() -> None:
    report = {
        **_broken_report("poster.png"),
        "prompt": "50% OFF Sale Ends June 30",
        "extracted_text": [_entry("Wrong Copy"), {**_entry("Frresh Start"), "text": "Frrsh Strt"}],
        "issues": [
            {"type": "irrelevant_text", "severity": "medium", "message": "", "evidence": {"detected_text": "Wrong Copy"}},
            {"type": "missing_expected_text", "severity": "high", "message": "", "evidence": {}},
            {"type": "spelling_mistake", "severity": "low", "message": "", "evidence": {"detected_text": "Frrsh Strt"}},
            {"type": "unreadable_text", "severity": "high", "message": "", "evidence": {}},
            {"type": "unknown_issue", "severity": "low", "message": "", "evidence": {}},
        ],
        "policy_validation": {
            "issues": [
                {"type": "forbidden_term", "severity": "critical", "message": "", "evidence": {"detected_text": ["Dark Corp"]}},
                {"type": "offer_price_missing_or_invalid", "severity": "medium", "message": "", "evidence": {"candidate_price": "$19.99"}},
                {"type": "offer_date_missing_or_invalid", "severity": "medium", "message": "", "evidence": {"candidate_date": "06/30/2026"}},
                {"type": "color_palette_mismatch", "severity": "low", "message": "", "evidence": {}},
                {"type": "unknown_policy_issue", "severity": "low", "message": "", "evidence": {}},
            ]
        },
    }

    plan = AutoFixPlanner().create_plan(
        phase_1_report=report,
        vlm_analysis={
            "issues": [
                {"type": "prompt_mismatch", "severity": "medium", "message": "", "evidence": {}},
                {"type": "unknown_vlm_issue", "severity": "low", "message": "", "evidence": {}},
            ]
        },
        content_rules={"required_name": "Bright Pixel", "required_disclaimers": [{"text": "Terms apply"}]},
    )

    actions = {fix["action"] for fix in plan["fixes"]}
    assert {"remove_text", "insert_text", "policy_correct", "layout_adjust"}.issubset(actions)
    assert any(fix.get("replacement_text") == "$19.99" for fix in plan["fixes"])
    assert any(fix.get("replacement_text") == "Bright Pixel" for fix in plan["fixes"])


def test_text_repair_fallback_branches() -> None:
    fixes = [
        {
            "category": "Text Errors",
            "action": "replace_text",
            "issue_type": "spelling_mistake",
            "severity": "medium",
            "source": "phase_1",
            "message": "",
            "confidence": 0.8,
            "evidence": {"expected_text": "Fresh Start"},
        },
        {
            "category": "Text Errors",
            "action": "policy_correct",
            "issue_type": "required_name_spelling",
            "severity": "medium",
            "source": "phase_2",
            "message": "",
            "confidence": 0.8,
            "evidence": {"token": "Frresh", "text": "Frresh Start"},
        },
        {
            "category": "Text Errors",
            "action": "policy_correct",
            "issue_type": "forbidden_term",
            "severity": "medium",
            "source": "phase_2",
            "message": "",
            "confidence": 0.8,
            "evidence": {},
        },
        {
            "category": "Prompt Misalignment",
            "action": "insert_text",
            "issue_type": "missing_expected_text",
            "severity": "high",
            "source": "phase_1",
            "message": "",
            "target_text": "Fresh Start",
            "confidence": 0.9,
            "evidence": {},
        },
        {
            "category": "Layout Issues",
            "action": "layout_adjust",
            "issue_type": "layout_dense_text",
            "severity": "medium",
            "source": "phase_3",
            "message": "",
            "confidence": 0.8,
            "evidence": {},
        },
    ]

    result = TextRepairEngine().repair(fixes, prompt="")

    assert result.replacements[0]["replacement_text"] == "Fresh Start"
    assert result.replacements[1]["replacement_text"]
    assert result.removals[0]["action"] == "remove_text"
    assert result.insertions[0]["replacement_text"] == "Fresh Start"
    assert result.layout_adjustments[0]["issue_type"] == "layout_dense_text"


def test_policy_auto_fix_edge_cases() -> None:
    fixes = [
        {
            "category": "Content Rules Issues",
            "action": "policy_correct",
            "issue_type": "forbidden_term",
            "severity": "critical",
            "source": "phase_2",
            "message": "",
            "confidence": 0.94,
            "evidence": {"detected_text": "Dark Corp"},
        },
        {
            "category": "Missing Disclaimer Issues",
            "action": "insert_text",
            "issue_type": "disclaimer_placement_invalid",
            "severity": "high",
            "source": "phase_2",
            "message": "",
            "confidence": 0.9,
            "evidence": {},
        },
        {
            "category": "Content Rules Issues",
            "action": "policy_correct",
            "issue_type": "offer_date_not_future",
            "severity": "medium",
            "source": "phase_2",
            "message": "",
            "confidence": 0.82,
            "evidence": {"detected_text": ["July 5, 2027"]},
        },
    ]

    result = PolicyAutoFix().normalize(
        fixes,
        {"required_name": "Bright Pixel", "required_disclaimers": "Terms apply"},
    )

    assert result[0]["replacement_text"] == "Bright Pixel"
    assert result[1]["replacement_text"] == "Terms apply"
    assert result[2]["replacement_text"] == "07/05/2027"


def test_output_generator_scoring_edges() -> None:
    applied = [
        {
            "action": "insert_text",
            "category": "Prompt Misalignment",
            "source_text": "",
            "replacement_text": "Fresh Start",
            "bbox": [],
            "confidence": 0.9,
            "artifact_risk": "low",
        }
    ]
    result = OutputGenerator().build(
        original_report={"scores": {"overall": "bad"}, "policy_validation": {"rules_compliance_score": "bad"}},
        fixed_report={"scores": {"overall": 20}},
        issues_found=[],
        fixes_applied=[],
        confidence=0.98765,
        fixed_image="fixed.png",
        unified_report={"unified_summary": "ok"},
    )
    improved = OutputGenerator().build(
        original_report={"scores": {"overall": 60}},
        fixed_report={"scores": {"overall": 62}},
        issues_found=[{"type": "x"}, {"type": "y"}],
        fixes_applied=applied,
        confidence=0.9,
        fixed_image="fixed.png",
        unified_report={},
    )

    assert result["original_score"] == 0
    assert result["report"]["phase_4_report"]["issue_resolution_rate"] == 1.0
    assert improved["fixed_score"] == 62
    assert improved["report"]["phase_4_report"]["issue_resolution_rate"] == 1.0


def test_rendering_and_layout_edge_cases(tmp_path: Path) -> None:
    image = Image.new("RGB", (160, 80), "#000000")
    bad_fix = {
        "category": "Text Errors",
        "action": "remove_text",
        "issue_type": "irrelevant_text",
        "severity": "medium",
        "source": "phase_1",
        "message": "",
        "bbox": [],
        "confidence": 0.8,
        "evidence": {},
    }
    assert SmartTextRemoval().remove(image, [bad_fix]).applied == []

    optimizer = LayoutOptimizer()
    rect = optimizer.placement(
        text="Fresh Start",
        image_size=image.size,
        existing_rects=[(20, 20, 140, 50), (20, 55, 140, 75)],
        preferred_rect=(20, 20, 140, 50),
    )
    inserted = SmartTextReinsertion(optimizer).insert(
        image,
        [
            {
                **bad_fix,
                "action": "insert_text",
                "category": "Missing Disclaimer Issues",
                "issue_type": "required_disclaimer_missing",
                "replacement_text": "Terms apply",
            }
        ],
        occupied=[rect],
    )

    assert inserted.applied[0]["bbox"]
    assert optimizer.font_size_for("Very Long Text That Must Shrink", (8, 8, 40, 22)) >= 8


def test_engine_vlm_analysis_can_be_stubbed(monkeypatch) -> None:
    class FakeManager:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def analyze(self, image_path: str, prompt: str, fallback_used: bool) -> dict:
            return {"issues": [], "adapter": self.kwargs["default_adapter"], "fallback_used": fallback_used}

    monkeypatch.setattr("tagan.vlm.vlm_manager.VLMManager", FakeManager)

    assert AutoFixEngine()._vlm_analysis(
        image_path="poster.png",
        prompt="Prompt",
        enabled=True,
        adapter="fake",
        real_vlm_enabled=False,
        model_cache_dir=None,
    ) == {"issues": [], "adapter": "fake", "fallback_used": False}
    assert AutoFixEngine()._vlm_analysis(
        image_path="poster.png",
        prompt="Prompt",
        enabled=False,
        adapter=None,
        real_vlm_enabled=False,
        model_cache_dir=None,
    ) is None
