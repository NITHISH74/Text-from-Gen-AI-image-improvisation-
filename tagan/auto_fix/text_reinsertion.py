"""Smart text reinsertion for TAGAN Phase 4."""

from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image, ImageDraw

from tagan.auto_fix.helpers import source_text_from_fix
from tagan.auto_fix.layout import LayoutOptimizer, load_font, rect_from_bbox, rect_to_bbox
from tagan.auto_fix.schemas import AppliedFix, PlannedFix


@dataclass
class ReinsertionResult:
    """Image plus rendered text insertions."""

    image: Image.Image
    applied: list[AppliedFix] = field(default_factory=list)


class SmartTextReinsertion:
    """Render corrected text with contrast-aware color and balanced placement."""

    def __init__(self, layout: LayoutOptimizer | None = None) -> None:
        self.layout = layout or LayoutOptimizer()

    def insert(
        self,
        image: Image.Image,
        fixes: list[PlannedFix],
        *,
        occupied: list[tuple[int, int, int, int]] | None = None,
    ) -> ReinsertionResult:
        working = image.convert("RGB").copy()
        draw = ImageDraw.Draw(working)
        occupied_rects = list(occupied or [])
        applied: list[AppliedFix] = []

        for fix in fixes:
            text = str(fix.get("replacement_text") or fix.get("target_text") or "").strip()
            if not text:
                continue
            preferred = rect_from_bbox(fix.get("bbox"))
            disclaimer = fix["category"] == "Missing Disclaimer Issues" or "disclaimer" in fix["issue_type"]
            rect = self.layout.placement(
                text=text,
                image_size=working.size,
                existing_rects=occupied_rects,
                preferred_rect=preferred,
                is_disclaimer=disclaimer,
            )
            font_size = self.layout.font_size_for(text, rect, disclaimer=disclaimer)
            font = load_font(font_size)
            fill = _contrast_color(working, rect)
            center = ((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)
            stroke = (255, 255, 255) if sum(fill) < 384 else (0, 0, 0)
            draw.text(center, text, font=font, fill=fill, anchor="mm", align="center", stroke_width=1, stroke_fill=stroke)
            occupied_rects.append(rect)
            applied.append(
                {
                    "action": "insert_text" if fix["action"] == "insert_text" else "replace_text",
                    "category": fix["category"],
                    "source_text": source_text_from_fix(fix),
                    "replacement_text": text,
                    "bbox": rect_to_bbox(rect),
                    "confidence": fix["confidence"],
                    "artifact_risk": "low",
                }
            )
        return ReinsertionResult(image=working, applied=applied)


def _contrast_color(image: Image.Image, rect: tuple[int, int, int, int]) -> tuple[int, int, int]:
    crop = image.crop(rect)
    r, g, b = crop.resize((1, 1)).getpixel((0, 0)) if crop.size[0] and crop.size[1] else (255, 255, 255)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (18, 18, 18) if luminance > 150 else (255, 255, 255)
