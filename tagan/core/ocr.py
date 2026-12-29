"""OCR extraction using EasyOCR with a VLM fallback placeholder."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from tagan.schemas.report_schema import ExtractedText


DEFAULT_CONFIDENCE_THRESHOLD = 0.55
SHORT_NOISE_TOKENS = {"co", "o", "0", "i"}


@dataclass(frozen=True)
class OCRResult:
    """Result returned by the Phase 1 OCR layer."""

    extracted_text: list[ExtractedText]
    engine: str
    average_confidence: float
    low_confidence: bool
    vlm_fallback_recommended: bool
    error: str | None = None


def _normalize_bbox(raw_bbox: Any) -> list[list[float]]:
    bbox: list[list[float]] = []
    for point in raw_bbox or []:
        if isinstance(point, (list, tuple)) and len(point) >= 2:
            bbox.append([float(point[0]), float(point[1])])
    return bbox


def _clean_ocr_text(text: str) -> str:
    return " ".join(text.replace("\n", " ").split()).strip(" \t\r\n.,:;|")


def _is_noise_detection(text: str, confidence: float) -> bool:
    cleaned = _clean_ocr_text(text)
    normalized = cleaned.lower()
    alnum = "".join(character for character in normalized if character.isalnum())
    if not cleaned:
        return True
    if alnum in SHORT_NOISE_TOKENS:
        return True
    if len(alnum) <= 2 and confidence < 0.75:
        return True
    return False


@lru_cache(maxsize=4)
def _build_reader_cached(languages: tuple[str, ...]) -> Any:
    import easyocr

    return easyocr.Reader(list(languages), gpu=False, verbose=False)


def _build_reader(languages: list[str]) -> Any:
    return _build_reader_cached(tuple(languages))


def extract_text(
    image_path: str,
    *,
    languages: list[str] | None = None,
    small_text: bool = False,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> OCRResult:
    """Extract visible text from an image using EasyOCR first.

    If EasyOCR is unavailable, fails to run, or returns weak confidence, the
    returned object marks that a VLM fallback should be used in a later phase.
    """

    selected_languages = languages or ["en"]
    try:
        reader = _build_reader(selected_languages)
        scale = 1
        if small_text:
            import cv2
            from PIL import Image

            with Image.open(image_path) as source:
                # Increase recognition resolution too, within EasyOCR's canvas limit.
                scale = max(1, min(3, 2560 // max(source.size)))
            if scale > 1:
                image = cv2.imread(image_path)
                image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
                raw_results = reader.readtext(image, detail=1, paragraph=False, min_size=5)
            else:
                raw_results = reader.readtext(image_path, detail=1, paragraph=False, min_size=5)
        else:
            raw_results = reader.readtext(image_path, detail=1, paragraph=False)
    except Exception as exc:  # EasyOCR may fail during model setup or inference.
        return OCRResult(
            extracted_text=[],
            engine="easyocr",
            average_confidence=0.0,
            low_confidence=True,
            vlm_fallback_recommended=True,
            error=str(exc),
        )

    entries: list[ExtractedText] = []
    confidences: list[float] = []
    for raw in raw_results:
        if len(raw) < 3:
            continue
        bbox, text, confidence = raw[0], _clean_ocr_text(str(raw[1])), float(raw[2])
        confidence = max(0.0, min(1.0, confidence))
        if _is_noise_detection(text, confidence):
            continue
        confidences.append(confidence)
        entries.append(
            {
                "text": text,
                "confidence": round(confidence, 4),
                "bbox": [[x / scale, y / scale] for x, y in _normalize_bbox(bbox)],
            }
        )

    average_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    low_confidence = bool(entries) and average_confidence < confidence_threshold
    unreadable_empty = not entries

    return OCRResult(
        extracted_text=entries,
        engine="easyocr",
        average_confidence=round(average_confidence, 4),
        low_confidence=low_confidence or unreadable_empty,
        vlm_fallback_recommended=low_confidence or unreadable_empty,
    )
