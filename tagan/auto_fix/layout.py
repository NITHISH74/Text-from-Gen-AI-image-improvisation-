"""Layout optimization helpers for TAGAN Phase 4."""

from __future__ import annotations

from dataclasses import dataclass

from PIL import ImageFont


@dataclass(frozen=True)
class TextPlacement:
    """Resolved text geometry and styling."""

    text: str
    rect: tuple[int, int, int, int]
    font_size: int
    fill: tuple[int, int, int]
    anchor: str = "mm"
    align: str = "center"


class LayoutOptimizer:
    """Choose non-overlapping text boxes with consistent spacing."""

    def placement(
        self,
        *,
        text: str,
        image_size: tuple[int, int],
        existing_rects: list[tuple[int, int, int, int]],
        preferred_rect: tuple[int, int, int, int] | None = None,
        is_disclaimer: bool = False,
    ) -> tuple[int, int, int, int]:
        width, height = image_size
        if preferred_rect:
            candidate = _fit_rect(preferred_rect, image_size)
            if not _overlaps_any(candidate, existing_rects, margin=8):
                return candidate

        box_width = int(width * (0.82 if not is_disclaimer else 0.72))
        box_height = int(height * (0.15 if not is_disclaimer else 0.08))
        y_positions = (
            [int(height * 0.88), int(height * 0.76), int(height * 0.64)]
            if is_disclaimer
            else [int(height * 0.32), int(height * 0.5), int(height * 0.18), int(height * 0.68)]
        )
        for center_y in y_positions:
            rect = _centered_rect(width // 2, center_y, box_width, box_height)
            rect = _fit_rect(rect, image_size)
            if not _overlaps_any(rect, existing_rects, margin=10):
                return rect
        return _fit_rect(_centered_rect(width // 2, y_positions[-1], box_width, box_height), image_size)

    def font_size_for(self, text: str, rect: tuple[int, int, int, int], *, disclaimer: bool = False) -> int:
        left, top, right, bottom = rect
        width = max(1, right - left)
        height = max(1, bottom - top)
        base = int(height * (0.48 if disclaimer else 0.58))
        size = max(10 if disclaimer else 16, min(base, 56))
        while size > 9:
            font = load_font(size)
            measured = font.getbbox(text)
            if measured[2] - measured[0] <= width * 0.96 and measured[3] - measured[1] <= height * 0.82:
                return size
            size -= 1
        return max(8, size)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def rect_from_bbox(bbox: list[list[float]] | None) -> tuple[int, int, int, int] | None:
    if not bbox or len(bbox) < 2:
        return None
    xs = [float(point[0]) for point in bbox if len(point) >= 2]
    ys = [float(point[1]) for point in bbox if len(point) >= 2]
    if not xs or not ys:
        return None
    rect = int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))
    return rect if rect[2] > rect[0] and rect[3] > rect[1] else None


def rect_to_bbox(rect: tuple[int, int, int, int]) -> list[list[float]]:
    left, top, right, bottom = rect
    return [[float(left), float(top)], [float(right), float(top)], [float(right), float(bottom)], [float(left), float(bottom)]]


def _centered_rect(cx: int, cy: int, width: int, height: int) -> tuple[int, int, int, int]:
    return cx - width // 2, cy - height // 2, cx + width // 2, cy + height // 2


def _fit_rect(rect: tuple[int, int, int, int], image_size: tuple[int, int]) -> tuple[int, int, int, int]:
    width, height = image_size
    left, top, right, bottom = rect
    rect_width = right - left
    rect_height = bottom - top
    left = max(8, min(left, width - rect_width - 8))
    top = max(8, min(top, height - rect_height - 8))
    return left, top, min(width - 8, left + rect_width), min(height - 8, top + rect_height)


def _overlaps_any(rect: tuple[int, int, int, int], existing: list[tuple[int, int, int, int]], margin: int) -> bool:
    left, top, right, bottom = rect
    expanded = left - margin, top - margin, right + margin, bottom + margin
    return any(_overlaps(expanded, item) for item in existing)


def _overlaps(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
