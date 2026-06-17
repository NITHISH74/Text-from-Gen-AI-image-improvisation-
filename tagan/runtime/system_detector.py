"""System capability detection for CPU-first backend selection."""

from __future__ import annotations

import importlib.util
import os
import platform
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


OPTIONAL_PACKAGES = (
    "torch",
    "transformers",
    "accelerate",
    "qwen_vl_utils",
    "safetensors",
)

MODEL_CACHE_NAMES = {
    "florence": "models--microsoft--Florence-2-base",
    "qwen": "models--Qwen--Qwen2.5-VL-7B-Instruct",
}


@dataclass(frozen=True)
class SystemCapabilityReport:
    """Structured runtime capabilities used by backend selection."""

    os_name: str
    platform: str
    python_version: str
    total_ram_gb: float
    cuda_available: bool
    gpu_name: str | None
    vram_gb: float
    optional_packages: dict[str, bool]
    cached_models: dict[str, bool]
    model_cache_dir: str | None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""

        return asdict(self)


def detect_system_capabilities() -> SystemCapabilityReport:
    """Detect system, package, GPU, and local model-cache capabilities.

    This function is intentionally runtime-only. Importing :mod:`tagan` does
    not call it, and optional VLM libraries are imported only inside this
    function when they are already installed.
    """

    optional_packages = _detect_optional_packages()
    cuda_available = False
    gpu_name: str | None = None
    vram_gb = 0.0

    if optional_packages.get("torch", False):
        try:
            import torch

            cuda_available = bool(torch.cuda.is_available())
            if cuda_available and torch.cuda.device_count() > 0:
                gpu_name = str(torch.cuda.get_device_name(0))
                vram_gb = round(float(torch.cuda.get_device_properties(0).total_memory) / 1024**3, 2)
        except Exception:
            cuda_available = False
            gpu_name = None
            vram_gb = 0.0

    model_cache_dir = _model_cache_dir()
    cached_models = _detect_cached_models(model_cache_dir)
    return SystemCapabilityReport(
        os_name=platform.system(),
        platform=platform.platform(),
        python_version=sys.version.split()[0],
        total_ram_gb=_total_ram_gb(),
        cuda_available=cuda_available,
        gpu_name=gpu_name,
        vram_gb=vram_gb,
        optional_packages=optional_packages,
        cached_models=cached_models,
        model_cache_dir=str(model_cache_dir) if model_cache_dir else None,
    )


def _detect_optional_packages() -> dict[str, bool]:
    return {package: importlib.util.find_spec(package) is not None for package in OPTIONAL_PACKAGES}


def _total_ram_gb() -> float:
    try:
        import psutil

        return round(float(psutil.virtual_memory().total) / 1024**3, 2)
    except Exception:
        pass

    if hasattr(os, "sysconf"):
        try:
            pages = int(os.sysconf("SC_PHYS_PAGES"))
            page_size = int(os.sysconf("SC_PAGE_SIZE"))
            return round(float(pages * page_size) / 1024**3, 2)
        except (OSError, ValueError):
            pass

    if platform.system() == "Windows":
        return _windows_total_ram_gb()
    return 0.0


def _windows_total_ram_gb() -> float:
    try:
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return round(float(status.ullTotalPhys) / 1024**3, 2)
    except Exception:
        return 0.0


def _model_cache_dir() -> Path | None:
    configured = os.environ.get("TAGAN_MODEL_CACHE_DIR")
    if configured:
        return Path(configured).expanduser()
    for variable in ("HF_HOME", "TRANSFORMERS_CACHE", "HUGGINGFACE_HUB_CACHE"):
        value = os.environ.get(variable)
        if value:
            path = Path(value).expanduser()
            return path / "hub" if variable == "HF_HOME" else path
    return Path.home() / ".cache" / "huggingface" / "hub"


def _detect_cached_models(cache_dir: Path | None) -> dict[str, bool]:
    if cache_dir is None or not cache_dir.exists():
        return {key: False for key in MODEL_CACHE_NAMES}

    cached: dict[str, bool] = {}
    for key, cache_name in MODEL_CACHE_NAMES.items():
        cached[key] = _model_exists(cache_dir, cache_name)
    return cached


def _model_exists(cache_dir: Path, cache_name: str) -> bool:
    direct_markers = ("config.json", "preprocessor_config.json", "tokenizer_config.json")
    if any((cache_dir / marker).exists() for marker in direct_markers):
        return True

    candidates = [
        cache_dir / cache_name,
        cache_dir / "hub" / cache_name,
    ]
    return any(candidate.exists() for candidate in candidates)
