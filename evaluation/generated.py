"""Evaluate real generated images through TAGAN's unchanged public core pipeline."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

from evaluation.ocr import distance, normalized
from tagan import analyze_creative, fix

ROOT = Path(".venv")
SRC = ROOT / "sd3"


def observe(report, label):
    text = " ".join(e["text"] for e in report["extracted_text"])
    issues = [i["type"] for i in report["issues"]]
    if "ocr_unavailable" in issues:
        raise RuntimeError("Live OCR unavailable")
    return dict(
        read=text,
        errors=distance(normalized(text), normalized(label)),
        status=report["status"],
        missing="missing_expected_text" in issues,
        score=report["scores"]["overall"],
    )


def compare(source, result):
    pixels = np.array(Image.open(source).convert("RGB"))
    fixed = np.array(Image.open(result["fixed_image"]).convert("RGB"))
    assert pixels.shape == fixed.shape
    mask = np.zeros(pixels.shape[:2], dtype=bool)
    for change in result["fixes_applied"]:
        box = np.asarray(change["bbox"])
        left, top = box.min(axis=0).astype(int)
        right, bottom = box.max(axis=0).astype(int)
        mask[max(top, 0) : bottom + 1, max(left, 0) : right + 1] = True
    changed = (pixels != fixed).any(axis=2)
    return dict(
        changes=len(result["fixes_applied"]),
        pixels=int(changed.sum()),
        outside=int((changed & ~mask).sum()),
    )


def main():
    import torch

    torch.set_num_threads(3)
    parser = argparse.ArgumentParser()
    parser.add_argument("--repair", action="store_true")
    parser.add_argument("--after", action="store_true", help="Keep the original study files intact")
    args = parser.parse_args()
    run = "after" if args.after else "local"
    destination = Path("evaluation") / run
    destination.mkdir(exist_ok=True)
    with (ROOT / "cases.csv").open(encoding="utf-8") as f:
        labels = {row["id"]: row["text"] for row in csv.DictReader(f)}
    folder = ROOT / run / ("repairs" if args.repair else "scores")
    folder.mkdir(parents=True, exist_ok=True)
    ids = (SRC / "ids.txt").read_text().splitlines()
    for index, key in enumerate(ids[:16] if args.repair else ids):
        source = SRC / f"{key}.png"
        output = folder / f"{key}.json"
        label = labels[key]
        prompt = f'Headline "{label}"'
        record = dict(id=key, target=label)
        if args.repair:
            for mode in ("standard", "inpaint"):
                path = folder / f"{key}-{mode}.png"
                result = fix(
                    str(source),
                    prompt,
                    output_path=str(path),
                    overwrite=True,
                    enable_vlm_fallback=False,
                    inpaint=mode == "inpaint",
                )
                record[mode] = {
                    **observe(result["report"]["final_validation"], label),
                    **compare(source, result),
                }
                if args.after:
                    detail = result["report"]["phase_4_report"]
                    for field in ("decision", "skipped", "rejection_reasons"):
                        record[mode][field] = detail[field]
        else:
            report = analyze_creative(str(source), prompt, enable_vlm_fallback=False)
            record.update(observe(report, label))
            if args.after:
                (folder / f"{key}.report").write_text(json.dumps(report))
        output.write_text(json.dumps(record), encoding="utf-8")
        if index % 10 == 0:
            print(index + 1, flush=True)
    rows = [json.loads((folder / f"{i}.json").read_text()) for i in (ids[:16] if args.repair else ids)]
    (destination / f"{folder.name}.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
