"""Visual quality analysis for TAGAN Phase 1."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from tagan.schemas.report_schema import ExtractedText, Issue, Suggestion


@dataclass(frozen=True)
class VisualQualityResult:
    """Image quality scores and visual QA issues."""

    blur_score: int
    contrast_score: int
    noise_compression_score: int
    text_size_score: int
    overall: int
    issues: list[Issue]
    suggestions: list[Suggestion]


def _clamp_score(value: float) -> int:
    return max(0, min(100, int(round(value))))


def _issue(message: str, severity: str, evidence: dict) -> Issue:
    return {
        "type": "visual_quality_issue",
        "severity": severity,  # type: ignore[typeddict-item]
        "message": message,
        "evidence": evidence,
    }


def _suggestion(message: str) -> Suggestion:
    return {"issue_type": "visual_quality_issue", "message": message}


def _local_contrast(gray: np.ndarray, entry: ExtractedText) -> float | None:
    points = entry.get("bbox", [])
    if not points:
        return None
    xs = [int(point[0]) for point in points if len(point) >= 2]
    ys = [int(point[1]) for point in points if len(point) >= 2]
    if not xs or not ys:
        return None
    pad = 8
    x1 = max(0, min(xs) - pad)
    y1 = max(0, min(ys) - pad)
    x2 = min(gray.shape[1], max(xs) + pad)
    y2 = min(gray.shape[0], max(ys) + pad)
    if x2 <= x1 or y2 <= y1:
        return None
    return float(np.std(gray[y1:y2, x1:x2]))


def analyze_visual_quality(image_path: str, extracted_text: list[ExtractedText]) -> VisualQualityResult:
    """Measure blur, contrast, noise/compression, and approximate OCR text size."""

    image = cv2.imread(image_path)
    if image is None:
        return VisualQualityResult(0, 0, 0, 0, 0, [], [])

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape[:2]

    if not extracted_text:
        return VisualQualityResult(
            blur_score=100,
            contrast_score=100,
            noise_compression_score=100,
            text_size_score=100,
            overall=100,
            issues=[],
            suggestions=[],
        )

    laplacian_variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    blur_score = _clamp_score((laplacian_variance / 180.0) * 100)

    global_contrast = float(np.std(gray))
    local_contrasts = [
        contrast
        for contrast in (_local_contrast(gray, entry) for entry in extracted_text)
        if contrast is not None
    ]
    text_contrast = min(local_contrasts) if local_contrasts else global_contrast
    contrast_score = _clamp_score((text_contrast / 38.0) * 100)
    if extracted_text and min(entry["confidence"] for entry in extracted_text) >= 0.75:
        contrast_score = max(contrast_score, 85)

    residual = gray.astype(np.float32) - cv2.GaussianBlur(gray, (3, 3), 0).astype(np.float32)
    residual_std = float(np.std(residual))
    pixel_count = max(1, width * height)
    file_density = Path(image_path).stat().st_size / pixel_count
    noise_penalty = max(0.0, residual_std - 9.0) * 5.0
    density_penalty = max(0.0, file_density - 0.12) * 300.0
    noise_compression_score = _clamp_score(100 - noise_penalty - density_penalty)

    height_ratios = []
    for entry in extracted_text:
        points = entry.get("bbox", [])
        if not points:
            continue
        ys = [point[1] for point in points if len(point) >= 2]
        if ys:
            height_ratios.append((max(ys) - min(ys)) / height)
    if height_ratios:
        smallest_ratio = min(height_ratios)
        text_size_score = _clamp_score((smallest_ratio / 0.045) * 100)
    else:
        text_size_score = 100

    overall = _clamp_score(
        (blur_score * 0.3)
        + (contrast_score * 0.3)
        + (noise_compression_score * 0.25)
        + (text_size_score * 0.15)
    )

    issues: list[Issue] = []
    suggestions: list[Suggestion] = []

    if blur_score < 45:
        issues.append(
            _issue(
                "Image appears blurry enough to reduce creative QA confidence.",
                "high",
                {"blur_score": blur_score, "laplacian_variance": round(laplacian_variance, 4)},
            )
        )
        suggestions.append(_suggestion("Regenerate or sharpen the creative before approval."))

    if contrast_score < 50:
        issues.append(
            _issue(
                "Text or image contrast is low.",
                "high",
                {"contrast_score": contrast_score, "local_text_contrast": round(text_contrast, 4)},
            )
        )
        suggestions.append(_suggestion("Increase foreground/background contrast for readable text."))

    if noise_compression_score < 60:
        issues.append(
            _issue(
                "Noise or compression artifacts may affect text readability.",
                "medium",
                {
                    "noise_compression_score": noise_compression_score,
                    "residual_std": round(residual_std, 4),
                    "file_density": round(file_density, 4),
                },
            )
        )
        suggestions.append(_suggestion("Use a cleaner export or reduce compression/noise before QA approval."))

    if extracted_text and text_size_score < 45:
        issues.append(
            _issue(
                "Detected text appears too small for reliable creative QA.",
                "medium",
                {"text_size_score": text_size_score, "smallest_text_height_ratio": round(min(height_ratios), 4)},
            )
        )
        suggestions.append(_suggestion("Increase small-print size or provide a higher-resolution creative."))

    low_ocr_entries = [entry for entry in extracted_text if entry["confidence"] < 0.55]
    if low_ocr_entries and overall < 90:
        issues.append(
            _issue(
                "Low-confidence OCR overlaps with visual quality risk.",
                "medium",
                {
                    "low_confidence_text": [entry["text"] for entry in low_ocr_entries],
                    "visual_quality": overall,
                },
            )
        )
        suggestions.append(_suggestion("Route low-confidence text regions to the VLM fallback before approval."))

    return VisualQualityResult(
        blur_score=blur_score,
        contrast_score=contrast_score,
        noise_compression_score=noise_compression_score,
        text_size_score=text_size_score,
        overall=overall,
        issues=issues,
        suggestions=suggestions,
    )
