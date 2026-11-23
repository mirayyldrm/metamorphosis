"""Unicode-safe image reading and writing.

`cv2.imread` / `cv2.imwrite` fail on Windows paths that contain non-ASCII
characters (e.g. Turkish letters), so we read the bytes with numpy and let
OpenCV decode/encode them in memory.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

SUPPORTED_EXTS: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
_ALPHA_CAPABLE = (".png", ".tif", ".tiff", ".webp")
OPEN_FILTER = "Images (" + " ".join(f"*{e}" for e in SUPPORTED_EXTS) + ")"


class ImageIOError(Exception):
    """Raised with a user-facing message when an image can't be read or written."""


def read_image(path: str | Path) -> tuple[np.ndarray, list[str]]:
    """Read an image as uint8 H×W (gray) or H×W×3 (BGR).

    Returns the image and a list of notes about conversions that happened
    (alpha flattened, 16-bit reduced, ...). Raises ImageIOError on failure.
    """
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED_EXTS:
        raise ImageIOError(f"'{path.name}' is not a supported image type ({', '.join(SUPPORTED_EXTS)}).")
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError as exc:
        raise ImageIOError(f"Could not read '{path.name}': {exc.strerror or exc}") from exc
    if data.size == 0:
        raise ImageIOError(f"'{path.name}' is empty.")

    # ANYCOLOR keeps gray images single-channel; ANYDEPTH keeps 16-bit data so we
    # can report it. Unlike IMREAD_UNCHANGED, this applies the EXIF orientation,
    # so phone photos are not shown sideways.
    img = cv2.imdecode(data, cv2.IMREAD_ANYCOLOR | cv2.IMREAD_ANYDEPTH)
    if img is None:
        raise ImageIOError(f"Could not decode '{path.name}'. The file may be damaged or not an image.")
    notes: list[str] = []
    if path.suffix.lower() in _ALPHA_CAPABLE:
        full = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
        if full is not None and full.ndim == 3 and full.shape[2] == 4:
            img = _flatten_alpha(full)
            notes.append("alpha channel flattened onto white")
    img, more = normalize(img)
    return img, notes + more


def normalize(img: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Convert any decoded array to the internal format (uint8, gray or BGR)."""
    notes: list[str] = []
    if img.dtype == np.uint16:
        img = np.round(img / 257.0).astype(np.uint8)
        notes.append("16-bit image reduced to 8-bit")
    elif img.dtype != np.uint8:
        notes.append(f"{img.dtype} data rescaled to 8-bit")
        img = cv2.normalize(img.astype(np.float64), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    if img.ndim == 3:
        ch = img.shape[2]
        if ch == 1:
            img = img[:, :, 0]
        elif ch == 2:  # gray + alpha
            img = img[:, :, 0]
        elif ch == 4:
            img = _flatten_alpha(img)
            notes.append("alpha channel flattened onto white")
    return np.ascontiguousarray(img), notes


def _flatten_alpha(bgra: np.ndarray) -> np.ndarray:
    """Composite a BGRA image onto a white background (any depth -> same depth BGR)."""
    maxval = 65535.0 if bgra.dtype == np.uint16 else 255.0
    color = bgra[:, :, :3].astype(np.float64)
    alpha = bgra[:, :, 3:4].astype(np.float64) / maxval
    out = color * alpha + maxval * (1.0 - alpha)
    return np.round(out).astype(bgra.dtype)


def write_image(path: str | Path, img: np.ndarray, jpeg_quality: int = 95) -> Path:
    """Write `img` to `path`. A missing extension defaults to .png. Returns the final path."""
    path = Path(path)
    if path.suffix == "":
        path = path.with_suffix(".png")
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise ImageIOError(f"Can't save as '{ext}'. Use one of: {', '.join(SUPPORTED_EXTS)}.")
    params: list[int] = []
    if ext in (".jpg", ".jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, int(jpeg_quality)]
    elif ext == ".webp":
        # OpenCV switches WebP to lossless only above 100, so treat 100 as "lossless".
        params = [cv2.IMWRITE_WEBP_QUALITY, 101 if jpeg_quality >= 100 else int(jpeg_quality)]
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise ImageIOError(f"OpenCV could not encode the image as {ext}.")
    try:
        buf.tofile(str(path))
    except OSError as exc:
        raise ImageIOError(f"Could not write '{path.name}': {exc.strerror or exc}") from exc
    return path
