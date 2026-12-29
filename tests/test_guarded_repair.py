"""Behavioral checks for guarded repair, score validation and model consensus."""

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from tagan.auto_fix import engine, safe_render
from tagan.auto_fix.acceptance import assess
from tagan.auto_fix.layout import rect_to_bbox
from tagan.auto_fix.planner import AutoFixPlanner
from tagan.core.ocr import OCRResult
from tagan.vlm.vlm_manager import VLMManager, _confidence


def report(text="", score=70):
    return {
        "prompt": 'Headline "SUMMER"',
        "extracted_text": [{"text": text, "confidence": 0.98, "bbox": []}] if text else [],
        "issues": [],
        "suggestions": [],
        "status": "review_required",
        "scores": dict(
            overall=score, text_accuracy=score, visual_quality=80, readability=80, prompt_alignment=score
        ),
    }


def test_duplicate_plans_prefer_localized_replacement():
    insert = dict(action="insert_text", replacement_text="Cafe Sale", issue_type="missing_expected_text")
    replace = dict(
        insert, action="replace_text", replacement_text="CAFE  SALE", bbox=rect_to_bbox((5, 10, 60, 30))
    )
    assert AutoFixPlanner()._dedupe_plan([insert, replace, insert]) == [replace]


@pytest.mark.parametrize(
    "after,decision",
    [("SUMMER", "accepted"), ("SUMMER SUMMER", "rolled_back"), ("WRONG", "rolled_back")],
)
def test_publication_decision(tmp_path, monkeypatch, after, decision):
    source = tmp_path / "source.png"
    output = tmp_path / "fixed.png"
    Image.new("RGB", (512, 240), "white").save(source)
    baseline = source.read_bytes()
    reports = iter([report(), report(after, 98)])
    monkeypatch.setattr(engine, "analyze_creative", lambda *a, **kw: next(reports))
    result = engine.fix_creative(
        str(source), report()["prompt"], output_path=str(output), enable_vlm_fallback=False
    )
    detail = result["report"]["phase_4_report"]
    assert detail["decision"] == decision
    assert source.read_bytes() == baseline
    if decision == "rolled_back":
        assert output.read_bytes() == baseline
        assert not result["fixes_applied"] and result["fixed_score"] == 70
        assert result["report"]["final_validation"]["extracted_text"] == []
    else:
        assert output.read_bytes() != baseline and len(result["fixes_applied"]) == 1


def test_score_cannot_hide_collateral_damage(tmp_path):
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    image = Image.new("RGB", (100, 100), "white")
    image.save(a)
    image.putpixel((99, 99), (0, 0, 0))
    image.save(b)
    applied = [
        dict(
            action="insert_text",
            bbox=rect_to_bbox((2, 3, 12, 20)),
            source_text="",
            replacement_text="SUMMER",
        )
    ]
    changed = report("SUMMER", 100)
    changed["scores"]["visual_quality"] = 50
    reasons = assess(report("Credits"), changed, applied, ["SUMMER"], a, b)
    assert {"unrelated_copy_lost", "outside_edit_region", "visual_quality_regressed"} <= set(reasons)


def test_protected_bands_and_textured_artwork():
    blank = np.full((160, 300, 3), 255, np.uint8)
    zones = [(10, 0, 290, 50), (10, 110, 290, 160)]
    assert safe_render.free_slot(blank, zones, False) is None
    blank[::5, ::5] = 0
    assert safe_render.free_slot(blank, [], False) is None


@pytest.mark.parametrize("inpaint", [False, True])
def test_recover_ink_and_preserve_surroundings(inpaint):
    source = Image.new("RGB", (300, 100), "#eeeedd")
    ImageDraw.Draw(source).text((45, 25), "SUMMR", font=ImageFont.load_default(34), fill="#901010")
    original = np.asarray(source)
    out = safe_render.restore(original, rect_to_bbox((40, 20, 240, 75)), "SUMMR", "SUMMER", inpaint)
    assert out is not None
    fixed = np.asarray(out)
    assert np.array_equal(original[:20], fixed[:20])
    assert np.any(original != fixed)
    assert np.any((fixed[:, :, 0] > 100) & (fixed[:, :, 1] < 40))


@pytest.mark.parametrize(
    "confidence,expected", [(99, 0.99), ("High", 0.8), ("Low", 0.25), (float("nan"), 0), (101, 0)]
)
def test_model_units(confidence, expected):
    assert _confidence(confidence) == expected


def test_consensus_requires_pixels_and_blocks_phantom_letter():
    manager = VLMManager()
    empty = OCRResult([], "easyocr", 0, True, True)
    evidence = OCRResult(
        [dict(text="Summer", confidence=0.88, bbox=rect_to_bbox((2, 3, 50, 20)))],
        "easyocr",
        0.88,
        False,
        False,
    )
    analysis = dict(
        caption='The sign says "Summer"',
        text_regions=[dict(content="S", confidence=0.95), dict(content="False read", confidence=1)],
    )
    assert not manager.merge_ocr_with_vlm(empty, analysis, verification=empty).extracted_text
    merged = manager.merge_ocr_with_vlm(empty, analysis, verification=evidence)
    assert [e["text"] for e in merged.extracted_text] == ["Summer"]
    assert merged.extracted_text[0]["bbox"] == evidence.extracted_text[0]["bbox"]


def test_busy_image_with_empty_ocr_is_not_an_empty_canvas():
    rng = np.random.default_rng(42)
    pixels = rng.integers(0, 255, (240, 420, 3), dtype=np.uint8)
    pixels[:60] = 250
    from tagan.auto_fix.text_repair import TextRepairResult
    from tagan.auto_fix.text_reinsertion import SmartTextReinsertion

    plan = TextRepairResult(
        insertions=[
            dict(
                action="insert_text",
                issue_type="missing_expected_text",
                replacement_text="SALE",
                confidence=0.95,
                category="Prompt Misalignment",
            )
        ]
    )
    _, applied, skipped = safe_render.render(
        Image.fromarray(pixels), None, plan, report(), ["SALE"], None, False, SmartTextReinsertion()
    )
    assert not applied and skipped == ["uncertain_absence"]


def test_rotate_back_into_the_original_quadrilateral():
    import cv2

    src = Image.new("RGB", (200, 55), "white")
    ImageDraw.Draw(src).text((8, 6), "SUMMR", font=ImageFont.load_default(30), fill="black")
    points = np.float32([[30, 65], [230, 27], [240, 82], [40, 120]])
    matrix = cv2.getPerspectiveTransform(np.float32([[0, 0], [199, 0], [199, 54], [0, 54]]), points)
    pixels = cv2.warpPerspective(np.asarray(src), matrix, (300, 170), borderValue=(255, 255, 255))
    fixed = safe_render.restore(pixels, points, "SUMMR", "SUMMER", True)
    assert fixed is not None
    change = np.any(np.asarray(fixed) != pixels, axis=2)
    protected = np.zeros(change.shape, np.uint8)
    cv2.fillConvexPoly(protected, points.astype(np.int32), 1)
    assert change.any() and not change[protected == 0].any()


def test_model_disagreement_does_not_stack_detections():
    manager = VLMManager()
    box = rect_to_bbox((10, 20, 100, 60))
    old = OCRResult([dict(text="SALE", bbox=box, confidence=0.45)], "easyocr", 0.45, True, True)
    other = OCRResult([dict(text="SAVE", bbox=box, confidence=0.98)], "easyocr", 0.98, False, False)
    analysis = {"text_regions": [{"content": "SAVE", "confidence": 99}]}
    result = manager.merge_ocr_with_vlm(old, analysis, verification=other)
    assert result.extracted_text == old.extracted_text
