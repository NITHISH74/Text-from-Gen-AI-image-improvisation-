# TAGAN migration and performance review

## Scope

The [source inventory](rust/INVENTORY.md) indexes the 54 original Python files by function, imports, call sites and explicit exceptions. It is a static index. Dynamic imports, inference and hardware-dependent branches require runtime checks.

| Component | Data flow and decision |
| --- | --- |
| examples, tagan/__init__, client | CLI and Python callers supply images, prompts and optional rules. Preserve Python signatures and JSON output. |
| runtime | Inspect RAM, CUDA, VRAM and model caches to select a backend. Keep platform detection in Python. |
| utils, core, schemas | Validate files, extract OCR boxes, optionally merge fallback results, check text and visual quality, score and assign status. Preserve EasyOCR, spellchecker, difflib, NumPy and OpenCV semantics. |
| policy | Read JSON, validate text, disclaimers, offers and colors, attach a separate policy report. Port only RGB counting. Pillow still decodes, resizes and quantizes. |
| vlm | Preserve Florence-2-base, Qwen2.5-VL-7B-Instruct and heuristic paths. Availability and cache contents affect inference. |
| auto_fix | Analyze, plan edits, repair text, sample backgrounds, lay out and draw replacement text, save and reanalyze. Keep Pillow and font selection unchanged. |
| tests | Keep the five original test modules as the regression suite. Add independent comparisons under rust. |

Configuration includes TAGAN_ENABLE_REAL_VLM, TAGAN_MODEL_CACHE_DIR, HF_HOME, TRANSFORMERS_CACHE and HUGGINGFACE_HUB_CACHE. EasyOCR may fetch weights on first use. No live model downloads or GPU measurements were required for the comparison. The fixture replays synthetic OCR data.

## Enable and reverse

From the repository root on this machine, use the already installed release wheel in the isolated environment. Run this in PowerShell.

    .\.venv\tagan\Scripts\Activate.ps1
    python -m rust.parity
    python -m rust.bench --time
    python -m rust.bench --native --time

For a fresh build, install the original project and its dev dependencies, Rust stable and a compatible linker. With a virtual environment active, run the following from the root.

    python -m pip install -e ".[dev]" maturin
    cd rust
    cargo fmt --check
    cargo clippy -- -D warnings
    cargo test
    maturin develop --release
    cd ..

Windows verification used CPython 3.12.16, Rust 1.101 GNU, the Rust bundled GCC linker and LLVM-MinGW dlltool. The wheel is specific to Windows x64 and CPython 3.12.

To opt in, call these lines before starting workers, then use the normal TAGAN API.

    import tagan_palette
    tagan_palette.enable()

This replaces the private palette function for the entire process. Call tagan_palette.disable() to restore it. With no opt-in, TAGAN works without the extension. Recheck compatibility when upgrading TAGAN. The extension expects the normal validated RGB rules. It is not an independent implementation of the app.

## Evidence

Fast Anything 4.0.1 session my8rjrp8-91e4961c35 flagged variable pytest stdout. The deterministic follow-up my8rndpz-33b1d1b5e2 passed both output checks and counted 1,209,600 color_distance calls across 21 invocations, accounting for 20.3% of sampled self time. To repeat, run fast-anything scan --json -- python -m rust.bench.

| Metric | Python | Rust release |
| --- | ---: | ---: |
| Median palette analysis, 20 iterations after one warmup | 51.33 ms | 13.23 ms |
| Peak process working set | 43,372,544 bytes | 43,556,864 bytes |
| Existing suite | 62 passed | 62 passed |

This is a 3.88× speedup for one seeded 640×480 PNG and four approved colors, including decoding and quantization. All sampled pixels in this benchmark were rejected. Other palettes and workloads may differ. Memory was similar. No whole-pipeline speedup is established. Without color rules this path is skipped.

Python computes the first rejected integer squared distance using the original exponent, preserving floating-point boundaries. Rust checks the same strict neutral conditions and counts pixels using integer distances. The ratio is still divided in Python. No tolerance or output masking was used. Benchmark JSON matched [the saved baseline](rust/golden/palette.json) byte for byte.

Four Python integration tests cover 40 generated cases, 18 threshold cases, activation and reversal, and complete report, fix result and PNG equality with replayed OCR. Rust formatting, Clippy with warnings denied and one Rust unit test passed. To rerun the existing suite with acceleration enabled, use the following.

    python -c "import tagan_palette, pytest; tagan_palette.enable(); raise SystemExit(pytest.main(['-q','tests']))"

## Engineering assessment — 7/10

The score weights architecture 2/2, regression tests 1.5/2, demonstrated real-image accuracy 1/2, reliability 1/2 and performance and reproducibility 1.5/2. Accuracy points reflect limited evidence. No labeled accuracy percentage is implied. Baseline statement coverage was 82%, with OCR at 35%, hardware detection at 32% and VLM management at 45%.

### Recommendations in priority order

1. Protect original files in auto_fix/engine.py. A caller can supply the source as output_path, and default names collide for images with the same stem and suffix. Save to a unique temporary file, validate it and require explicit overwrite permission. Test failed saves and identical paths.
2. Preserve explicit zero limits in policy/rules.py. A direct reproduction with both color limits set to zero returned 40.0 and 0.25. Distinguish missing values from zero. Add bounds tests before changing this behavior.
3. Create a labeled evaluation set with multilingual, small, curved, low-contrast and intentionally blank text. Measure character error rate, false acceptance, false rejection and unintended edits outside the repair mask. Include cold and warm CPU/GPU runs. The [EasyOCR guide](https://github.com/JaidedAI/EasyOCR) describes model setup and language selection.
4. Surface uncertain outcomes. core/visual_quality.py assigns 100 across visual metrics when no text is extracted. policy/report_builder.py preserves a separate policy status. Document how clients should interpret missing OCR and conflicting statuses before changing scoring.
5. Make environments reproducible. Both opencv-python and opencv-python-headless 5.1.0.95 were installed in the isolated environment. They share cv2. Test a single compatible distribution in clean CI as advised by [OpenCV packaging guidance](https://pypi.org/project/opencv-python/). Pin reviewed model revisions for trust_remote_code loaders, following [Transformers model guidance](https://huggingface.co/docs/transformers/models).
6. Profile real auto-fix workloads. The initial analysis can invoke a VLM and the planner requests a separate analysis of the same source. Count calls and compare adapter settings before sharing results. Preserve independent validation of the edited image.
7. Add textured-background and transparency fixtures. Text removal fills a rounded rectangle with sampled color and auto-fix converts to RGB. Check edge artifacts, alpha loss and font coverage before adopting new rendering algorithms.

These behavior-changing suggestions remain separate from the opt-in performance work.
