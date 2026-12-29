# TAGAN guarded repair retest

**6.5/10**, up from 6/10 in the [original study](STUDY.md). This is an engineering judgment. Safer output earns the increase. Limited repair coverage and missed text problems still require human review.

## Results

The same 240 SD3 inputs produced identical analysis results with VLM disabled. All 152 review and 88 fail decisions matched. OCR matched 52 normalized targets. Missing-text flags agreed with 144 of 204 clear visual labels (70.6%). The remaining 36 were uncertain. The labels came from one AI reviewer. This sample informed development, so independent human evaluation remains outstanding.

| OCR distance to target on the first 16 inputs | Better | Same | Worse |
|---|---:|---:|---:|
| Standard before | 2 | 2 | 12 |
| Standard after | 0 | 16 | 0 |
| Inpainting before | 2 | 2 | 12 |
| Inpainting after | 0 | 16 | 0 |

All 32 new outputs retained the originals. Abstention avoided damage and lost two potential OCR improvements per mode.

The additional standard repair screen used fresh analysis reports for all 240 images. It left 238 alone and reanalyzed both proposed edits. Image 12300 reverted after visual and overall scores fell. Image 5290 changed from "what the bleeep is enegy" to "what the bleep is energy?" with OCR distance 3 to 0 and score 88 to 92. All 9,406 changed pixels were inside the repair area. The text was legible with a slight font difference and residual shadow. It still needs review.

Live CPU inference on three matched images per model yielded identical model text across runs. Florence-2-base used TAGAN. Qwen2.5-VL 7B used llama.cpp Q4_K_M with responses replayed through TAGAN. With primary OCR suppressed for the fallback test, both recovered "Stronger God" on 5266. Verification blocked Qwen's spurious "S" on 5265 and also withheld a valid "Happy Holidays" on 8775. This small diagnostic cannot establish general model accuracy.

## Changes and checks

1. Deduplicate placements by target.
2. Require localized evidence for replacements.
3. Protect faces, existing text and detailed backgrounds with detection and heuristics.
4. Match approximate lettering and orientation.
5. Restore the local background around glyphs.
6. Verify text, scores and pixel boundaries before publication and revert regressions.
7. Normalize model responses and corroborate fallback readings with another OCR pass.

Both Python and optional Rust runs passed 95 tests each. Python coverage was 86%. Four parity checks passed. The local palette benchmark measured 56.63 ms Python and 11.08 ms native (5.11x for that operation).

## Reproduction

Use the [study setup](STUDY.md) and cached images, OCR weights and model runtimes. From the repository root in PowerShell run

```powershell
$env:EASYOCR_MODULE_PATH="$PWD\.venv\ocr"
$env:HF_HOME="$PWD\.venv\hf"
$env:HF_HUB_OFFLINE="1"
$env:OMP_NUM_THREADS="3"
$python=".venv/tagan/Scripts/python.exe"
& $python -m evaluation.generated --after
& $python -m evaluation.generated --after --repair
& $python -m evaluation.screen
.venv/live/Scripts/python.exe -m evaluation.live_models florence --after
.venv/live/Scripts/python.exe -m evaluation.live_models qwen --after
& $python -m evaluation.replay_models --after
& $python -m evaluation.summarize
& $python -m evaluation.gallery --compare
```

See [comparison data](comparison.json), [screen decisions](after/screen.json) and the [local gallery](../.venv/guarded-review.html).
