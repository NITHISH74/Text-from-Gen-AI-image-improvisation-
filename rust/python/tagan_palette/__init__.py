"""Opt-in acceleration for TAGAN 0.3 palette checks."""
from bisect import bisect_right

from PIL import Image
from tagan.policy import color_validator

from ._native import count_pixels, dominant_colors

_original = color_validator._analyze_palette


def analyze_palette(*, image_path, allowed_colors, tolerance, neutral_colors_allowed):
    if not allowed_colors:
        return _original(
            image_path=image_path, allowed_colors=allowed_colors,
            tolerance=tolerance, neutral_colors_allowed=neutral_colors_allowed,
        )
    try:
        with Image.open(image_path) as source:
            rgb = source.convert("RGB")
            image = rgb.resize((120, 120))
    except OSError:
        return None

    # First squared RGB distance whose Python ** 0.5 exceeds tolerance.
    # Keeping this comparison in Python preserves even one-ULP boundaries.
    cutoff = bisect_right(range(3 * 255**2 + 1), tolerance, key=lambda d: d**0.5)
    considered, rejected = count_pixels(
        image.tobytes(), allowed_colors, cutoff, neutral_colors_allowed
    )
    try:
        quantized = rgb.resize((96, 96)).quantize(colors=16, method=Image.Quantize.MEDIANCUT)
        dominant = dominant_colors(quantized.convert("RGB").tobytes())
    except OSError:
        dominant = []
    return {
        "non_allowed_color_ratio": rejected / considered if considered else 0.0,
        "dominant_colors": dominant,
    }


def enable():
    """Enable for this process before starting worker threads."""
    if color_validator._analyze_palette not in (_original, analyze_palette):
        raise RuntimeError("Another palette implementation is already active")
    color_validator._analyze_palette = analyze_palette


def disable():
    """Restore TAGAN's Python implementation."""
    if color_validator._analyze_palette is analyze_palette:
        color_validator._analyze_palette = _original
