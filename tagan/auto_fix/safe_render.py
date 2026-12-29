"""Conservative placement and reconstruction for OCR-localized edits."""

from difflib import SequenceMatcher
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .acceptance import occurrences
from .helpers import source_text_from_fix
from .layout import load_font, rect_from_bbox, rect_to_bbox
from .text_utils import copy_key


def face_boxes(rgb):
    """Detect on a bounded canvas and protect a margin around each face."""
    h, w = rgb.shape[:2]
    scale = min(1.0, 640 / max(w, h))
    size = (max(32, round(w * scale)), max(32, round(h * scale)))
    detector = cv2.FaceDetectorYN.create(str(Path(__file__).with_name("yunet.onnx")), "", size, 0.65)
    _, faces = detector.detect(cv2.resize(rgb[:, :, ::-1], size))
    if faces is None:
        return []
    boxes = []
    for x, y, width, height in faces[:, :4]:
        boxes.append(
            (
                int((x - width * 0.2) * w / size[0]),
                int((y - height * 0.3) * h / size[1]),
                int((x + width * 1.2) * w / size[0]),
                int((y + height * 1.2) * h / size[1]),
            )
        )
    return boxes


def overlaps(rect, others):
    x, y, r, b = rect
    return any(
        x < right + 3 and y < bottom + 3 and r + 3 > left and b + 3 > top
        for left, top, right, bottom in others
    )


def free_slot(rgb, blocked, disclaimer, text=""):
    """Place new copy only in empty margins, never over a central subject."""
    h, w = rgb.shape[:2]
    height = max(20, round(h * (0.09 if disclaimer else 0.13)))
    if w < 80 or h < height + 28:
        return None
    font = load_font(max(14, int(height * 0.55)))
    measured = font.getbbox(text)
    span = min(3 * w // 4, max(w // 4, measured[2] - measured[0] + 30)) if text else 3 * w // 4
    rows = [h - height - 12, h - 2 * height - 16] if disclaimer else [12, h - height - 12]
    for y in rows:
        for x in ((w - span) // 2, 12, w - span - 12):
            rect = (x, y, x + span, y + height)
            if y < 2 or y + height >= h or overlaps(rect, blocked):
                continue
            area = rgb[y : y + height, x : x + span]
            if area.std(axis=(0, 1)).max() <= 10 and np.ptp(area, axis=(0, 1)).max() < 55:
                return rect
    return None


def glyphs(text, font):
    x, y, r, b = font.getbbox(text)
    if not 0 < r - x < 8192 or not 0 < b - y < 1024:
        return None
    image = Image.new("L", (r - x, b - y))
    ImageDraw.Draw(image).text((-x, -y), text, font=font, fill=255)
    return np.array(image)


def matching_font(source, ink):
    """Match approximate font family and weight using the source glyph silhouette."""
    height, width = ink.shape
    size = max(9, min(240, round(height * 1.3)))
    fonts = [ImageFont.load_default(), load_font(size)]
    try:
        fonts.append(ImageFont.load_default(size))
    except TypeError:  # Pillow 10.0
        pass
    for path in ("arialbd.ttf", "ariali.ttf", "times.ttf", "DejaVuSans-Bold.ttf", "DejaVuSerif.ttf"):
        try:
            fonts.append(ImageFont.truetype(path, size))
        except OSError:
            continue
    best, match = 0.0, None
    for font in fonts:
        raster = glyphs(source, font)
        if raster is None:
            continue
        ratio = raster.shape[1] * height / (raster.shape[0] * width)
        if not 0.6 < ratio < 1.6:
            continue
        reference = cv2.resize(raster, (width, height)) > 65
        score = 2 * (reference & ink).sum() / max(1, reference.sum() + ink.sum())
        if score > best:
            best, match = score, font
    return match if best >= 0.52 else None


def restore(rgb, points, source, target, inpaint):
    """Rectify the quadrilateral, remove glyphs only, then project the new ink back."""
    quad = np.asarray(points, dtype=np.float32)
    if quad.shape != (4, 2) or not cv2.isContourConvex(quad):
        return None
    w, h = [int(np.linalg.norm(quad[i + 1] - quad[i])) for i in (0, 1)]
    if min(w, h) < 8 or w * h > rgb.shape[0] * rgb.shape[1] * 0.55:
        return None
    flat = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    patch = cv2.warpPerspective(rgb, cv2.getPerspectiveTransform(quad, flat), (w, h))
    edge = np.concatenate([patch[0], patch[-1], patch[:, 0], patch[:, -1]])
    background = np.median(edge, axis=0)
    textured = np.percentile(np.abs(edge - background), 90) > 25
    if textured:
        # Only accept a distinct light/dark ink cluster absent on the border.
        bright = patch.min(axis=2)
        dark = patch.max(axis=2)
        if edge.min(axis=1).max() < 220 and bright.max() > 242:
            delta = bright
        elif edge.max(axis=1).min() > 40 and dark.min() < 15:
            delta = 255 - dark
        else:
            return None
        ink = delta > 228
    else:
        delta = np.abs(patch - background).max(axis=2)
        ink = delta > 40
    if not 0.01 < ink.mean() < 0.48 or ink.sum() > rgb.shape[0] * rgb.shape[1] * 0.10:
        return None
    x, y, width, height = cv2.boundingRect(ink.astype(np.uint8))
    if min(x, y, w - x - width, h - y - height) < 1 or height < 5:
        return None
    font = matching_font(source, ink[y : y + height, x : x + width])
    if font is None:
        return None
    color = np.median(patch[delta >= np.percentile(delta[ink], 65)], axis=0)
    if np.abs(color - background).max() < 70:
        return None
    radius = 2 if textured else 1
    mask = cv2.dilate(ink.astype(np.uint8), np.ones((2 * radius + 1,) * 2, np.uint8))
    if inpaint or textured or np.ptp(edge, axis=0).max() > 8:
        patch = cv2.inpaint(patch, mask, 2, cv2.INPAINT_NS if inpaint else cv2.INPAINT_TELEA)
    else:
        patch[mask > 0] = background
    if target:
        raster = glyphs(target, font)
        if raster is None:
            return None
        # Keep the source's measured letter width, including condensed lettering.
        original = glyphs(source, font)
        new_width = round(width * raster.shape[1] / original.shape[1])
        if not 0.6 * width <= new_width <= min((w - 2) * 1.10, width * 1.35):
            return None
        new_width = min(new_width, w - 2)
        # If the target already explains the ink as well as the OCR reading,
        # changing the bitmap would risk destroying a correct stylized word.
        silhouette = ink[y : y + height, x : x + width]

        def similarity(glyph):
            sample = cv2.resize(glyph, (width, height)) > 65
            return 2 * (sample & silhouette).sum() / max(1, sample.sum() + silhouette.sum())

        if similarity(original) <= similarity(raster):
            return None
        left = max(1, min(w - new_width - 1, x + (width - new_width) // 2))
        alpha = cv2.resize(raster, (new_width, height), interpolation=cv2.INTER_CUBIC)
        # Recover stroke edges softened by resizing and perspective sampling.
        alpha = cv2.addWeighted(alpha, 1.5, cv2.GaussianBlur(alpha, (3, 3), 0), -0.5, 0)
        alpha = alpha.astype(float) / 255
        region = patch[y : y + height, left : left + new_width]
        region[:] = np.rint(region * (1 - alpha[..., None]) + color * alpha[..., None])
        mask[y : y + height, left : left + new_width] |= (alpha > 0).astype(np.uint8)
    transform = cv2.getPerspectiveTransform(flat, quad)
    size = (rgb.shape[1], rgb.shape[0])
    restored = cv2.warpPerspective(patch, transform, size, flags=cv2.INTER_CUBIC)
    changed = cv2.warpPerspective(mask, transform, size, flags=cv2.INTER_NEAREST) > 0
    result = rgb.copy()
    result[changed] = restored[changed]
    return Image.fromarray(result)


def render(image, alpha, repair, report, targets, vlm, inpaint, inserter, custom_remover=None):
    """Select at most one action per requested phrase and non-overlapping location."""
    applied, skipped, used = [], [], []
    entries = report["extracted_text"]
    visible = copy_key(" ".join(e["text"] for e in entries))
    protected = [rect_from_bbox(e.get("bbox")) for e in entries]
    requested = {copy_key(t) for t in targets}
    proposed = list(repair.replacements) + list(repair.insertions) + list(repair.removals)
    if not proposed:
        return image, applied, skipped
    try:
        faces = face_boxes(np.asarray(image))
    except (cv2.error, AttributeError, OSError):
        return image, [], ["face_detector_unavailable"]
    seen = set()
    for fix in proposed:
        target = fix.get("replacement_text", "").strip()
        key = copy_key(target)
        source = source_text_from_fix(fix)
        rect = rect_from_bbox(fix.get("bbox"))
        policy = fix["issue_type"] in {
            "required_name_spelling",
            "required_name_missing",
            "forbidden_term",
            "offer_date_missing_or_invalid",
            "offer_date_not_future",
            "offer_price_missing_or_invalid",
            "required_disclaimer_missing",
            "disclaimer_placement_invalid",
            "disclaimer_legibility_issue",
        }
        if not policy and (not key or key not in requested):
            skipped.append("unrequested_edit")
            continue
        if key and (key in seen or occurrences(visible, key)):
            skipped.append("duplicate_or_already_present")
            continue
        if key:
            seen.add(key)
        if len(target) > 160 or "\n" in target or len(source) > 160:
            skipped.append("unsupported_text_layout")
            continue
        evidence = vlm or {}
        if key and (
            any(copy_key(r["content"]) == key for r in evidence.get("text_regions", []))
            or occurrences(copy_key(evidence.get("caption", "")), key)
        ):
            skipped.append("possible_existing_copy")
            continue
        rgb = np.asarray(image)
        insert = fix["action"] == "insert_text" or (not rect and policy and target)
        if insert:
            if (not policy and entries) or not key:
                skipped.append("ambiguous_location")
                continue
            # An empty OCR result is weak evidence that a busy image lacks lettering.
            if not entries and not policy:
                gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
                if np.count_nonzero(cv2.Canny(gray, 40, 110)) > 0.02 * gray.size:
                    skipped.append("uncertain_absence")
                    continue
            blocked = faces + used + [r for r in protected if r]
            rect = free_slot(rgb, blocked, "disclaimer" in fix["issue_type"], target)
            if not rect:
                skipped.append("no_clear_margin")
                continue
            source = ""
        else:
            matches = [
                i
                for i, e in enumerate(entries)
                if rect and protected[i] == rect and copy_key(e["text"]) == copy_key(source)
            ]
            # A single stylized token may be a logo. Demand stronger OCR evidence.
            threshold = 0.90 if len(source.split()) <= 1 else 0.70
            if len(matches) != 1 or entries[matches[0]]["confidence"] < threshold:
                skipped.append("weak_localization")
                continue
            if not policy and SequenceMatcher(None, copy_key(source), key).ratio() < 0.72:
                skipped.append("ambiguous_replacement")
                continue
            blocked = faces + used + [r for i, r in enumerate(protected) if r and i != matches[0]]
            if overlaps(rect, blocked):
                skipped.append("protected_area")
                continue
        x, y, right, bottom = rect
        if (
            x < 0
            or y < 0
            or right >= image.width
            or bottom >= image.height
            or (alpha is not None and alpha.crop((x, y, right + 1, bottom + 1)).getextrema()[0] < 255)
        ):
            skipped.append("unsafe_geometry")
            continue
        if insert:
            placed = inserter.insert(
                image, [dict(fix, action="insert_text", bbox=rect_to_bbox(rect))], occupied=blocked
            )
            if not placed.applied or rect_from_bbox(placed.applied[0]["bbox"]) != rect:
                skipped.append("placement_conflict")
                continue
            candidate = placed.image
        else:
            candidate = restore(rgb, fix["bbox"], source, target, inpaint)
            if candidate is None:
                skipped.append("unverified_style_or_background")
                continue
            if custom_remover is not None:
                candidate = custom_remover.remove(image, [fix]).image
                if target:
                    candidate = inserter.insert(candidate, [fix], occupied=blocked).image
        used.append(rect)
        image = candidate
        applied.append(
            dict(
                action="insert_text" if insert else "replace_text" if key else "remove_text",
                category=fix["category"],
                source_text=source,
                replacement_text=target,
                bbox=rect_to_bbox(rect),
                confidence=fix["confidence"],
                artifact_risk="low",
            )
        )
    return image, applied, skipped
