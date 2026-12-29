# TAGAN - AI Visual Text QA and Auto-Fix

> AI-generated images still fail badly at text. TAGAN checks, validates, repairs, and re-inserts text in generated visuals — automatically.

![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square)
![License](https://img.shields.io/badge/License-GPL--3.0-green?style=flat-square)
![Status](https://img.shields.io/badge/Status-Active-brightgreen?style=flat-square)

---
TAGAN is a general-purpose system for checking and fixing text inside generated images.

AI-generated visuals are used in posters, banners, educational graphics, event images, product visuals, UI mockups, social posts, and many other assets. These images often look good visually, but the text inside them can be wrong, missing, distorted, or hard to read.

TAGAN helps solve that problem by analyzing the image, comparing visible text with the prompt, detecting issues, planning fixes, and generating a corrected image.

---

## The Problem

AI image generators are still weak at reliable text.

| Common issue | Why it matters |
| --- | --- |
| Misspelled text | Makes the image look unprofessional |
| Missing expected words | The output no longer matches the prompt |
| Wrong dates, titles, labels, or prices | Important information becomes incorrect |
| Tiny or low-contrast text | Viewers cannot read the image clearly |
| Crowded layouts | The final asset becomes hard to understand |
| Manual review | Checking every generated image takes time |

---

## How TAGAN Helps

TAGAN acts like a quality layer for generated images.

```text
Generated Image + Prompt
        |
        v
OCR + Text QA + Visual Understanding
        |
        v
Issue Detection + Scoring
        |
        v
Auto-Fix Planning
        |
        v
Text Removal + Text Reinsertion
        |
        v
Final Validation + Fixed Image
```

---

## Main Capabilities

### 1. Text QA

TAGAN extracts and checks visible text.

- Detects spelling mistakes
- Finds missing expected text
- Finds irrelevant or mismatched text
- Flags unreadable text
- Scores text accuracy and readability

### 2. Prompt Alignment

TAGAN compares the image text with the original prompt.

- Checks whether requested text appears in the image
- Detects when generated text has changed meaning
- Helps restore prompt-aligned copy during auto-fix

### 3. Optional Content Rules

TAGAN can also validate images against a custom rules file.

This is optional. It can be used for any structured content requirement, such as:

- Required labels
- Forbidden words
- Required disclaimer text
- Date or price format checks
- Approved text lists
- Allowed color palettes

### 4. VLM-Assisted Understanding

When available, TAGAN can use a visual-language model layer for additional image understanding.

- Scene analysis
- Object checks
- Layout checks
- OCR fallback support

### 5. Auto-Fix Engine

TAGAN can create a corrected image.

- Plans fixes from detected issues
- Removes incorrect text regions
- Repairs expected text
- Reinserts corrected text
- Chooses placement, font size, color, and alignment
- Runs final validation after fixing

---

## Output

`tagan.fix(...)` returns a fixed image and a structured report.

```json
{
  "original_score": 72,
  "fixed_score": 88,
  "issues_found": [],
  "fixes_applied": [],
  "confidence": 0.82,
  "fixed_image": ".tagan_outputs/poster_tagan_fixed.png",
  "report": {
    "phase_1_report": {},
    "phase_2_report": {},
    "vlm_analysis": {},
    "phase_4_report": {},
    "final_validation": {}
  }
}
```

---

## Installation

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd Text-from-Gen-AI-image-improvisation-
```

### 2. Create a virtual environment

Windows:

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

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
