"""A · Basics (Ch.1–2): grayscale, flips and 90° rotations.

Flip naming follows the slides (Ch.2): "Flip H" flips around the horizontal
axis (upside-down, cv2.flip(img, 0)); "Flip V" flips around the vertical
axis (mirror, cv2.flip(img, 1)). Pixel formulas use (r, c) = (row, column)
and an H×W image.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, register

CHAPTER = "Ch.2 · Digital image fundamentals"


def grayscale(img: np.ndarray) -> np.ndarray:
    """Luminance Y = 0.299 R + 0.587 G + 0.114 B. Gray input is returned as a copy."""
    if img.ndim == 2:
        return img.copy()
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def flip_h(img: np.ndarray) -> np.ndarray:
    """Flip around the horizontal axis (rows reversed, image upside-down)."""
    return cv2.flip(img, 0)


def flip_v(img: np.ndarray) -> np.ndarray:
    """Flip around the vertical axis (columns reversed, mirror image)."""
    return cv2.flip(img, 1)


def flip_both(img: np.ndarray) -> np.ndarray:
    """Flip around both axes; the same as a 180° rotation."""
    return cv2.flip(img, -1)


def rotate_cw(img: np.ndarray) -> np.ndarray:
    return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)


def rotate_ccw(img: np.ndarray) -> np.ndarray:
    return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)


def rotate_180(img: np.ndarray) -> np.ndarray:
    return cv2.rotate(img, cv2.ROTATE_180)


def _basic(op_id: str, name: str, formula: str, summary: str, fn, code: str, tooltip: str = "") -> None:
    register(Operation(
        id=f"basics.{op_id}", name=name, section="A", chapter=CHAPTER, formula=formula,
        summary=summary, params=(), fn=fn, instant=True, code=lambda p, c=code: c, tooltip=tooltip,
    ))


_basic("grayscale", "Grayscale",
       r"$Y = 0.299\,R + 0.587\,G + 0.114\,B$",
       "Weighted sum of the three channels. Green gets the largest weight because the eye "
       "is most sensitive to it. The result has a single channel.",
       grayscale, "result = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)",
       "Convert to a single-channel luminance image")
_basic("flip_h", "Flip H ↕  (horizontal axis)",
       r"$g(r,\,c) = f(H-1-r,\ c)$",
       "Mirrors the image across the horizontal axis, so it turns upside-down. "
       "This app follows the slides' naming: Flip H = cv2.flip(img, 0).",
       flip_h, "result = cv2.flip(img, 0)  # around the horizontal axis",
       "Upside-down: flip around the horizontal axis — cv2.flip(img, 0)")
_basic("flip_v", "Flip V ↔  (vertical axis)",
       r"$g(r,\,c) = f(r,\ W-1-c)$",
       "Mirrors the image across the vertical axis, like a mirror. "
       "This app follows the slides' naming: Flip V = cv2.flip(img, 1).",
       flip_v, "result = cv2.flip(img, 1)  # around the vertical axis",
       "Mirror: flip around the vertical axis — cv2.flip(img, 1)")
_basic("flip_both", "Flip both ↕↔",
       r"$g(r,\,c) = f(H-1-r,\ W-1-c)$",
       "Flips around both axes. The result equals a 180° rotation.",
       flip_both, "result = cv2.flip(img, -1)  # both axes",
       "Flip around both axes — cv2.flip(img, -1)")
_basic("rot_cw", "Rotate 90° CW ↻",
       r"$g(r,\,c) = f(H-1-c,\ r)$",
       "Rotates a quarter turn clockwise. Width and height swap; no interpolation is "
       "needed because pixels only move to new positions.",
       rotate_cw, "result = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)",
       "Quarter turn clockwise — cv2.ROTATE_90_CLOCKWISE")
_basic("rot_ccw", "Rotate 90° CCW ↺",
       r"$g(r,\,c) = f(c,\ W-1-r)$",
       "Rotates a quarter turn counter-clockwise. Width and height swap.",
       rotate_ccw, "result = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)",
       "Quarter turn counter-clockwise — cv2.ROTATE_90_COUNTERCLOCKWISE")
_basic("rot_180", "Rotate 180°",
       r"$g(r,\,c) = f(H-1-r,\ W-1-c)$",
       "Half turn. Same result as flipping around both axes.",
       rotate_180, "result = cv2.rotate(img, cv2.ROTATE_180)",
       "Half turn — cv2.ROTATE_180")
