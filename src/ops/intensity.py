"""C · Intensity transformations (Ch.3): point operations s = T(r).

Phase 0 contains Gamma only; negative and contrast stretching follow in Phase 1.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register

CHAPTER = "Ch.3 · Intensity transformations"


def gamma_lut(gamma: float, c: float = 1.0) -> np.ndarray:
    """256-entry lookup table for s = c · r^γ with r normalized to [0, 1]."""
    r = np.arange(256, dtype=np.float64) / 255.0
    s = c * np.power(r, gamma)
    return np.clip(np.round(s * 255.0), 0, 255).astype(np.uint8)


def gamma_correct(img: np.ndarray, gamma: float = 1.0) -> np.ndarray:
    """Apply the power law to every pixel through a LUT (works for gray and color)."""
    return cv2.LUT(img, gamma_lut(gamma))


def _gamma_curve(img: np.ndarray, p: dict) -> tuple[np.ndarray, np.ndarray]:
    return np.arange(256), gamma_lut(p["gamma"])


def _gamma_code(p: dict) -> str:
    return (
        "r = np.arange(256) / 255.0\n"
        f"lut = np.clip(np.round(255 * r ** {p['gamma']:.2f}), 0, 255).astype(np.uint8)\n"
        "result = cv2.LUT(img, lut)"
    )


register(Operation(
    id="intensity.gamma",
    name="Gamma Correction",
    section="C",
    chapter=CHAPTER,
    formula=r"$s = c\,r^{\gamma}$",
    summary=("Power-law transform with r normalized to [0, 1] and c = 1. "
             "γ < 1 brightens dark tones; γ > 1 darkens them. "
             "Computed once as a 256-entry lookup table, then applied with cv2.LUT."),
    params=(
        Param("gamma", "γ (gamma)", "float", 1.0, 0.10, 5.00, 0.01, widget="slider", scale="log",
              tooltip="γ < 1 brightens, γ > 1 darkens, γ = 1 leaves the image unchanged"),
    ),
    fn=gamma_correct,
    curve=_gamma_curve,
    code=_gamma_code,
    tooltip="Power-law (gamma) correction with a γ slider",
))
