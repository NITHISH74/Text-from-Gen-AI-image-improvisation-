"""Optional extension checks. Run with python -m rust.parity."""
import math
import random
from pathlib import Path

import pytest
from PIL import Image

import tagan_palette as native
from tagan.policy import color_validator as reference


def test_palette(tmp_path):
    rng = random.Random(2026)
    path = tmp_path / "雪.png"
    for i in range(40):
        if i == 1:
            path.write_bytes(b"not an image")
        elif i in (2, 3):
            Image.new("RGB", (1, 1), (255, 255, 255)).save(path)
        elif i >= 4:
            size = (2100, 1800) if i == 4 else (120, 120)
            image = Image.frombytes("RGB", size, rng.randbytes(size[0]*size[1]*3))
            image.save(path)
        palette = tuple(tuple(rng.randbytes(3)) for _ in range(i % 7 + 1))
        args = dict(image_path=str(path), allowed_colors=palette,
                    tolerance=[0, 40, -1, math.nan, math.inf, rng.random()*300][i % 6],
                    neutral_colors_allowed=i % 2 == 0)
        assert native.analyze_palette(**args) == reference._analyze_palette(**args)


def test_thresholds(tmp_path):
    path = tmp_path / "edge.png"
    for red, spread in [(34,17),(35,17),(225,17),(226,17),(226,18),(255,0)]:
        color = (red, red-spread, red)
        Image.new("RGB", (120,120), color).save(path)
        distance = reference.color_distance(color, (0,0,0))
        for tolerance in [math.nextafter(distance, 0), distance, math.nextafter(distance, math.inf)]:
            args = dict(image_path=str(path), allowed_colors=((0,0,0),),
                        tolerance=tolerance, neutral_colors_allowed=True)
            assert native.analyze_palette(**args) == reference._analyze_palette(**args)


def test_toggle():
    original = reference._analyze_palette
    try:
        native.enable()
        native.enable()
        assert reference._analyze_palette is native.analyze_palette
    finally:
        native.disable()
    assert reference._analyze_palette is original


def test_report_and_fix(tmp_path, monkeypatch):
    import json
    import tagan
    from tagan.core import analyzer
    from tagan.core.ocr import OCRResult

    image = tmp_path / "source.png"
    output = tmp_path / "fixed.png"
    rules = tmp_path / "rules.json"
    Image.new("RGB", (480, 320), (0, 100, 200)).save(image)
    rules.write_text(json.dumps({"allowed_colors": ["#ff0000"]}), encoding="utf8")
    def replay(*args, **kwargs):
        entry = {"text": "Fresh Start", "confidence": 0.98,
                 "bbox": [[10, 10], [190, 10], [190, 55], [10, 55]]}
        return OCRResult([entry], "easyocr", 0.98, False, False)
    monkeypatch.setattr(analyzer, "extract_text", replay)

    def check():
        args = (str(image), 'Display "Fresh Start"', str(rules))
        report = tagan.analyze_creative(*args, enable_vlm_fallback=False)
        assert any(issue["type"] == "color_palette_mismatch"
                   for issue in report["policy_validation"]["issues"])
        fixed = tagan.fix(*args, output_path=str(output), enable_vlm_fallback=False)
        return report, fixed, output.read_bytes()

    expected = check()
    output.unlink()
    try:
        native.enable()
        assert check() == expected
    finally:
        native.disable()


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", str(Path(__file__))]))

