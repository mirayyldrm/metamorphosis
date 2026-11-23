"""Small numpy/OpenCV helpers shared by ops and the UI. No Qt imports."""

from __future__ import annotations

import cv2
import numpy as np


def ensure_gray(img: np.ndarray) -> tuple[np.ndarray, bool]:
    """Return (single-channel image, whether a conversion happened)."""
    if img.ndim == 2:
        return img, False
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), True


def is_binary(img: np.ndarray) -> bool:
    """True if the image only contains the values 0 and 255."""
    return bool(np.isin(img, (0, 255)).all())


def to_uint8(arr: np.ndarray) -> np.ndarray:
    """Clip to [0, 255] and convert to uint8, keeping uint8 input untouched.

    Squeezes a trailing single channel so gray images stay H×W.
    """
    if arr.ndim == 3 and arr.shape[2] == 1:
        arr = arr[:, :, 0]
    if arr.dtype == np.uint8:
        return np.ascontiguousarray(arr)
    return np.ascontiguousarray(np.clip(np.round(arr), 0, 255).astype(np.uint8))


def channel_name(img: np.ndarray) -> str:
    """Human-readable channel description: 'Gray' or 'RGB'."""
    return "Gray" if img.ndim == 2 else "RGB"


def describe(img: np.ndarray) -> str:
    """'640×480 · RGB' style summary used by panel headers and the status bar."""
    h, w = img.shape[:2]
    return f"{w}×{h} · {channel_name(img)}"


def pixel_text(img: np.ndarray, x: int, y: int) -> str:
    """Value at (x, y) as 'RGB(r, g, b)' or 'I=v'; '—' when outside the image."""
    h, w = img.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        return "—"
    if img.ndim == 2:
        return f"I={int(img[y, x])}"
    b, g, r = (int(v) for v in img[y, x][:3])
    return f"RGB({r}, {g}, {b})"
