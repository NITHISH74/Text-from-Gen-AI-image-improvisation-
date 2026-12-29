# TAGAN | Text QA for images

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![Optional Rust extension](https://img.shields.io/badge/Rust-optional-CE422B)](MIGRATION.md)
[![GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-2E8555)](LICENSE)

**Proofread image text before you publish.**

[Quick start](#get-started) · [Architecture](#architecture) · [App integration](#add-tagan-to-an-existing-python-app)

## What TAGAN does

- Reads text embedded in posters, ads, and banners.
- Compares visible words against the exact copy you provide.
- Flags missing text and readability issues for review.
- Can attempt a local repair and check the result before saving it.
- Returns a structured report for Python apps and batch workflows.

## Methodology

1. **Extract** text, bounding boxes, and confidence scores with OCR.
2. **Compare** the detected text with quoted prompt copy and optional content rules.
3. **Evaluate** readability and visual quality, with optional vision-language assistance.
4. **Repair** selected text regions using local background restoration and text rendering.
5. **Verify** the edited image and roll back changes that fail the checks.

## Tech stack

| Tool | Role |
| --- | --- |
| Python | Public library API and pipeline orchestration |
| EasyOCR | Text recognition and bounding boxes |
| OpenCV and Pillow | Image processing, local restoration, and text rendering |
| PyTorch and Transformers | Optional Florence-2 and Qwen vision-language inference |
| Rust and PyO3 | Optional native extension for color-palette checks |

## Architecture

~~~text
Image + expected copy -> OCR -> QA and optional rules -> Structured report
                                  |
                                  +-> Optional repair -> Recheck -> Output image
~~~

| Module | Responsibility |
| --- | --- |
| [Client](tagan/client.py) | Entry point for analysis and repair |
| [Core](tagan/core) | OCR, readability checks, and scoring |
| [Policy](tagan/policy) | Required copy and other configurable rules |
| [VLM](tagan/vlm) | Optional image understanding and OCR assistance |
| [Auto-fix](tagan/auto_fix) | Repair planning, rendering, and rollback |

## Get started

### 1. Clone the repository

```sh
git clone https://github.com/NITHISH74/Text-from-Gen-AI-image-improvisation-.git
cd Text-from-Gen-AI-image-improvisation-
```

### 2. Create an environment and install TAGAN

Use Python 3.12. On Windows PowerShell run

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install .
```

On macOS or Linux run

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install .
```

EasyOCR may download model weights the first time you analyze an image.

### 3. Check your first image

EasyOCR may download OCR model files on first use.

---

## Quick Start

### Analyze an image

```python
from tagan import analyze_creative

report = analyze_creative(
    image_path="poster.png",
    prompt='Poster with headline "50% OFF Sale Ends June 30"',
)

print(report["status"])
print(report["scores"])
print(report["issues"])
```

### Fix an image

```python
import tagan

result = tagan.fix(
    image="poster.png",
    prompt='Poster with headline "50% OFF Sale Ends June 30"',
)

print(result["fixed_image"])
print(result["original_score"])
print(result["fixed_score"])
print(result["fixes_applied"])
```

Fixed images are saved to:

```text
.tagan_outputs/
```

You can choose a custom output path:

```python
result = tagan.fix(
    image="poster.png",
    prompt='Poster with headline "50% OFF Sale Ends June 30"',
    output_path="outputs/poster_fixed.png",
)
```

---

## Step-by-Step Workflow

### Step 1. Provide an image

```text
poster.png
banner.jpg
educational_graphic.png
event_image.webp
product_visual.jpg
```

### Step 2. Provide the intended prompt

Quoted expected text works best.

```text
Poster with headline "Fresh Start" and footer text "Terms apply"
```

### Step 3. Run analysis

```python
from tagan import analyze_creative

report = analyze_creative(
    "poster.png",
    'Poster with headline "Fresh Start" and footer text "Terms apply"',
)
```

Useful fields:

```python
report["extracted_text"]
report["issues"]
report["suggestions"]
report["scores"]
```

### Step 4. Run auto-fix

```python
import tagan

result = tagan.fix(
    image="poster.png",
    prompt='Poster with headline "Fresh Start" and footer text "Terms apply"',
)
```

Useful fields:

```python
result["fixed_image"]
result["fixes_applied"]
result["report"]["final_validation"]
```

---

## Using Content Rules

Create a `rules.json` file when your image must follow specific text or layout requirements.

```json
{
  "approved_text": ["Fresh Start", "Terms apply"],
  "forbidden_text": ["Wrong Copy", "Placeholder"],
  "required_text": ["Fresh Start", "Terms apply"],
  "case_sensitive_terms": ["TAGAN"],
  "required_disclaimers": [
    {
      "text": "Terms apply",
      "required": true,
      "allowed_regions": ["footer", "lower_third"],
      "min_confidence": 0.65,
      "min_text_height_ratio": 0.015
    }
  ],
  "offer_rules": {
    "required_fields": ["price", "date"],
    "allowed_formats": ["$X.XX", "MM/DD/YYYY"]
  },
  "date_rules": {
    "format": "MM/DD/YYYY",
    "future_only": true
  }
}
```

Use rules during analysis:

```python
report = analyze_creative(
    "poster.png",
    'Poster with headline "Fresh Start"',
    rules_path="rules.json",
)
```

Use rules during auto-fix:

```python
result = tagan.fix(
    image="poster.png",
    prompt='Poster with headline "Fresh Start"',
    rules_path="rules.json",
)
```

---

## Runtime Modes

TAGAN can run in different runtime modes.

| Mode | Description |
| --- | --- |
| `core` | CPU-first OCR and rules |
| `lightweight` | Lightweight VLM-assisted workflow |
| `advanced` | Advanced VLM-assisted workflow |
| `auto` | Automatically selects the best available mode |

```python
from tagan import TAGAN

tagan = TAGAN(mode="auto")

result = tagan.fix(
    image="poster.png",
    prompt='Poster with headline "Fresh Start"',
)
```

---

## Example Use Cases

- Fix text in AI-generated posters
- Validate labels in educational graphics
- Check event titles and dates
- Review product images with visible text
- Detect missing required text
- Correct misspelled visible text
- Batch-check generated visual assets

---

## Project Structure

```text
tagan/
  core/       OCR, text QA, scoring, visual quality
  policy/     Optional content rules validation
  vlm/        Visual-language model layer
  auto_fix/   Auto-fix planner and rendering engine
  runtime/    Runtime backend selection
  schemas/    Report schemas
  utils/      Image helpers

tests/        Unit and integration tests
examples/     Demo scripts
```

---

## License

Licensed under [GNU-3.0](LICENSE).

## Output safety and optional quality controls

Existing calls continue to use English OCR and the original background fill. Use these options when the input warrants them.

```python
from tagan import TAGAN, review_reasons

client = TAGAN(mode="core", languages=["fr", "en"], small_text=True)
report = client.analyze("poster.png", 'Headline "Musée du Louvre"')
print(review_reasons(report))
result = client.fix("poster.png", 'Headline "Musée du Louvre"', inpaint=True)
print(result["fixed_image"])
```

- Choose a compatible EasyOCR language group. Additional weights may download on first use. Small-text mode increases resolution up to 3× within a 2560-pixel budget when possible and maps boxes back to source coordinates. It can increase latency.
- Automatic repair checks placement, faces, surrounding detail and existing lettering. It estimates type and background locally. Inpainting remains optional. Logos, stylized fonts and shadows need visual review. Inspect `result["report"]["phase_4_report"]["decision"]` for `accepted`, `unchanged` or `rolled_back`. Unsafe edits can return the original image. See the [240-image retest](evaluation/RETEST.md).
- The source image cannot be its own destination. Existing explicit outputs require `overwrite=True`. Automatic filenames receive a unique suffix on collision. TAGAN stages the image and runs final analysis before publishing it. A completed analysis may still report a failing score. On POSIX, no-overwrite publication requires hard-link support.
- Numeric zero is honored for both color limits. Use omitted or null fields for defaults. A visual score of 100 without detected text does not prove legibility. Check `review_reasons(report)` for missing text and independent creative and policy statuses. A blank design can be intentional.
- For offline VLM deployments set `TAGAN_FLORENCE_REVISION` and `TAGAN_QWEN_REVISION` to reviewed 40-character snapshot commit IDs present in the local model cache. The values are optional for compatibility. Keep them fixed throughout a process. Loading custom model code requires trusting its source.

See [evaluation and reproduction](evaluation/README.md) and [the original migration baseline](MIGRATION.md).
