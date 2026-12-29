"""Summarize TAGAN performance against the separate target-visibility review."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).parent


def summarize(scores, labels, repairs):
    by_id = {row["id"]: row for row in scores}
    if len(by_id) != len(scores) or set(by_id) != set(labels):
        raise ValueError("Mismatched image IDs")
    matrix = Counter((labels[r["id"]], r["missing"]) for r in scores)
    tp, fp = matrix["no", True], matrix["yes", True]
    fn, tn = matrix["no", False], matrix["yes", False]
    metrics = {
        "images": len(scores),
        "statuses": dict(Counter(r["status"] for r in scores)),
        "uncertain": sum(v == "uncertain" for v in labels.values()),
        "empty_reads": sum(not r["read"] for r in scores),
        "exact_target_reads": sum(r["errors"] == 0 for r in scores),
        "true_alert": tp,
        "false_alert": fp,
        "missed_problem": fn,
        "correct_clear": tn,
        "accuracy": (tp + tn) / (tp + fp + fn + tn),
        "precision": tp / (tp + fp),
        "recall": tp / (tp + fn),
    }
    for mode in ("standard", "inpaint"):
        pairs = [(by_id[r["id"]], r[mode]) for r in repairs]
        metrics[mode] = {
            "images": len(pairs),
            "better": sum(b["errors"] < a["errors"] for a, b in pairs),
            "worse": sum(b["errors"] > a["errors"] for a, b in pairs),
            "same": sum(b["errors"] == a["errors"] for a, b in pairs),
            "score_increased": sum(b["score"] > a["score"] for a, b in pairs),
            "outside_reported_boxes": sum(b["outside"] > 0 for _, b in pairs),
            "median_percent_changed": 100 * median(b["pixels"] for _, b in pairs) / (832 * 480),
            "unchanged_images": sum(b["pixels"] == 0 for _, b in pairs),
        }
    return metrics


if __name__ == "__main__":
    with (ROOT / "visual_labels.csv").open(encoding="utf-8") as stream:
        labels = {row["id"]: row["target_visible"] for row in csv.DictReader(stream)}
    comparison = {}
    for run in ("baseline", "after"):
        scores = json.loads((ROOT / run / "scores.json").read_text())
        repairs = json.loads((ROOT / run / "repairs.json").read_text())
        comparison[run] = summarize(scores, labels, repairs)
    screen = json.loads((ROOT / "after/screen.json").read_text())
    if {r["id"] for r in screen} != set(labels) or len(screen) != len(labels):
        raise ValueError("Incomplete repair screening")
    comparison["screen"] = dict(Counter(r["decision"] for r in screen))
    print(json.dumps(comparison, indent=2))
