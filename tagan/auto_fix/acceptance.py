"""Acceptance criteria independent of TAGAN's original QA score."""

import re
from collections import Counter

import numpy as np
from PIL import Image

from tagan.auto_fix.layout import rect_from_bbox
from tagan.auto_fix.output import _score
from tagan.auto_fix.text_utils import copy_key


def occurrences(text, phrase):
    if not phrase:
        return 0
    return len(re.findall(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (x != y)))
        previous = row
    return previous[-1]


def assess(before, after, applied, targets, original, candidate):
    """Reject score-only gains, duplicates, collateral changes and lost copy."""
    reasons = []
    if not applied:
        return ["no_verified_edit"]
    for name in ("visual_quality", "text_accuracy", "prompt_alignment"):
        if after["scores"].get(name, 0) < before["scores"].get(name, 0):
            reasons.append(name + "_regressed")
    if _score(after) < _score(before):
        reasons.append("score_regressed")
    for section in ("creative", "policy_validation"):
        old = before if section == "creative" else before.get(section, {})
        new = after if section == "creative" else after.get(section, {})
        if old.get("rules_compliance_score", 0) > new.get("rules_compliance_score", 0):
            reasons.append("policy_regressed")

        def severe(report):
            return Counter(
                i["type"]
                for i in report.get("issues", [])
                if i.get("severity") in {"critical", "high"} or i["type"] == "ocr_unavailable"
            )

        if severe(new) - severe(old):
            reasons.append("new_" + section + "_issue")

    prior = [copy_key(e["text"]) for e in before["extracted_text"]]
    observed = [copy_key(e["text"]) for e in after["extracted_text"]]
    old_text, new_text = " ".join(prior), " ".join(observed)
    desired = {copy_key(t) for t in targets if t}
    for change in applied:
        target = copy_key(change["replacement_text"])
        source = copy_key(change["source_text"])
        if change["action"] != "insert_text" and source in prior:
            prior.remove(source)
            if (
                source
                and source != target
                and occurrences(new_text, source) >= occurrences(old_text, source)
            ):
                reasons.append("old_copy_remains")
        if target:
            desired.add(target)
            if occurrences(new_text, target) != 1:
                reasons.append("target_not_verified_once")
    if any(occurrences(new_text, text) < count for text, count in Counter(prior).items()):
        reasons.append("unrelated_copy_lost")
    for target in desired:
        if occurrences(old_text, target) and occurrences(old_text, target) != occurrences(
            new_text, target
        ):
            reasons.append("existing_target_changed")
    if len(desired) == 1:
        target = next(iter(desired))
        if edit_distance(new_text, target) > edit_distance(old_text, target):
            reasons.append("target_distance_increased")
    if old_text == new_text and _score(after) <= _score(before):
        reasons.append("no_measured_gain")

    with Image.open(original) as src, Image.open(candidate) as dst:
        if src.size != dst.size:
            return reasons + ["size_changed"]
        a, b = np.asarray(src.convert("RGBA")), np.asarray(dst.convert("RGBA"))
    if not np.array_equal(a[:, :, 3], b[:, :, 3]):
        reasons.append("alpha_changed")
    changed = np.any(a != b, axis=2)
    allowed = np.zeros_like(changed)
    for change in applied:
        rect = rect_from_bbox(change["bbox"])
        if rect:
            x, y, right, bottom = rect
            allowed[y : bottom + 1, x : right + 1] = True
    if (changed & ~allowed).any():
        reasons.append("outside_edit_region")
    if not changed.any():
        reasons.append("no_pixel_change")
    return list(dict.fromkeys(reasons))
