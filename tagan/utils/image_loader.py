"""Image loading and validation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LoadedImage:
    """Validated image metadata and optional OpenCV image data shape."""

    path: Path
    width: int
    height: int
    mode: str
    cv2_shape: tuple[int, ...] | None


class ImageLoadError(ValueError):
    """Raised when an image path cannot be loaded as an image."""


def _pil_channel_count(mode: str) -> int:
    if mode in {"1", "L", "P"}:
        return 1
    if mode in {"LA"}:
        return 2
    if mode in {"RGB", "YCbCr"}:
        return 3
    if mode in {"RGBA", "CMYK"}:
        return 4
    return 3


def load_image(image_path: str) -> LoadedImage:
    """Load and validate an image with Pillow, using OpenCV when available.

    Pillow provides format validation and image metadata. OpenCV is used as a
    secondary decode check when installed, while remaining optional for tests and
    lightweight deployments.
    """

    path = Path(image_path).expanduser().resolve()
    if not path.exists():
        raise ImageLoadError(f"Image does not exist: {path}")
    if not path.is_file():
        raise ImageLoadError(f"Image path is not a file: {path}")

    try:
        from PIL import Image, UnidentifiedImageError
    except ModuleNotFoundError as exc:
        raise ImageLoadError(
            "Image loading requires Pillow. Install dependencies with "
            "`pip install -r requirements.txt`."
        ) from exc

    try:
        with Image.open(path) as image:
            image.load()
            width, height = image.size
            mode = image.mode
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageLoadError(f"Could not load image with Pillow: {path}") from exc

    cv2_shape: tuple[int, ...] | None = None
    try:
        import cv2
    except ModuleNotFoundError:
        cv2_shape = (height, width, _pil_channel_count(mode))
    else:
        cv2_image = cv2.imread(str(path))
        if cv2_image is None:
            raise ImageLoadError(f"Could not decode image with OpenCV: {path}")
        cv2_shape = tuple(cv2_image.shape)

    return LoadedImage(
        path=path,
        width=width,
        height=height,
        mode=mode,
        cv2_shape=cv2_shape,
    )
