"""Regression checks for output safety, optional OCR, VLM and image repair."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image, ImageDraw

import tagan
from tagan.auto_fix import engine
from tagan.auto_fix.text_removal import SmartTextRemoval
from tagan.core import analyzer, ocr
from tagan.policy.rules import load_content_rules
from tagan.vlm import vlm_manager as vlm


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    image = tmp_path / "poster.png"
    Image.new("RGBA", (200, 120), (100, 125, 140, 130)).save(image)
    monkeypatch.setattr(analyzer, "extract_text", lambda *a, **k: ocr.OCRResult([], "easyocr", 0, True, True))
    return image


def test_protect_original_and_alias(source):
    alias = source.with_name("linked.png")
    os.link(source, alias)
    before = source.read_bytes()
    for output in (source, alias):
        with pytest.raises(ValueError, match="source"):
            tagan.fix(str(source), "", output_path=str(output), overwrite=True)
    assert source.read_bytes() == before


def test_collision_and_transparency(source):
    def run(**kwargs):
        return tagan.fix(str(source), "", enable_vlm_fallback=False, **kwargs)
    first = Path(run()["fixed_image"])
    second = Path(run()["fixed_image"])
    assert first != second and first.exists()
    with Image.open(second) as image:
        assert image.getchannel("A").getextrema() == (130, 130)
    with pytest.raises(FileExistsError):
        run(output_path=str(first))
    replaced = run(output_path=str(first), overwrite=True)
    assert replaced["report"]["final_validation"]["image_path"] == str(first)


@pytest.mark.parametrize("failure", ["save", "validation"])
def test_no_partial_output(source, monkeypatch, failure):
    dest = source.with_name("existing.png")
    dest.write_bytes(b"keep")
    if failure == "save":
        monkeypatch.setattr(Image.Image, "save", Mock(side_effect=OSError("save")))
    else:
        def analyze(path, *a, **kw):
            if Path(path) != source:
                raise OSError("validation")
            return analyzer.analyze_creative(path, *a, **kw)
        monkeypatch.setattr(engine, "analyze_creative", analyze)
    with pytest.raises(OSError, match=failure):
        tagan.fix(str(source), "", output_path=str(dest), overwrite=True, enable_vlm_fallback=False)
    assert dest.read_bytes() == b"keep"
    assert set(source.parent.iterdir()) == {source, dest}


@pytest.mark.parametrize("value,expected", [(0, (0, 0)), (None, (40, .25)), (1, (1, 1))])
def test_limits(tmp_path, value, expected):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps({"color_tolerance": value, "max_non_allowed_color_ratio": value}))
    rules = load_content_rules(str(path))
    assert (rules.color_tolerance, rules.max_non_allowed_color_ratio) == expected


def test_local_ocr_mapping(source, monkeypatch):
    reader = Mock()
    reader.readtext.return_value = [([[3, 6], [300, 90]], " Musée ", .98)]
    build = Mock(return_value=reader)
    monkeypatch.setattr(ocr, "_build_reader", build)
    result = ocr.extract_text(str(source), languages=["fr", "en"], small_text=True)
    build.assert_called_once_with(["fr", "en"])
    assert result.extracted_text == [{"text": "Musée", "confidence": .98, "bbox": [[1, 2], [100, 30]]}]
    reader.readtext.side_effect = RuntimeError("missing model")
    assert ocr.extract_text(str(source)).vlm_fallback_recommended


def test_reuse_only_successful_source_analysis(source, monkeypatch):
    calls = []
    def infer(self, path, prompt):
        calls.append(path)
        return vlm._heuristic_understanding(path, prompt)
    monkeypatch.setattr(vlm.FlorenceAdapter, "analyze_image", infer)
    tagan.fix(str(source), "poster")
    assert len(calls) == 2
    assert calls[0] == str(source) and calls[1] != calls[0]


@pytest.mark.parametrize("cls,env", [(vlm.FlorenceAdapter, "FLORENCE"), (vlm.QwenVLAdapter, "QWEN")])
def test_offline_model_configuration(source, monkeypatch, cls, env):
    loader = Mock()
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False),
                                                            float32="fp32"))
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(
        AutoModelForCausalLM=loader, Qwen2_5_VLForConditionalGeneration=loader, AutoProcessor=loader))
    for attr in ("_model_cache", "_processor_cache", "_cache_key"):
        monkeypatch.setattr(cls, attr, None)
    monkeypatch.setenv(f"TAGAN_{env}_REVISION", "a"*40)
    adapter = cls(real_vlm_enabled=True, model_cache_dir=str(source.parent))
    adapter.load_model()
    adapter.load_model()
    assert loader.from_pretrained.call_count == 2
    for call in loader.from_pretrained.call_args_list:
        assert call.kwargs["local_files_only"] and call.kwargs["revision"] == "a"*40
    monkeypatch.setenv(f"TAGAN_{env}_REVISION", "b"*40)
    adapter.load_model()
    assert loader.from_pretrained.call_count == 4
    with pytest.raises(ValueError):
        vlm._model_load_kwargs(None, True, "main")


def test_gradient_repair():
    ramp = np.tile(np.arange(200, dtype=np.uint8), (100, 1))
    clean = np.repeat(ramp[:, :, None], 3, axis=2)
    dirty = Image.fromarray(clean)
    ImageDraw.Draw(dirty).text((60, 38), "OLD TEXT", fill="white")
    plan = [{"bbox": [[55, 35], [125, 53]], "category": "text", "confidence": 1}]
    original = np.asarray(SmartTextRemoval().remove(dirty, plan).image)
    restored = np.asarray(SmartTextRemoval(inpaint=True).remove(dirty, plan).image)
    mask = np.zeros(ramp.shape, dtype=bool)
    mask[29:60, 49:132] = True
    assert np.array_equal(restored[~mask], np.asarray(dirty)[~mask])
    assert np.abs(restored.astype(float)-clean).mean() < np.abs(original.astype(float)-clean).mean()


def test_review_reasons_do_not_change_status():
    report = {"status": "pass", "extracted_text": [], "policy_validation": {"status": "fail"}}
    assert tagan.review_reasons(report) == ["no_text_observed", "policy_requires_review"]
    assert report["status"] == "pass"


@pytest.mark.parametrize("name,runner", [("florence", "_run_florence_caption"), ("qwen", "_run_qwen_analysis")])
def test_model_response_and_recovery(source, monkeypatch, name, runner):
    manager = vlm.VLMManager(default_adapter=name, real_vlm_enabled=True)
    adapter = manager.get_adapter()
    monkeypatch.setattr(adapter, "load_model", lambda: None)
    monkeypatch.setattr(type(adapter), "_model_cache", object())
    monkeypatch.setattr(type(adapter), "_processor_cache", object())
    response = json.dumps({"caption": "a sign", "text_regions": [
        {"content": "Bonjour", "confidence": 0.94},
        {"content": "bonjour", "confidence": 0.8},
    ]})
    monkeypatch.setattr(vlm, runner, Mock(return_value=response))
    analysis = manager.analyze(str(source), "sign")
    merged = manager.merge_ocr_with_vlm(ocr.OCRResult([], "easyocr", 0, True, True), analysis)
    assert [item["text"] for item in merged.extracted_text] == ["Bonjour"]
    monkeypatch.setattr(vlm, runner, Mock(side_effect=RuntimeError("out of memory")))
    manager.analyze(str(source), "sign")
    assert "out of memory" in manager.last_error


def test_textured_repair_preserves_surroundings():
    rng = np.random.default_rng(7)
    texture = rng.integers(20, 210, size=(110, 240, 3), dtype=np.uint8)
    image = Image.fromarray(texture)
    plan = [{"bbox": [[90, 42], [160, 68]], "category": "text", "confidence": .9}]
    repaired = np.asarray(SmartTextRemoval(inpaint=True).remove(image, plan).image)
    outside = np.ones(texture.shape[:2], dtype=bool)
    outside[36:75, 84:167] = False
    assert np.array_equal(repaired[outside], texture[outside])
    assert not np.array_equal(repaired[~outside], texture[~outside])
