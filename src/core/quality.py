"""Image quality metrics against a reference: MSE and PSNR (Ch.3 noise and filtering)."""

from __future__ import annotations

import math

import cv2
import numpy as np


def comparable(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """The two images in a form that can be compared pixel by pixel, or None if their sizes differ.

    When one is gray and the other color, both are compared as gray.
    """
    if a.shape[:2] != b.shape[:2]:
        return None
    if a.ndim != b.ndim:
        a = a if a.ndim == 2 else cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
        b = b if b.ndim == 2 else cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    return a, b


def mse(a: np.ndarray, b: np.ndarray) -> float:
    """Mean squared error: (1/N) Σ (a − b)²."""
    diff = a.astype(np.float64) - b.astype(np.float64)
    return float(np.mean(diff * diff))


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    """Peak signal-to-noise ratio in dB: 10 · log10(255² / MSE); infinite for identical images."""
    m = mse(a, b)
    return math.inf if m == 0 else 10.0 * math.log10(255.0 ** 2 / m)


def quality_text(reference: np.ndarray | None, img: np.ndarray | None) -> str:
    """'PSNR 28.4 dB · MSE 94.2' against the reference, or '' when they can't be compared."""
    if reference is None or img is None:
        return ""
    pair = comparable(reference, img)
    if pair is None:
        return ""
    m = mse(*pair)
    if m == 0:
        return "identical to Original"
    return f"PSNR {psnr(*pair):.1f} dB · MSE {m:.1f}"
