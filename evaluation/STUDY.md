# Original Stable Diffusion 3 visual QA study

See the [guarded repair retest](RETEST.md) for the current results. These instructions describe the historical run. Current generated-image commands without --after save local measurements separately from the frozen baseline.

## What this measures

This is a local evaluation of the existing TAGAN pipeline. No production code or decision thresholds changed during this study.

The [benchmark](https://huggingface.co/datasets/leffff/Diffusion-Reward-Modeling-for-Text-Rendering-Dataset/tree/0ec4bce48b13570f95609a32fe72c38c40b39c33) contains pre-generated SD3 tensors and target strings. I took the first 240 labeled records in version 1 archive order. The data includes real diffusion outputs across cards, illustrations, posters, clothing and photographs of generated scenes. The archive order is deterministic and the sample is not random. The [TAESD3 decoder](https://huggingface.co/madebyollin/taesd3/tree/d58dcaccd2b36fcb7a6b9e93c1cc507acab5a778) reconstructs 832 × 480 RGB images from the archived tensors. Fine details may differ from the full SD3 decoder.

I compared each original to its requested phrase in a contact sheet, with selected full-size checks. I recorded these [visibility labels](visual_labels.csv) before analyzing the detector results. This was one AI-assisted visual review, with the expected wording visible. There was no independent human panel. Case, layout and incidental punctuation were allowed. Obvious spelling changes, omitted words, added words within the phrase and missing phrases count as problems. Uncertain readings are excluded from the classification metrics. The labels assess the target phrase and do not transcribe every word on each image.

The pipeline received a standardized quoted headline so background descriptions could not change the expected wording. The classification test uses only the missing_expected_text issue. The top-level pass, review and fail statuses cover more conditions. Whole-image OCR edit distance counts extra text, including legitimate credits. It is useful for comparing the same image before and after repair but cannot isolate OCR mistakes from generation mistakes.

## How to repeat

Use the repository root. Large inputs, model weights, PNGs and the local HTML gallery live under the ignored .venv directory. The committed evaluation scripts and small result files remain separate. Use a fresh evaluation folder for new runs because per-image JSON files are cached by image ID.

1. Run python -m evaluation.fetch_sd3 to verify or fetch the CSV and first 45,000,000 bytes of the archive. The script checks SHA-256 for both. The decoder reads only bfloat16 storage, never the embedded pickle.
2. In an isolated Python 3.12 environment install torch 2.8.0 CPU, torchvision 0.23.0 CPU, transformers 4.53.3, diffusers 0.35.1, timm, einops, accelerate, Pillow, numpy, OpenCV headless, psutil and pyspellchecker. Put the pinned TAESD3 config and safetensors in .venv/weights/tiny. Run python -m evaluation.decode_sd3.
3. In the normal TAGAN environment set EASYOCR_MODULE_PATH to the absolute path of .venv/ocr if using the local cache. Run python -m evaluation.generated, then python -m evaluation.generated --repair. The second command uses the first 16 cases, including already-correct lettering. Both commands explicitly disable VLM fallback to measure core behavior.
4. Run python -m evaluation.summarize and python -m evaluation.gallery. The local comparison page embeds the original PNG bytes and both saved outputs. The outside-box measurement uses the union of reported final action rectangles. Merged replacement records can omit part of the original removal region, so this is an inspection flag and does not by itself prove damage.
5. For live model evaluation use the isolated environment from step 2. Use the [Microsoft Florence-2-base snapshot](https://huggingface.co/microsoft/Florence-2-base/tree/5ca5edf5bd017b9919c05d08aebef5e4c7ac3bac) in .venv/weights/florence. The adapter loads the snapshot's custom Python code locally. Use [Qwen2.5-VL-7B-Instruct GGUF](https://huggingface.co/ggml-org/Qwen2.5-VL-7B-Instruct-GGUF/tree/508edd0afaa66bb9e9f40587acc2184f02daf1f6) Q4_K_M with the Q8_0 vision projector in .venv/weights/qwen, and the [Windows CPU runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13801) in .venv/llama. Run python -m evaluation.live_models florence, python -m evaluation.live_models qwen and python -m evaluation.replay_models. No target phrase is provided during inference.

Florence runs through TAGAN's adapter with explicit rejection of fallback responses. Qwen uses TAGAN's JSON instruction with llama.cpp. It tests the quantized model and replay through TAGAN's parser. It does not exercise the full precision Transformers loader. Both models ran on CPU because the GPU was occupied. Florence timings exclude model loading. Qwen timings include loading the executable and weights for each image. Do not compare those timings directly.

## Live model findings

| Case | Visual reference | Florence caption | Qwen text regions |
| --- | --- | --- | --- |
| 5265 | No visible headline | Described the man and robot without quoting a headline | Reported an unsupported S at 0.95 confidence |
| 5266 | Stronger God | Read both words but described mixed case as capitals | Read both words, returning confidence 100 |
| 8775 | Happy Holidays | Read the cursive phrase but added unsupported scene details | Read both words, returning confidence High |

See [Florence responses](baseline/florence.json), [Qwen responses](baseline/qwen.json) and [replayed outputs](baseline/replayed.json). Both models recovered the two clear phrases without the original prompt. These six runs are diagnostic examples, too small to estimate either model's accuracy.

On an empty OCR record, Florence contributed no text regions. The captions contain correct text but TAGAN's merge step consumes structured text regions only. Qwen supplied three regions including the unsupported S. Production parsing clamps 100 to 1.0, maps High to 0.65 and preserves 0.95. These scores cannot be treated as calibrated probabilities. Qwen also returned descriptive layout fields where downstream processing expects numbers. Prioritize a typed output contract, validation against image evidence and explicit abstention before enabling automatic changes from those suggestions.
## Results and decision

**Updated rating 6/10. Require visual review before accepting any repair.** The previous 8/10 relied heavily on passing regressions and small fixtures. The new tests expose low agreement with visual judgments and frequent damage during repair. This is an engineering judgment, not an accuracy percentage.

| Evidence | Result |
| --- | --- |
| Core analysis on 240 images | 0 pass, 152 review required, 88 fail |
| Exact normalized full OCR string vs target | 52/240, with 10 empty reads |
| Visibility review | 134 visible, 70 incorrect or absent, 36 uncertain |
| Missing-text flag on the 204 clear cases | 37 true alerts, 27 false alerts, 33 missed problems, 107 correct clears |
| Flag agreement, precision and recall | 70.6%, 57.8%, 52.9% |
| Existing regression tests | 78 passed |

The missing-text flag is deliberately narrower than the full issue list. TAGAN can label a close match as a spelling issue instead. A missed missing-text alert does not mean that the whole creative passed. Extra text on an image can spoil the exact OCR match even when the intended words are visible.

### Visual repair audit

I reviewed all 32 outputs alongside the 16 originals. The single untouched pair retained the correct lettering on 5266. Every other pair showed at least one reason to withhold automatic approval. No pixels changed outside the reported rectangles. The rectangles themselves sometimes included artwork or faces.

| Metric across 16 inputs | Standard | Inpainting |
| --- | ---: | ---: |
| Closer to / same distance / farther from the text target | 2 / 2 / 12 | 2 / 2 / 12 |
| TAGAN score increased | 14 | 13 |
| Score increased while OCR distance worsened | 11 | 10 |
| Median share of pixels changed | 8.70% | 9.86% |

| ID | Visual finding in the saved pair |
| --- | --- |
| 5265 | Both modes added the absent phrase twice over the subject. Score rose from 25 to 92. |
| 0 | Replaced the curved heading and layered extra text across the heart. Inpainting streaked the background. |
| 8775 | Replaced legible script with repeated text and an erroneous word. Standard fill flattened the mailbox and inpainting smeared the dog. |
| 5266 | Both modes left the correctly rendered phrase unchanged. |
| 10530 | Added text over a face and overlapping fragments below it despite improved OCR distance. |
| 1 | Added an extra word on the pumpkin. Both modes damaged the sky. |
| 1755 | Left the original lettering in place and added two copies over the portrait. |
| 8776 | Added an unrelated word above the card and repeated the name. |
| 3510 | Lost the slanted script and damaged the card edges. |
| 12285 | Added a repeated sentence across panels instead of fitting it inside the speech bubbles. |
| 7020 | Added text over the rabbit and an unrelated word. |
| 5267 | Repeated the long title across the illustration. OCR edit distance rose from 10 to 84. |
| 10531 | Obscured the moon and left a stray word. |
| 2 | Replaced the script heading and added overlapping copies on the cake. |
| 1756 | Introduced stray text and damage on the banknote despite reduced edit distance. |
| 8777 | Added the requested name twice, including over faces. |

### Priorities

1. Deduplicate planned actions by normalized target and overlapping destination. Require exactly one approved placement per intended occurrence.
2. Protect faces, artwork, unrelated text and existing correct lettering. Abstain if there is no safe placement or the style cannot be recovered.
3. Compare target counts, text fidelity, overlap and background continuity before accepting the candidate. Retain the original on regression and ask for review when uncertain.
4. Validate the VLM output contract before merging text. Test again on a fresh, independently human-labeled set with matched transcription and region annotations.

The [raw scores](baseline/scores.json), [repair measures](baseline/repairs.json) and [visibility judgments](visual_labels.csv) support recalculation. See the locally generated [comparison gallery](../.venv/visual-review.html). The HTML file embeds all 48 images. It stays in the local evaluation cache so generated assets are not committed.
