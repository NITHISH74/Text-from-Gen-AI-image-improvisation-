"""VLM adapter registry, fallback routing, and OCR/VLM merging."""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

from PIL import Image

from tagan.core.ocr import OCRResult
from tagan.schemas.report_schema import ExtractedText
from tagan.vlm.base_vlm import BaseVLM
from tagan.vlm.schemas import ImageUnderstanding, VLMAnalysis, empty_understanding


class FlorenceAdapter(BaseVLM):
    """Florence-2 adapter.

    The adapter attempts real model loading only when `TAGAN_ENABLE_REAL_VLM=1`.
    Otherwise it returns deterministic local heuristics so the library remains
    usable in CPU-only or offline test environments.
    """

    model_name = "microsoft/Florence-2-base"
    _model_cache: Any = None
    _cache_key: tuple | None = None
    _processor_cache: Any = None
    _device: str = "cpu"

    def load_model(self) -> None:
        if not self.real_vlm_enabled:
            self.load_error = "Real VLM execution is disabled."
            return
        self.load_error = ""
        key = (
            self.model_name,
            self.model_cache_dir,
            self.local_files_only,
            os.getenv("TAGAN_FLORENCE_REVISION"),
        )
        if FlorenceAdapter._model_cache is not None and FlorenceAdapter._cache_key == key:
            return
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoProcessor
        except ImportError as exc:
            self.load_error = f"Florence-2 dependencies are unavailable: {exc}"
            return

        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device == "cuda" else torch.float32
        load_kwargs = _model_load_kwargs(self.model_cache_dir, self.local_files_only, key[-1])
        try:
            FlorenceAdapter._model_cache = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=dtype,
                trust_remote_code=True,
                **load_kwargs,
            )
            FlorenceAdapter._processor_cache = AutoProcessor.from_pretrained(
                self.model_name,
                trust_remote_code=True,
                **load_kwargs,
            )
        except Exception as exc:
            self.load_error = (
                "Florence-2 model is not available locally. Download it explicitly or set "
                f"TAGAN_MODEL_CACHE_DIR to a local cache path. Details: {exc}"
            )
            FlorenceAdapter._model_cache = None
            FlorenceAdapter._processor_cache = None
            return
        FlorenceAdapter._model_cache.to(device)
        FlorenceAdapter._model_cache.eval()
        FlorenceAdapter._device = device

        FlorenceAdapter._cache_key = key

    def analyze_image(self, image_path: str, prompt: str = "") -> ImageUnderstanding:
        self.load_model()
        if not self.load_error and FlorenceAdapter._model_cache and FlorenceAdapter._processor_cache:
            try:
                caption = _run_florence_caption(
                    FlorenceAdapter._model_cache,
                    FlorenceAdapter._processor_cache,
                    image_path,
                    FlorenceAdapter._device,
                )
                return _understanding_from_model_text(image_path, prompt, caption)
            except Exception as exc:
                self.load_error = (
                    f"Florence-2 inference failed; using heuristic fallback. Details: {exc}"
                )
                return _heuristic_understanding(image_path, prompt)
        return _heuristic_understanding(image_path, prompt)


class QwenVLAdapter(BaseVLM):
    """Qwen2.5-VL adapter with the same lazy/offline behavior as Florence."""

    model_name = "Qwen/Qwen2.5-VL-7B-Instruct"
    _model_cache: Any = None
    _cache_key: tuple | None = None
    _processor_cache: Any = None

    def load_model(self) -> None:
        if not self.real_vlm_enabled:
            self.load_error = "Real VLM execution is disabled."
            return
        self.load_error = ""
        key = (
            self.model_name,
            self.model_cache_dir,
            self.local_files_only,
            os.getenv("TAGAN_QWEN_REVISION"),
        )
        if QwenVLAdapter._model_cache is not None and QwenVLAdapter._cache_key == key:
            return
        try:
            import torch
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        except ImportError as exc:
            self.load_error = f"Qwen2.5-VL dependencies are unavailable: {exc}"
            return

        model_kwargs: dict[str, Any] = {
            "torch_dtype": "auto",
            "trust_remote_code": True,
            **_model_load_kwargs(self.model_cache_dir, self.local_files_only, key[-1]),
        }
        if torch.cuda.is_available():
            model_kwargs["device_map"] = "auto"
        else:
            model_kwargs["low_cpu_mem_usage"] = True
        try:
            QwenVLAdapter._model_cache = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                self.model_name,
                **model_kwargs,
            )
        except Exception as exc:
            self.load_error = (
                "Qwen2.5-VL model is not available locally. Download it explicitly or set "
                f"TAGAN_MODEL_CACHE_DIR to a local cache path. Details: {exc}"
            )
            QwenVLAdapter._model_cache = None
            QwenVLAdapter._processor_cache = None
            return
        if not torch.cuda.is_available():
            QwenVLAdapter._model_cache.to("cpu")
        QwenVLAdapter._model_cache.eval()
        try:
            QwenVLAdapter._processor_cache = AutoProcessor.from_pretrained(
                self.model_name,
                **_model_load_kwargs(self.model_cache_dir, self.local_files_only, key[-1]),
            )
        except Exception as exc:
            self.load_error = (
                "Qwen2.5-VL processor is not available locally. Download it explicitly or set "
                f"TAGAN_MODEL_CACHE_DIR to a local cache path. Details: {exc}"
            )
            QwenVLAdapter._model_cache = None
            QwenVLAdapter._processor_cache = None
            return

        QwenVLAdapter._cache_key = key

    def analyze_image(self, image_path: str, prompt: str = "") -> ImageUnderstanding:
        self.load_model()
        if not self.load_error and QwenVLAdapter._model_cache and QwenVLAdapter._processor_cache:
            try:
                output = _run_qwen_analysis(
                    QwenVLAdapter._model_cache,
                    QwenVLAdapter._processor_cache,
                    image_path,
                    prompt,
                )
                return _understanding_from_model_text(image_path, prompt, output)
            except Exception as exc:
                self.load_error = (
                    f"Qwen2.5-VL inference failed; using heuristic fallback. Details: {exc}"
                )
                return _heuristic_understanding(image_path, prompt)
        return _heuristic_understanding(image_path, prompt)


class VLMManager:
    """Factory/registry for VLM adapters and fallback routing."""

    def __init__(
        self,
        *,
        default_adapter: str = "florence",
        ocr_confidence_threshold: float = 0.55,
        real_vlm_enabled: bool | None = None,
        model_cache_dir: str | None = None,
        local_files_only: bool = True,
    ) -> None:
        self.default_adapter = default_adapter
        self.ocr_confidence_threshold = ocr_confidence_threshold
        self.real_vlm_enabled = real_vlm_enabled
        self.model_cache_dir = model_cache_dir
        self.local_files_only = local_files_only
        self.last_error = ""
        self._registry: dict[str, type[BaseVLM]] = {
            "florence": FlorenceAdapter,
            "qwen": QwenVLAdapter,
        }
        self._adapter_cache: dict[str, BaseVLM] = {}

    def register_adapter(self, name: str, adapter_cls: type[BaseVLM]) -> None:
        """Register a new adapter without changing manager internals."""

        self._registry[name] = adapter_cls

    def get_adapter(self, name: str | None = None) -> BaseVLM:
        """Return a cached adapter instance."""

        adapter_name = name or self.default_adapter
        if adapter_name not in self._registry:
            raise ValueError(f"Unknown VLM adapter: {adapter_name}")
        if adapter_name not in self._adapter_cache:
            self._adapter_cache[adapter_name] = self._registry[adapter_name](
                real_vlm_enabled=self.real_vlm_enabled,
                model_cache_dir=self.model_cache_dir,
                local_files_only=self.local_files_only,
            )
        return self._adapter_cache[adapter_name]

    def should_use_vlm(self, ocr_result: OCRResult) -> bool:
        """Route to VLM when OCR confidence or availability is weak."""

        return (
            ocr_result.error is not None
            or ocr_result.low_confidence
            or ocr_result.average_confidence < self.ocr_confidence_threshold
        )

    def analyze(
        self,
        image_path: str,
        prompt: str,
        *,
        adapter_name: str | None = None,
        fallback_used: bool = True,
    ) -> VLMAnalysis:
        """Run the selected adapter and return the Phase 3 analysis shape."""

        adapter = self.get_adapter(adapter_name)
        understanding = adapter.analyze_image(image_path, prompt)
        self.last_error = getattr(adapter, "load_error", "")
        from tagan.vlm.layout_validator import LayoutValidator
        from tagan.vlm.object_validator import ObjectValidator
        from tagan.vlm.prompt_alignment import PromptAlignmentValidator
        from tagan.vlm.scene_validator import SceneValidator

        prompt_result = PromptAlignmentValidator().validate(prompt, understanding)
        object_result = ObjectValidator().validate(prompt, understanding)
        layout_result = LayoutValidator().validate(understanding)
        scene_result = SceneValidator().validate(prompt, understanding)

        issues = _dedupe_issues(
            prompt_result.issues + object_result.issues + layout_result.issues + scene_result.issues
        )
        suggestions = _dedupe_suggestions(
            prompt_result.suggestions
            + object_result.suggestions
            + layout_result.suggestions
            + scene_result.suggestions
        )

        return {
            "caption": understanding["caption"],
            "objects": understanding["objects"],
            "scene": understanding["scene"],
            "text_regions": understanding["text_regions"],
            "layout": understanding["layout"],
            "prompt_alignment_score": prompt_result.score,
            "object_validation_score": object_result.score,
            "layout_score": layout_result.score,
            "scene_alignment_score": scene_result.score,
            "issues": issues,
            "suggestions": suggestions,
            "adapter": adapter.model_name,
            "fallback_used": fallback_used,
        }

    def merge_ocr_with_vlm(
        self,
        ocr_result: OCRResult,
        vlm_analysis: VLMAnalysis,
        *,
        verification: OCRResult | None = None,
    ) -> OCRResult:
        """Merge OCR text with VLM text regions using normalized deduplication."""

        existing = {_normalize_text(entry["text"]) for entry in ocr_result.extracted_text}
        merged: list[ExtractedText] = list(ocr_result.extracted_text)
        regions = list(vlm_analysis.get("text_regions", []))
        # Florence emits quoted lettering in prose. Only use it with pixel evidence.
        if verification is not None:
            for phrase in re.findall(
                r'["\u201c]([^"\u201d]{2,160})["\u201d]', vlm_analysis.get("caption", "")
            ):
                regions.append({"content": phrase, "confidence": 0.65})
        for region in regions:
            text = str(region.get("content", "")).strip()
            key = _normalize_text(text)
            if len(key) < 2 or key in existing:
                continue
            confidence = _confidence(region.get("confidence"))
            if confidence < 0.55:
                continue
            if verification is None:
                # Unlocalized legacy suggestions must never authorize a pixel edit.
                merged.append({"text": text, "confidence": confidence, "bbox": []})
            else:
                proof = next(
                    (
                        e
                        for e in verification.extracted_text
                        if e.get("bbox")
                        and e["confidence"] >= 0.65
                        and " ".join(e["text"].casefold().split()) == " ".join(text.casefold().split())
                    ),
                    None,
                )
                if proof is None:
                    continue
                # Never stack a second reading on a conflicting localized detection.
                if any(_intersects(proof["bbox"], e.get("bbox", [])) for e in merged):
                    continue
                merged.append({**proof, "confidence": min(proof["confidence"], confidence)})
            existing.add(key)
        confidences = [entry["confidence"] for entry in merged]
        average = sum(confidences) / len(confidences) if confidences else 0.0
        return OCRResult(
            extracted_text=merged,
            engine=f"{ocr_result.engine}+vlm",
            average_confidence=round(average, 4),
            low_confidence=average < self.ocr_confidence_threshold,
            vlm_fallback_recommended=False,
            error=ocr_result.error,
        )


def _confidence(value) -> float:
    if isinstance(value, str) and value.casefold() in {"low", "medium", "high"}:
        return {"low": 0.25, "medium": 0.5, "high": 0.8}[value.casefold()]
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(number) or not 0 <= number <= 100:
        return 0.0
    return number / 100 if number > 1 else number


def _intersects(a, b):
    if not a or not b:
        return False
    return all(
        max(p[i] for p in a) > min(p[i] for p in b) and max(p[i] for p in b) > min(p[i] for p in a)
        for i in (0, 1)
    )


def _model_load_kwargs(
    model_cache_dir: str | None, local_files_only: bool, revision: str | None = None
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"local_files_only": local_files_only}
    if revision is not None:
        if not re.fullmatch(r"[a-fA-F0-9]{40}", revision):
            raise ValueError("A pinned model revision must be a full 40-character commit ID")
        kwargs["revision"] = revision
    if model_cache_dir:
        kwargs["cache_dir"] = model_cache_dir
    return kwargs


def _heuristic_understanding(image_path: str, prompt: str, *, caption: str = "") -> ImageUnderstanding:
    understanding = empty_understanding()
    path = Path(image_path)
    try:
        with Image.open(path) as image:
            width, height = image.size
    except OSError:
        width, height = 1, 1

    prompt_lower = prompt.lower()
    objects = [
        term
        for term in ("shoe", "phone", "car", "food", "product", "logo", "discount badge", "watch")
        if term in prompt_lower
    ]
    if not objects and any(term in prompt_lower for term in ("poster", "banner", "creative", "ad")):
        objects.append("creative")

    understanding["caption"] = caption or _caption_from_prompt(prompt, width, height)
    understanding["objects"] = objects
    understanding["scene"] = _scene_from_prompt(prompt)
    understanding["layout"] = {
        "title_position": "top"
        if any(term in prompt_lower for term in ("poster", "banner", "headline"))
        else "unknown",
        "text_density": 0.4 if "dense" not in prompt_lower else 0.8,
        "visual_balance": 0.75,
        "disclaimer_placement": "unknown",
        "logo_placement": "prominent" if "logo" in prompt_lower else "unknown",
    }
    return understanding


def _run_florence_caption(model: Any, processor: Any, image_path: str, device: str) -> str:
    task_prompt = "<MORE_DETAILED_CAPTION>"
    with Image.open(image_path) as raw_image:
        image = raw_image.convert("RGB")
        inputs = processor(text=task_prompt, images=image, return_tensors="pt").to(device)
        generated_ids = model.generate(
            input_ids=inputs["input_ids"],
            pixel_values=inputs["pixel_values"],
            max_new_tokens=256,
            num_beams=3,
            do_sample=False,
        )
        generated_text = processor.batch_decode(generated_ids, skip_special_tokens=False)[0]
        parsed = processor.post_process_generation(
            generated_text,
            task=task_prompt,
            image_size=(image.width, image.height),
        )
    caption = parsed.get(task_prompt, generated_text) if isinstance(parsed, dict) else generated_text
    return str(caption).strip()


def _run_qwen_analysis(model: Any, processor: Any, image_path: str, prompt: str) -> str:
    from qwen_vl_utils import process_vision_info

    instruction = (
        "Analyze this creative image for TAGAN Phase 3. Return concise JSON with keys: "
        "caption, objects, scene, text_regions, layout. text_regions must contain content, "
        "position, and confidence. layout must contain title_position, text_density, "
        "visual_balance, disclaimer_placement, and logo_placement."
    )
    if prompt:
        instruction += f"\nOriginal creative prompt: {prompt}"
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": str(Path(image_path).resolve())},
                {"type": "text", "text": instruction},
            ],
        }
    ]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    image_inputs, video_inputs = process_vision_info(messages)
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt",
    )
    target_device = next(model.parameters()).device
    inputs = inputs.to(target_device)
    generated_ids = model.generate(**inputs, max_new_tokens=384, do_sample=False)
    generated_ids_trimmed = [
        output_ids[len(input_ids) :]
        for input_ids, output_ids in zip(inputs.input_ids, generated_ids, strict=False)
    ]
    return processor.batch_decode(
        generated_ids_trimmed,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=False,
    )[0].strip()


def _understanding_from_model_text(image_path: str, prompt: str, model_text: str) -> ImageUnderstanding:
    understanding = _heuristic_understanding(image_path, prompt, caption=model_text)
    parsed = _extract_json_object(model_text)
    if not parsed:
        return understanding

    if isinstance(parsed.get("caption"), str) and parsed["caption"].strip():
        understanding["caption"] = parsed["caption"].strip()
    if isinstance(parsed.get("objects"), list):
        understanding["objects"] = [str(item).strip() for item in parsed["objects"] if str(item).strip()]
    if isinstance(parsed.get("scene"), str) and parsed["scene"].strip():
        understanding["scene"] = parsed["scene"].strip()
    if isinstance(parsed.get("text_regions"), list):
        understanding["text_regions"] = _coerce_text_regions(parsed["text_regions"])
    if isinstance(parsed.get("layout"), dict):
        understanding["layout"].update(_coerce_layout(parsed["layout"]))
    return understanding


def _extract_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    candidates = [stripped]
    match = re.search(r"\{.*\}", stripped, flags=re.DOTALL)
    if match:
        candidates.append(match.group(0))
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _coerce_text_regions(value: list[Any]) -> list[dict[str, Any]]:
    regions: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        confidence = _confidence(item.get("confidence", 0.65))
        regions.append(
            {
                "content": content,
                "position": str(item.get("position", "unknown")).strip() or "unknown",
                "confidence": max(0.0, min(1.0, confidence)),
            }
        )
    return regions


def _coerce_layout(value: dict[str, Any]) -> dict[str, Any]:
    layout: dict[str, Any] = {}
    for key in ("title_position", "disclaimer_placement", "logo_placement"):
        if key in value:
            layout[key] = str(value[key]).strip() or "unknown"
    for key in ("text_density", "visual_balance"):
        if key not in value:
            continue
        try:
            layout[key] = max(0.0, min(1.0, float(value[key])))
        except (TypeError, ValueError):
            continue
    return layout


def _caption_from_prompt(prompt: str, width: int, height: int) -> str:
    if prompt:
        return f"Creative image likely matching prompt intent: {prompt[:90]}."
    orientation = "landscape" if width >= height else "portrait"
    return f"A {orientation} creative image."


def _scene_from_prompt(prompt: str) -> str:
    prompt_lower = prompt.lower()
    if "luxury" in prompt_lower:
        return "luxury advertising scene"
    if "sale" in prompt_lower or "discount" in prompt_lower:
        return "promotional sale creative"
    if "food" in prompt_lower:
        return "food advertisement scene"
    return "general creative scene"


def _normalize_text(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _dedupe_issues(issues: list[dict]) -> list[dict]:
    seen: set[tuple[str, str]] = set()
    deduped: list[dict] = []
    for issue in issues:
        key = (issue.get("type", ""), issue.get("message", ""))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(issue)
    return deduped


def _dedupe_suggestions(suggestions: list[dict]) -> list[dict]:
    seen: set[tuple[str, str]] = set()
    deduped: list[dict] = []
    for suggestion in suggestions:
        key = (suggestion.get("issue_type", ""), suggestion.get("message", ""))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(suggestion)
    return deduped
