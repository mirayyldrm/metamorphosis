"""E · Histogram processing (Ch.3): histograms, statistics and histogram equalization."""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register, source
from ops.color import bgr_to_hsi, hsi_to_bgr

CHAPTER = "Ch.3 · Histogram processing"


def histogram(img: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """Normalized histograms in % of pixels: [("gray", h)] or [("B", h), ("G", h), ("R", h)]."""
    names = ["gray"] if img.ndim == 2 else ["B", "G", "R"]
    channels = [img] if img.ndim == 2 else cv2.split(img)
    out = []
    for name, ch in zip(names, channels):
        counts = cv2.calcHist([ch], [0], None, [256], [0, 256]).ravel()
        out.append((name, 100.0 * counts / ch.size))
    return out


def stats(img: np.ndarray) -> dict[str, float]:
    """min, max, mean, std and entropy (bits) of the intensity (luminance for color images)."""
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    p = np.bincount(gray.ravel(), minlength=256) / gray.size
    nz = p[p > 0]
    return {"min": float(gray.min()), "max": float(gray.max()), "mean": float(gray.mean()),
            "std": float(gray.std()), "entropy": float(-(nz * np.log2(nz)).sum())}


# ----- equalization (SPEC §9 · 3, explained line by line in the study notes) ---------------
def equalize_hist_manual(gray: np.ndarray) -> np.ndarray:
    """Textbook histogram equalization: s_k = (L − 1) · Σ_{j=0..k} p_r(r_j), rounded."""
    n_k = np.bincount(gray.ravel(), minlength=256)
    p_r = n_k / gray.size
    cdf = np.cumsum(p_r)
    lut = np.round(255 * cdf).astype(np.uint8)
    return cv2.LUT(gray, lut)


METHODS = ("OpenCV equalizeHist", "Manual (CDF mapping)")
CHANNELS = ("Y of YCrCb", "V of HSV", "I of HSI")


def _equalize_channel(ch: np.ndarray, method: str) -> np.ndarray:
    return cv2.equalizeHist(ch) if method == METHODS[0] else equalize_hist_manual(ch)


def equalize(img: np.ndarray, method: str = METHODS[0], channel: str = CHANNELS[0]) -> np.ndarray:
    """Equalize gray images directly; for color, only the brightness channel (never B, G, R separately)."""
    if img.ndim == 2:
        return _equalize_channel(img, method)
    if channel == CHANNELS[0]:
        ycc = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
        ycc[:, :, 0] = _equalize_channel(ycc[:, :, 0], method)
        return cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)
    if channel == CHANNELS[2]:  # the Ch.6 slide "Histogram Equalization in HSI"
        h, s, i = bgr_to_hsi(img)
        i8 = np.clip(np.round(i * 255), 0, 255).astype(np.uint8)
        return hsi_to_bgr(h, s, _equalize_channel(i8, method) / 255.0)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hsv[:, :, 2] = _equalize_channel(hsv[:, :, 2], method)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


_MANUAL_CODE = ("def equalize(ch):  # s_k = (L - 1) * sum_{j<=k} p_r(r_j)\n"
                "    p_r = np.bincount(ch.ravel(), minlength=256) / ch.size\n"
                "    lut = np.round(255 * np.cumsum(p_r)).astype(np.uint8)\n"
                "    return cv2.LUT(ch, lut)\n\n")


def _equalize_curve(img: np.ndarray, p: dict) -> tuple[np.ndarray, np.ndarray]:
    """The mapping r -> s that equalization applied to the brightness channel of this image."""
    if img.ndim == 2:
        ch = img
    elif p["channel"] == CHANNELS[0]:
        ch = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)[:, :, 0]
    elif p["channel"] == CHANNELS[2]:
        ch = np.clip(np.round(bgr_to_hsi(img)[2] * 255), 0, 255).astype(np.uint8)
    else:
        ch = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 2]
    out = _equalize_channel(ch, p["method"])
    levels, first = np.unique(ch.ravel(), return_index=True)
    lut = np.zeros(256)
    lut[levels] = out.ravel()[first]
    return np.arange(256), np.maximum.accumulate(lut)  # levels not in the image: keep the curve monotonic


def _equalize_code(p: dict) -> str:
    manual = p["method"] == METHODS[1]
    code = _MANUAL_CODE if manual else ""
    eq = "equalize" if manual else "cv2.equalizeHist"
    if p.get("_gray"):
        return code + f"result = {eq}(img)"
    if p["channel"] == CHANNELS[2]:
        return source(bgr_to_hsi, hsi_to_bgr, call=code + (
            "h, s, i = bgr_to_hsi(img)  # HSI written by hand from the Ch.6 formulas\n"
            "i8 = np.clip(np.round(i * 255), 0, 255).astype(np.uint8)\n"
            f"result = hsi_to_bgr(h, s, {eq}(i8) / 255.0)  # equalize I only: H and S stay"))
    if p["channel"] == CHANNELS[0]:
        return code + ("ycc = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)  # equalize brightness only: colors stay\n"
                       f"ycc[:, :, 0] = {eq}(ycc[:, :, 0])\n"
                       "result = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)")
    return code + ("hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)  # equalize V only: hue and saturation stay\n"
                   f"hsv[:, :, 2] = {eq}(hsv[:, :, 2])\n"
                   "result = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)")


register(Operation(
    id="histogram.equalize", name="Histogram Equalization", section="E", chapter=CHAPTER,
    formula=r"$s_k = (L-1)\sum_{j=0}^{k} p_r(r_j)$",
    summary=("Maps each level through the cumulative histogram (CDF), spreading the intensities so the "
             "histogram becomes roughly flat and contrast increases. Color images are equalized on brightness "
             "only (Y of YCrCb, V of HSV or I of HSI); equalizing B, G and R separately would shift the colors."),
    params=(Param("method", "Method", "choice", METHODS[0], choices=METHODS,
                  tooltip="OpenCV's equalizeHist or the textbook CDF mapping written by hand"),
            Param("channel", "Color images", "choice", CHANNELS[0], choices=CHANNELS,
                  tooltip="Which brightness channel to equalize for color images")),
    fn=equalize, code=_equalize_code, info=lambda img, p: {"_gray": img.ndim == 2}, curve=_equalize_curve,
    hist_compare=True,
    tooltip="Histogram equalization (OpenCV or manual CDF mapping)",
))
