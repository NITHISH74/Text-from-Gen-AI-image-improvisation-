"""Color palette validation for optional content rules."""

from __future__ import annotations

from collections import Counter

from PIL import Image

from tagan.policy.base import BaseValidator, ValidationIssue, ValidationResult, ValidationSuggestion
from tagan.policy.utils import color_distance


class ColorValidator(BaseValidator):
    """Validate approximate image colors against allowed colors."""

    priority = 40

    def validate(self, context: dict) -> ValidationResult:
        if not self.rules.allowed_color_rgb:
            return ValidationResult()

        image_path = context.get("image_path")
        analysis = _analyze_palette(
            image_path=image_path,
            allowed_colors=self.rules.allowed_color_rgb,
            tolerance=self.rules.color_tolerance,
            neutral_colors_allowed=self.rules.neutral_colors_allowed,
        )
        if analysis is None:
            return ValidationResult()

        if analysis["non_allowed_color_ratio"] <= self.rules.max_non_allowed_color_ratio:
            return ValidationResult()

        issue = ValidationIssue(
            type="color_palette_mismatch",
            severity="medium",
            message="Creative contains too many non-allowed colors.",
            evidence={
                "dominant_colors": [_rgb_to_hex(color) for color in analysis["dominant_colors"]],
                "allowed_colors": sorted(self.rules.allowed_colors),
                "color_mode": self.rules.color_mode,
                "color_tolerance": self.rules.color_tolerance,
                "non_allowed_color_ratio": round(analysis["non_allowed_color_ratio"], 4),
                "max_non_allowed_color_ratio": self.rules.max_non_allowed_color_ratio,
            },
        )
        suggestion = ValidationSuggestion(
            issue_type="color_palette_mismatch",
            message="Adjust the creative palette to include approved colors.",
        )
        return ValidationResult(issues=[issue], suggestions=[suggestion])


def _analyze_palette(
    *,
    image_path: str,
    allowed_colors: tuple[tuple[int, int, int], ...],
    tolerance: float,
    neutral_colors_allowed: bool,
) -> dict | None:
    try:
        with Image.open(image_path) as image:
            image = image.convert("RGB").resize((120, 120))
    except OSError:
        return None

    if hasattr(image, "get_flattened_data"):
        pixels = list(image.get_flattened_data())
    else:
        pixels = list(image.getdata())
    considered = 0
    non_allowed = 0
    for color in pixels:
        neutral = _is_neutral(color)
        if neutral and neutral_colors_allowed:
            continue
        considered += 1
        if min(color_distance(color, allowed) for allowed in allowed_colors) > tolerance:
            non_allowed += 1

    dominant_colors = _dominant_colors(image_path)
    if considered == 0:
        return {"non_allowed_color_ratio": 0.0, "dominant_colors": dominant_colors}
    return {
        "non_allowed_color_ratio": non_allowed / considered,
        "dominant_colors": dominant_colors,
    }


def _dominant_colors(image_path: str, max_colors: int = 8) -> list[tuple[int, int, int]]:
    try:
        with Image.open(image_path) as image:
            image = image.convert("RGB").resize((96, 96))
            quantized = image.quantize(colors=16, method=Image.Quantize.MEDIANCUT).convert("RGB")
    except OSError:
        return []

    if hasattr(quantized, "get_flattened_data"):
        pixels = list(quantized.get_flattened_data())
    else:
        pixels = list(quantized.getdata())
    counter = Counter(pixels)
    neutral_filtered = [
        color
        for color, _ in counter.most_common(24)
        if not _is_neutral(color)
    ]
    return neutral_filtered[:max_colors] or [color for color, _ in counter.most_common(max_colors)]


def _is_neutral(color: tuple[int, int, int]) -> bool:
    red, green, blue = color
    spread = max(color) - min(color)
    return spread < 18 and (red > 225 or red < 35)


def _rgb_to_hex(color: tuple[int, int, int]) -> str:
    return f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"
