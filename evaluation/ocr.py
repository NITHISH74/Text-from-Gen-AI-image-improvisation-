"""Opt-in live CPU OCR evaluation. No production images are transmitted."""

import argparse
import hashlib
import json
import tempfile
import time
import unicodedata
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tagan import analyze_creative
from tagan.core.ocr import extract_text

BASE = "https://raw.githubusercontent.com/JaidedAI/EasyOCR/2f77e2e8125d666af859a57d49014731ecbf40c6/examples/"
DIGESTS = {
    "english.png": "f9f8c82b6b15ac6c9367c7939129395d6c45a882a2dadde33aaa810da4d450d5",
    "french.jpg": "549784c349af8a87d53e2fec897d03aa800ed73a64bb9d8de60485cdd71d1e98",
}


def samples(cache, download):
    import skimage

    for name, digest in DIGESTS.items():
        path = cache / name
        if not path.exists() and download:
            cache.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(BASE + name, timeout=30) as response:
                path.write_bytes(response.read())
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected sample content for {name}")
    with Image.open(cache / "english.png") as poster:
        yield (
            "headline",
            poster.crop((210, 16, 700, 80)),
            "Reduce your risk of coronavirus infection",
            ["en"],
        )
        yield "footer", poster.crop((590, 416, 700, 475)), "World Health Organization", ["en"]
    with Image.open(cache / "french.jpg") as photo:
        for name, box, label in [
            ("palace", (255, 305, 490, 400), "Palais du LOUVRE"),
            ("arts", (238, 405, 518, 490), "LES ARTS DÉCORATIFS"),
            ("museum", (256, 520, 495, 605), "Musée du LOUVRE"),
            ("theatre", (195, 625, 374, 715), "Théâtre du PALAIS-ROYAL"),
        ]:
            yield name, photo.crop(box), label, ["fr", "en"]
    with Image.open(Path(skimage.__file__).parent / "data/page.png") as page:
        yield "document", page.crop((0, 0, 314, 40)), "Region-based segmentation", ["en"]
    for name, label, size, ink in [
        ("fine-print", "Offer ends today", 11, 0),
        ("low-contrast", "Summer Sale", 26, 185),
        ("curved", "Market Days", 24, 0),
        ("blank", "", 20, 0),
    ]:
        page = Image.new("RGB", (300, 64), "white")
        ImageDraw.Draw(page).text(
            (12, 12), label, font=ImageFont.load_default(size=size), fill=(ink,) * 3
        )
        if name == "curved":
            import numpy as np

            pixels = np.array(page)
            for x in range(page.width):
                pixels[:, x] = np.roll(pixels[:, x], int(12 * np.cos(x / 29)), axis=0)
            page = Image.fromarray(pixels)
        yield name, page, label, ["en"]


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row = row, [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
    return row[-1]


def normalized(s):
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".venv"))
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for name, image, label, languages in samples(args.cache, args.download):
            path = Path(folder) / (name + ".png")
            image.save(path)
            for mode in ("default", "configured"):
                start = time.perf_counter()
                options = (
                    {}
                    if mode == "default"
                    else dict(
                        languages=languages, small_text=name in {"fine-print", "footer", "document"}
                    )
                )
                result = extract_text(str(path), **options)
                if result.error:
                    raise RuntimeError(result.error)
                text = " ".join(entry["text"] for entry in result.extracted_text)
                seconds = round(time.perf_counter() - start, 3)
                checks = {}
                if mode == "configured":
                    # Test only expected-text matching. Other QA issues may affect status.
                    for key, expected in [("positive", label), ("negative", "Winter Clearance 831")]:
                        if not expected:
                            continue
                        report = analyze_creative(
                            str(path), f'Headline "{expected}"', enable_vlm_fallback=False, **options
                        )
                        checks[key] = {
                            "found": not any(
                                i["type"] == "missing_expected_text" for i in report["issues"]
                            ),
                            "status": report["status"],
                        }
                rows.append(
                    dict(
                        case=name,
                        mode=mode,
                        expected=label,
                        observed=text,
                        checks=checks,
                        errors=distance(normalized(label), normalized(text)),
                        characters=len(normalized(label)),
                        seconds=seconds,
                    )
                )
    print(json.dumps(rows, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
