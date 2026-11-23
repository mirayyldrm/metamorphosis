"""Procedurally generated sample images (no copyrighted pictures, no data files).

Every generator uses a fixed seed, so a sample looks identical on every run
and on every machine. Each one is designed to show off a particular topic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np

SEED = 4360
H, W = 480, 640


def morph_outline(t: float, n: int = 180) -> np.ndarray:
    """Unit outline that morphs from a square (t=0) to a hexagon (t=1).

    Both shapes are written as a radius r(θ); the morph interpolates the two
    radii. The hexagon is scaled to the square's area so sizes stay comparable.
    Returns an (n, 2) array of (x, y) points with y pointing up.
    """
    theta = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    r_square = 1.0 / np.maximum(np.abs(np.cos(theta)), np.abs(np.sin(theta)))
    r_circ = np.sqrt(8.0 / (3.0 * np.sqrt(3.0)))  # hexagon circumradius with area 4
    apothem = r_circ * np.cos(np.pi / 6)
    r_hex = apothem / np.cos(np.mod(theta, np.pi / 3) - np.pi / 6)
    r = (1.0 - t) * r_square + t * r_hex
    return np.stack([r * np.cos(theta), r * np.sin(theta)], axis=1)


def _poly(cx: float, cy: float, size: float, t: float, angle: float = 0.0) -> np.ndarray:
    pts = morph_outline(t)
    if angle:
        c, s = np.cos(angle), np.sin(angle)
        pts = pts @ np.array([[c, s], [-s, c]])
    xy = np.stack([cx + size * pts[:, 0], cy - size * pts[:, 1]], axis=1)
    return np.round(xy * 16).astype(np.int32)  # 4 fractional bits for smooth edges


def _fill(img: np.ndarray, pts: np.ndarray, color) -> None:
    cv2.fillPoly(img, [pts], color, lineType=cv2.LINE_AA, shift=4)


def low_contrast() -> np.ndarray:
    """Muted still life squeezed into intensities ~70–160: for stretching, gamma, equalization."""
    rng = np.random.default_rng(SEED)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    t = 0.6 * x / W + 0.4 * y / H
    img = np.stack([70 + 50 * t, 95 + 50 * t, 120 + 50 * t], axis=-1)
    cv2.circle(img, (190, 250), 115, (150, 110, 80), -1, cv2.LINE_AA)
    cv2.rectangle(img, (330, 120), (560, 300), (90, 150, 120), -1, cv2.LINE_AA)
    tri = np.array([[380, 430], [520, 230], [610, 430]], np.int32)
    cv2.fillPoly(img, [tri], (70, 90, 170), cv2.LINE_AA)
    cv2.circle(img, (190, 250), 50, (190, 180, 160), -1, cv2.LINE_AA)
    img = 70 + (img - img.min()) / (img.max() - img.min()) * 90
    img += rng.normal(0, 2.0, img.shape)
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def shapes_with_holes() -> np.ndarray:
    """Binary shapes with holes, specks and gaps: for hole filling, opening and closing."""
    rng = np.random.default_rng(SEED + 1)
    img = np.zeros((H, W), np.uint8)
    cv2.rectangle(img, (40, 40), (220, 200), 255, -1)
    cv2.rectangle(img, (80, 80), (120, 120), 0, -1)
    cv2.circle(img, (170, 150), 22, 0, -1)
    cv2.circle(img, (340, 120), 85, 255, -1)
    cv2.circle(img, (340, 120), 45, 0, -1)
    cv2.ellipse(img, (520, 130), (80, 55), 20, 0, 360, 255, -1)
    for cx, cy in ((495, 120), (545, 140)):
        cv2.circle(img, (cx, cy), 12, 0, -1)
    _fill(img, _poly(140, 350, 85, 0.0, 0.3), 255)
    cv2.circle(img, (140, 350), 30, 0, -1)
    _fill(img, _poly(360, 350, 90, 1.0), 255)
    _fill(img, _poly(360, 350, 40, 1.0), 0)
    cv2.rectangle(img, (480, 280), (600, 430), 255, -1)
    cv2.line(img, (480, 355), (600, 355), 0, 3)  # thin gap: closing joins it again
    ys, xs = rng.integers(0, H, 60), rng.integers(0, W, 60)
    for yy, xx in zip(ys, xs):  # isolated specks: opening removes them
        if img[yy, xx] == 0:
            cv2.circle(img, (int(xx), int(yy)), int(rng.integers(1, 3)), 255, -1)
    # Anti-aliased edges leave gray levels; snap back to a true binary image (only 0 and 255).
    return np.where(img >= 128, 255, 0).astype(np.uint8)


def touching_discs() -> np.ndarray:
    """Bright discs that touch or overlap: for counting, distance transform and watershed."""
    rng = np.random.default_rng(SEED + 2)
    img = np.full((H, W), 35, np.float32)
    for row in range(3):
        for col in range(5):
            cx = 85 + col * 118 + rng.uniform(-14, 14)
            cy = 95 + row * 145 + rng.uniform(-14, 14)
            r = rng.uniform(60, 72)
            cv2.circle(img, (int(cx), int(cy)), int(r), float(rng.uniform(185, 225)), -1, cv2.LINE_AA)
    img = cv2.GaussianBlur(img, (0, 0), 1.2) + rng.normal(0, 4.0, img.shape)
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def uneven_text() -> np.ndarray:
    """Dark text on paper under strong uneven light: global thresholding fails here."""
    rng = np.random.default_rng(SEED + 3)
    paper = np.full((H, W), 225, np.uint8)  # OpenCV 5's putText needs 8-bit
    lines =("Metamorphosis", "COMP 4360 Image Lab", "Uneven light makes a single",
             "global threshold fail.", "Try top-hat or adaptive", "thresholding instead.")
    for i, text in enumerate(lines):
        scale = 1.6 if i == 0 else 1.05
        thick = 3 if i == 0 else 2
        cv2.putText(paper, text, (40, 80 + i * 70), cv2.FONT_HERSHEY_DUPLEX, scale, 45, thick, cv2.LINE_AA)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.hypot(x - 0.15 * W, y - 0.1 * H) / np.hypot(W, H)
    light = 1.05 - 0.85 * dist
    img = paper.astype(np.float32) * light + rng.normal(0, 3.0, paper.shape)
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def noisy_checkerboard() -> np.ndarray:
    """Checkerboard with Gaussian and salt-and-pepper noise: for mean vs median filters."""
    rng = np.random.default_rng(SEED + 4)
    y, x = np.mgrid[0:H, 0:W]
    board = np.where(((x // 64) + (y // 64)) % 2 == 0, 70.0, 185.0)
    img = board + rng.normal(0, 16.0, board.shape)
    sp = rng.random(board.shape)
    img[sp < 0.02] = 0
    img[sp > 0.98] = 255
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


def color_wheel() -> np.ndarray:
    """HSV hue wheel plus color patches: for channel views, hue segmentation and color ops."""
    img = np.full((H, W, 3), 128, np.uint8)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy, r = 215, 240, 195
    dx, dy = x - cx, cy - y
    rad = np.hypot(dx, dy)
    hue = (np.degrees(np.arctan2(dy, dx)) % 360) / 2  # OpenCV hue runs 0–179
    hsv = np.stack([hue, np.clip(rad / r, 0, 1) * 255, np.full_like(hue, 255)], axis=-1)
    wheel = cv2.cvtColor(np.round(hsv).astype(np.uint8), cv2.COLOR_HSV2BGR)
    inside = rad <= r
    img[inside] = wheel[inside]
    patches = [(0, 0, 255), (0, 255, 0), (255, 0, 0), (0, 255, 255), (255, 0, 255), (255, 255, 0),
               (120, 160, 225), (80, 110, 170), (0, 0, 0), (85, 85, 85), (170, 170, 170), (255, 255, 255)]
    for i, color in enumerate(patches):
        row, col = divmod(i, 3)
        x0, y0 = 440 + col * 62, 60 + row * 92
        cv2.rectangle(img, (x0, y0), (x0 + 52, y0 + 80), color, -1)
    return img


def morph_tiling() -> np.ndarray:
    """Rows of tiles morphing from squares to hexagons: for affine transforms and morphology."""
    img = np.full((H, W, 3), (232, 238, 243), np.uint8)
    colors = [(213, 179, 127), (39, 162, 201), (139, 154, 108), (78, 193, 242), (152, 165, 232)]
    cols, rows = 8, 6
    for row in range(rows):
        for col in range(cols):
            t = col / (cols - 1)
            cx, cy = 48 + col * 78, 48 + row * 77
            color = colors[(row + col) % len(colors)]
            _fill(img, _poly(cx, cy, 31, t), color)
            _fill(img, _poly(cx, cy, 11, 1 - t), (34, 25, 27))
    return img


@dataclass(frozen=True)
class Sample:
    key: str
    title: str
    description: str
    make: Callable[[], np.ndarray]


SAMPLES: tuple[Sample, ...] = (
    Sample("low_contrast", "Low-contrast still life", "Color, values squeezed into ~70–160.", low_contrast),
    Sample("holes", "Shapes with holes", "Binary shapes, holes, specks and a thin gap.", shapes_with_holes),
    Sample("discs", "Touching discs", "Overlapping bright discs to count and separate.", touching_discs),
    Sample("text", "Text under uneven light", "Global thresholding fails; try top-hat or adaptive.", uneven_text),
    Sample("checker", "Noisy checkerboard", "Gaussian + salt-and-pepper noise.", noisy_checkerboard),
    Sample("wheel", "Color wheel & patches", "HSV hue wheel and pure color swatches.", color_wheel),
    Sample("tiling", "Square → hexagon tiling", "Tiles morphing across the row, in the app's palette.", morph_tiling),
)
_BY_KEY = {s.key: s for s in SAMPLES}


def load_sample(key: str) -> np.ndarray:
    """Generate the sample image with the given key."""
    return _BY_KEY[key].make()
