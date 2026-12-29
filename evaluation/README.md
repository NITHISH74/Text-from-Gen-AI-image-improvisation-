# TAGAN evaluation

See the [current real-image results and rating](RETEST.md). The fixture results below predate the live model study.

## Original local results

On Windows x64 with Python 3.12.16, both default and Rust-enabled runs passed the same 78 tests, including 16 added regressions. Python statement coverage was 86.78% overall, 88% for OCR and 74% for VLM management. Two Rust unit tests and four Python parity tests passed. The native path remains opt-in.

The release palette benchmark on a 640×480 PNG with four allowed colors took 53.04 ms in Python and 10.39 ms with Rust, a 5.11× speedup for this workload. Three alternating runs per implementation each used 20 measured iterations after warmup. The benchmark compares identical results with a 20% minimum time saving to tolerate runner noise. A follow-up profile of the original extension found 242 ms of 357 ms in dominant-color processing across 21 calls. The revised version decodes the image once, preserves Pillow median-cut quantization and counts the quantized colors in Rust with stable tie ordering.

## Live CPU OCR

The [recorded results](results.json) include 11 labeled cases for each configuration. Six crops come from an [English poster and French road signs](https://github.com/JaidedAI/EasyOCR/tree/2f77e2e8125d666af859a57d49014731ecbf40c6/examples), one from the bundled scikit-image page sample, and four from generated fine-print, low-contrast, curved and blank fixtures. Crops of one scene are correlated. These are development examples and were used for tuning.

| OCR configuration | Character edits | Reference characters | Character error rate |
| --- | ---: | ---: | ---: |
| English default | 11 | 202 | 5.45% |
| Known language and text size | 6 | 202 | 2.97% |

The second configuration uses French plus English for the signs and small-text mode for the footer, document and fine print. No automatic language selection is implied. The metric uses Levenshtein distance after Unicode NFC normalization, case folding and whitespace normalization. Blank samples contribute no reference characters. Both modes produced an empty result for the blank. Two signs had an extra bracket. Fine print and curved text each retained two errors.

The full core analyzer found the expected text on 10/10 positive prompts and reported missing text on 11/11 unrelated prompts. Those counts use only the missing-text issue. Nine positive reports still needed review for other QA checks. This small set does not establish production precision or recall. Timings include model initialization on first use.

## Reproduction

From the repository root with the project, dev extras and the optional Rust wheel installed, run the following. The live evaluation requires scikit-image, Pillow 10.1 or later and EasyOCR model weights. The download option retrieves checksum-verified example images. EasyOCR also fetches uncached model weights. The remaining checks run without those weights.

    python -m pytest -q tests --cov=tagan
    python -m rust.parity
    python -m evaluation.performance
    python -m evaluation.ocr --download

The local Windows setup already has the release wheel and OCR weights. To use that environment in PowerShell, run the following from the project root.

    $env:EASYOCR_MODULE_PATH = "$PWD\.venv\ocr"
    .\.venv\tagan\Scripts\python.exe -m evaluation.ocr

[CI](../.github/workflows/checks.yml) runs Python coverage, Rust formatting, linting, unit tests, equivalence and relative performance checks. Hosted execution remains unverified. Real Florence and Qwen weights and GPU hardware were not exercised. Model tests use simulated responses to check revision selection, inference failure handling, deduplication and independent validation of saved images. Background tests check gradient reconstruction and exact preservation outside the padded repair region. They do not measure human visual preference.

## Historical fixture rating

**8/10**, up from 7/10. Architecture 2/2, regression coverage 1.75/2, demonstrated image accuracy 1.25/2, reliability 1.5/2 and performance and reproducibility 1.5/2. A larger independent set of generated creatives, real model runs, hosted CI history and visual review of complex repairs would provide stronger evidence.
