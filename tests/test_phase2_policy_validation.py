"""Phase 2 content-rules validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

import tagan.core.analyzer as analyzer_module
from tagan import analyze_creative
from tagan.policy.color_validator import ColorValidator
from tagan.policy.disclaimer_validator import DisclaimerValidator
from tagan.policy.offer_validator import OfferValidator
from tagan.policy.rules import ContentRules, load_content_rules
from tagan.policy.text_validator import TextValidator
from tagan.policy.validator import PolicyValidator
from tagan.core.ocr import OCRResult


def _content_rules_data() -> dict:
    return {
        "required_name": "Bright Pixel",
        "allowed_required_terms": ["Bright Pixel", "BrightPixel"],
        "forbidden_terms": ["Dark Corp"],
        "required_disclaimers": ["Terms apply"],
        "allowed_colors": ["#1e6678", "#ffffff"],
        "offer_rules": {
            "required_fields": ["price", "date"],
            "allowed_formats": ["$X.XX", "MM/DD/YYYY"],
        },
        "date_rules": {"format": "MM/DD/YYYY", "future_only": True},
        "optional_secondary_copy": ["Glow all season"],
    }


@pytest.fixture()
def rules_file(tmp_path: Path) -> Path:
    path = tmp_path / "content_rules.json"
    path.write_text(json.dumps(_content_rules_data()), encoding="utf-8")
    return path


@pytest.fixture()
def allowed_color_image(tmp_path: Path) -> Path:
    path = tmp_path / "allowed_color.png"
    Image.new("RGB", (480, 280), "#1e6678").save(path)
    return path


@pytest.fixture()
def wrong_color_image(tmp_path: Path) -> Path:
    path = tmp_path / "wrong_color.png"
    Image.new("RGB", (480, 280), "#cc3333").save(path)
    return path


def _entry(
    text: str,
    confidence: float = 0.96,
    *,
    top: float = 10.0,
    bottom: float = 42.0,
    image_width: float = 480.0,
    image_height: float = 280.0,
) -> dict:
    return {
        "text": text,
        "confidence": confidence,
        "bbox": [[10.0, top], [210.0, top], [210.0, bottom], [10.0, bottom]],
        "image_width": image_width,
        "image_height": image_height,
    }


def _two_color_image(path: Path, left: str, right: str) -> Path:
    image = Image.new("RGB", (480, 280), left)
    right_pixel = Image.new("RGB", (1, 1), right).getpixel((0, 0))
    for x in range(240, 480):
        for y in range(280):
            image.putpixel((x, y), right_pixel)
    image.save(path)
    return path


def _hardening_rules_data(*, color_mode: str = "strict", color_tolerance: int | None = None) -> dict:
    tolerance = color_tolerance if color_tolerance is not None else (12 if color_mode == "strict" else 40)
    return {
        "required_name": "Bright Pixel",
        "allowed_required_terms": ["Bright Pixel", "BrightPixel"],
        "forbidden_terms": [{"text": "Dark Corp", "fuzzy": True}],
        "required_disclaimers": [
            {
                "text": "Terms apply",
                "required": True,
                "allowed_regions": ["footer", "lower_third"],
                "min_confidence": 0.65,
                "min_text_height_ratio": 0.015,
            }
        ],
        "allowed_colors": ["#1e6678", "#f0c84b", "#ffffff"],
        "color_mode": color_mode,
        "color_tolerance": tolerance,
        "max_non_allowed_color_ratio": 0.25,
        "neutral_colors_allowed": True,
        "offer_rules": {
            "required_fields": ["price", "date"],
            "allowed_formats": ["$X.XX", "MM/DD/YYYY"],
        },
        "date_rules": {"format": "MM/DD/YYYY", "future_only": True},
        "optional_secondary_copy": ["Glow all season"],
    }


def _hardening_rules(tmp_path: Path, *, color_mode: str = "strict", color_tolerance: int | None = None) -> Path:
    path = tmp_path / f"hardening_rules_{color_mode}.json"
    path.write_text(
        json.dumps(_hardening_rules_data(color_mode=color_mode, color_tolerance=color_tolerance)),
        encoding="utf-8",
    )
    return path


def _hardening_entries(disclaimer: dict | None = None, extra: list[dict] | None = None) -> list[dict]:
    entries = [
        _entry("Bright Pixel", top=20, bottom=55),
        _entry("Glow all season", top=82, bottom=110),
        _entry("$19.99", top=128, bottom=156),
        _entry("12/31/2099", top=174, bottom=202),
    ]
    entries.append(disclaimer or _entry("Terms apply", top=236, bottom=258))
    entries.extend(extra or [])
    return entries


def _valid_entries() -> list[dict]:
    return [
        _entry("Bright Pixel"),
        _entry("Glow all season"),
        _entry("$19.99"),
        _entry("12/31/2026"),
        _entry("Terms apply"),
    ]


def _context(image_path: Path, entries: list[dict]) -> dict:
    visible = [entry["text"] for entry in entries]
    combined = " ".join(visible)
    return {
        "image_path": str(image_path),
        "prompt": "Sale creative",
        "extracted_text": entries,
        "visible_text": visible,
        "combined_text": combined,
        "normalized_text": combined.lower(),
    }


def _stub_ocr(monkeypatch: pytest.MonkeyPatch, entries: list[dict], image_name: str) -> None:
    def fake_extract_text(image_path: str) -> OCRResult:
        assert Path(image_path).name == image_name
        return OCRResult(
            extracted_text=entries,
            engine="easyocr",
            average_confidence=0.96,
            low_confidence=False,
            vlm_fallback_recommended=False,
        )

    monkeypatch.setattr(analyzer_module, "extract_text", fake_extract_text)


def test_content_rules_load_missing_fields(tmp_path: Path) -> None:
    path = tmp_path / "minimal_rules.json"
    path.write_text(json.dumps({"required_name": "Bright Pixel"}), encoding="utf-8")

    rules = load_content_rules(str(path))

    assert rules.required_name == "Bright Pixel"
    assert rules.forbidden_terms == set()
    assert rules.required_disclaimers == set()
    assert rules.offer_rules.required_fields == set()


def test_text_validator_detects_misspelled_required_name(rules_file: Path, allowed_color_image: Path) -> None:
    rules = load_content_rules(str(rules_file))
    entries = [_entry("Brite Pixel"), _entry("Terms apply"), _entry("$19.99"), _entry("12/31/2026")]

    result = TextValidator(rules).run(_context(allowed_color_image, entries))

    assert result.status == "review_required"
    assert {issue.type for issue in result.issues} == {"required_name_spelling"}


def test_text_validator_detects_forbidden_term(rules_file: Path, allowed_color_image: Path) -> None:
    rules = load_content_rules(str(rules_file))
    entries = _valid_entries() + [_entry("Dark Corp")]

    result = TextValidator(rules).run(_context(allowed_color_image, entries))

    assert result.status == "fail"
    assert "forbidden_term" in {issue.type for issue in result.issues}


def test_disclaimer_validator_detects_missing_required_disclaimer(
    rules_file: Path,
    allowed_color_image: Path,
) -> None:
    rules = load_content_rules(str(rules_file))
    entries = [_entry("Bright Pixel"), _entry("Glow all season"), _entry("$19.99"), _entry("12/31/2026")]

    result = DisclaimerValidator(rules).run(_context(allowed_color_image, entries))

    assert result.status == "review_required"
    assert "required_disclaimer_missing" in {issue.type for issue in result.issues}


def test_offer_validator_detects_wrong_offer_text(rules_file: Path, allowed_color_image: Path) -> None:
    rules = load_content_rules(str(rules_file))
    entries = [_entry("Bright Pixel"), _entry("Only nineteen"), _entry("12/31/2026"), _entry("Terms apply")]

    result = OfferValidator(rules).run(_context(allowed_color_image, entries))

    assert result.status == "review_required"
    assert "offer_price_missing_or_invalid" in {issue.type for issue in result.issues}


def test_color_validator_detects_palette_mismatch(rules_file: Path, wrong_color_image: Path) -> None:
    rules = load_content_rules(str(rules_file))

    result = ColorValidator(rules).run(_context(wrong_color_image, _valid_entries()))

    assert result.status == "review_required"
    assert "color_palette_mismatch" in {issue.type for issue in result.issues}


def test_policy_validator_passes_correct_rules_image(rules_file: Path, allowed_color_image: Path) -> None:
    validator = PolicyValidator.from_path(str(rules_file))

    report = validator.validate(
        image_path=str(allowed_color_image),
        prompt="Bright Pixel sale creative",
        extracted_text=_valid_entries(),
    )

    assert report["required_name"] == "Bright Pixel"
    assert report["status"] == "pass"
    assert report["rules_compliance_score"] == 100
    assert report["issues"] == []


def test_policy_validator_fails_forbidden_competitor(rules_file: Path, allowed_color_image: Path) -> None:
    validator = PolicyValidator.from_path(str(rules_file))

    report = validator.validate(
        image_path=str(allowed_color_image),
        prompt="Bright Pixel sale creative",
        extracted_text=_valid_entries() + [_entry("Dark Corp")],
    )

    assert report["status"] == "fail"
    assert "forbidden_term" in {issue["type"] for issue in report["issues"]}


def test_analyze_creative_omits_policy_validation_without_rules(
    allowed_color_image: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ocr(monkeypatch, _valid_entries(), allowed_color_image.name)

    report = analyze_creative(str(allowed_color_image), 'Poster with headline "Bright Pixel"')

    assert "policy_validation" not in report
    assert {"image_path", "prompt", "extracted_text", "issues", "suggestions", "scores", "status"} == set(report)


def test_analyze_creative_includes_policy_validation_with_rules(
    rules_file: Path,
    allowed_color_image: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_ocr(monkeypatch, _valid_entries(), allowed_color_image.name)

    report = analyze_creative(
        str(allowed_color_image),
        'Bright Pixel sale creative with headline "Bright Pixel"',
        rules_path=str(rules_file),
    )

    assert "policy_validation" in report
    assert report["policy_validation"]["status"] == "pass"
    assert report["policy_validation"]["rules_compliance_score"] == 100


def test_analyze_creative_reports_policy_offer_failure(
    rules_file: Path,
    allowed_color_image: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entries = [_entry("Bright Pixel"), _entry("Glow all season"), _entry("Terms apply"), _entry("12/31/2026")]
    _stub_ocr(monkeypatch, entries, allowed_color_image.name)

    report = analyze_creative(
        str(allowed_color_image),
        'Bright Pixel sale creative with headline "Bright Pixel"',
        rules_path=str(rules_file),
    )

    assert report["policy_validation"]["status"] == "review_required"
    assert "offer_price_missing_or_invalid" in {
        issue["type"] for issue in report["policy_validation"]["issues"]
    }


def test_mixed_approved_and_unapproved_colors_fail(tmp_path: Path) -> None:
    rules_path = _hardening_rules(tmp_path)
    image_path = _two_color_image(tmp_path / "mixed_colors.png", "#1e6678", "#d93a32")

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(image_path),
        prompt="Color rule hardening",
        extracted_text=_hardening_entries(),
    )

    assert "color_palette_mismatch" in {issue["type"] for issue in report["issues"]}


def test_near_teal_unapproved_color_fails_in_strict_mode(tmp_path: Path) -> None:
    rules_path = _hardening_rules(tmp_path, color_mode="strict")
    image_path = _two_color_image(tmp_path / "near_teal_strict.png", "#258060", "#258060")

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(image_path),
        prompt="Color rule hardening",
        extracted_text=_hardening_entries(),
    )

    assert "color_palette_mismatch" in {issue["type"] for issue in report["issues"]}


def test_near_teal_unapproved_color_passes_in_tolerant_mode(tmp_path: Path) -> None:
    rules_path = _hardening_rules(tmp_path, color_mode="tolerant")
    image_path = _two_color_image(tmp_path / "near_teal_tolerant.png", "#258060", "#258060")

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(image_path),
        prompt="Color rule hardening",
        extracted_text=_hardening_entries(),
    )

    assert "color_palette_mismatch" not in {issue["type"] for issue in report["issues"]}
    assert report["status"] == "pass"


def test_disclaimer_wrong_region_fails(tmp_path: Path, allowed_color_image: Path) -> None:
    rules_path = _hardening_rules(tmp_path)
    entries = _hardening_entries(disclaimer=_entry("Terms apply", top=24, bottom=46))

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(allowed_color_image),
        prompt="Disclaimer placement hardening",
        extracted_text=entries,
    )

    assert "disclaimer_placement_invalid" in {issue["type"] for issue in report["issues"]}


def test_disclaimer_too_small_fails_legibility(tmp_path: Path, allowed_color_image: Path) -> None:
    rules_path = _hardening_rules(tmp_path)
    entries = _hardening_entries(disclaimer=_entry("Terms apply", top=252, bottom=254))

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(allowed_color_image),
        prompt="Disclaimer legibility hardening",
        extracted_text=entries,
    )

    assert "disclaimer_legibility_issue" in {issue["type"] for issue in report["issues"]}


def test_joined_forbidden_term_darkcorp_fails(tmp_path: Path, allowed_color_image: Path) -> None:
    rules_path = _hardening_rules(tmp_path)
    entries = _hardening_entries(extra=[_entry("DarkCorp", top=210, bottom=230)])

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(allowed_color_image),
        prompt="Forbidden term hardening",
        extracted_text=entries,
    )

    assert "forbidden_term" in {issue["type"] for issue in report["issues"]}


def test_hyphenated_forbidden_term_dark_corp_fails(tmp_path: Path, allowed_color_image: Path) -> None:
    rules_path = _hardening_rules(tmp_path)
    entries = _hardening_entries(extra=[_entry("dark-corp", top=210, bottom=230)])

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(allowed_color_image),
        prompt="Forbidden term hardening",
        extracted_text=entries,
    )

    assert "forbidden_term" in {issue["type"] for issue in report["issues"]}


def test_secondary_text_suppressed_for_higher_priority_issue(tmp_path: Path, allowed_color_image: Path) -> None:
    rules_path = _hardening_rules(tmp_path)
    entries = _hardening_entries(extra=[_entry("DarkCorp", top=210, bottom=230)])

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(allowed_color_image),
        prompt="Issue suppression hardening",
        extracted_text=entries,
    )

    issue_types = {issue["type"] for issue in report["issues"]}
    assert "forbidden_term" in issue_types
    assert "secondary_text_not_allowed" not in issue_types


def test_valid_rules_image_with_hardened_rules_passes(tmp_path: Path, allowed_color_image: Path) -> None:
    rules_path = _hardening_rules(tmp_path)

    report = PolicyValidator.from_path(str(rules_path)).validate(
        image_path=str(allowed_color_image),
        prompt="Valid hardened rules case",
        extracted_text=_hardening_entries(),
    )

    assert report["status"] == "pass"
    assert report["issues"] == []
