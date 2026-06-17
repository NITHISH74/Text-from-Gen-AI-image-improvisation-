"""Smart text removal for TAGAN Phase 4."""

from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter

from tagan.auto_fix.helpers import source_text_from_fix
from tagan.auto_fix.layout import rect_from_bbox, rect_to_bbox
from tagan.auto_fix.schemas import AppliedFix, PlannedFix


@dataclass
class RemovalResult:
    """Image plus the text removal operations applied."""

    image: Image.Image
    applied: list[AppliedFix] = field(default_factory=list)


class SmartTextRemoval:
    """Cover incorrect text regions while sampling nearby background color."""

    def remove(self, image: Image.Image, fixes: list[PlannedFix]) -> RemovalResult:
        working = image.convert("RGB").copy()
        applied: list[AppliedFix] = []
        for fix in fixes:
            bbox = rect_from_bbox(fix.get("bbox"))
            if bbox is None:
                continue
            padded = _pad_rect(bbox, working.size, padding=6)
            fill = _sample_border_color(working, padded)
            draw = ImageDraw.Draw(working)
            draw.rounded_rectangle(padded, radius=2, fill=fill)
            patch = working.crop(padded).filter(ImageFilter.GaussianBlur(radius=0.35))
            working.paste(patch, padded)
            applied.append(
                {
                    "action": "remove_text",
                    "category": fix["category"],
                    "source_text": source_text_from_fix(fix),
                    "replacement_text": "",
                    "bbox": rect_to_bbox(padded),
                    "confidence": fix["confidence"],
                    "artifact_risk": "low" if _rect_area(padded) < working.width * working.height * 0.12 else "medium",
                }
            )
        return RemovalResult(image=working, applied=applied)


def _pad_rect(rect: tuple[int, int, int, int], size: tuple[int, int], padding: int) -> tuple[int, int, int, int]:
    width, height = size
    left, top, right, bottom = rect
    return (
        max(0, left - padding),
        max(0, top - padding),
        min(width - 1, right + padding),
        min(height - 1, bottom + padding),
    )


def _sample_border_color(image: Image.Image, rect: tuple[int, int, int, int]) -> tuple[int, int, int]:
    left, top, right, bottom = rect
    samples: list[tuple[int, int, int]] = []
    for x in range(max(0, left - 4), min(image.width, right + 5), 4):
        for y in (max(0, top - 5), min(image.height - 1, bottom + 5)):
            samples.append(image.getpixel((x, y)))
    for y in range(max(0, top - 4), min(image.height, bottom + 5), 4):
        for x in (max(0, left - 5), min(image.width - 1, right + 5)):
            samples.append(image.getpixel((x, y)))
    if not samples:
        return (255, 255, 255)
    channels = list(zip(*samples, strict=False))
    return tuple(int(sorted(channel)[len(channel) // 2]) for channel in channels)  # type: ignore[return-value]

def _rect_area(rect: tuple[int, int, int, int]) -> int:
    left, top, right, bottom = rect
    return max(0, right - left) * max(0, bottom - top)
