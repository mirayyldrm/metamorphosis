"""Botticelli Atelier: art effects built only from course operations.

Each effect is a short pipeline of operations from the chapters, and the
functions are self-contained so "Show code" prints their real source.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register, source

CHAPTERS = "Ch.2–6 · Built from course operations"


def _tiles(images: list[np.ndarray], labels: list[str]) -> np.ndarray:
    """2×2 grid of half-size tiles with a label in each corner."""
    h, w = images[0].shape[:2]
    th, tw = max(1, h // 2), max(1, w // 2)
    tiles = []
    for img, label in zip(images, labels):
        tile = cv2.resize(img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), (tw, th),
                          interpolation=cv2.INTER_AREA)
        if th >= 24 and tw >= 120:
            cv2.rectangle(tile, (0, 0), (118, 20), (0, 0, 0), -1)
            cv2.putText(tile, label, (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(tile)
    return np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])])


# ----- pencil sketch -----------------------------------------------------------------------
def pencil_sketch(img: np.ndarray, blur: int, show_steps: bool) -> np.ndarray:
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)   # 1. grayscale (Ch.6)
    inverted = 255 - gray                                                    # 2. negative (Ch.3)
    blurred = cv2.GaussianBlur(inverted, (blur, blur), 0)                    # 3. Gaussian smoothing (Ch.3)
    sketch = cv2.divide(gray, 255 - blurred, scale=256)                      # 4. division: color dodge (Ch.2)
    if not show_steps:
        return sketch
    return _tiles([gray, inverted, blurred, sketch], ["1 gray", "2 negative", "3 blurred", "4 gray / (255-3)"])


register(Operation(
    id="botticelli.sketch", name="Pencil Sketch", section="botticelli", chapter=CHAPTERS,
    formula=r"$s = \frac{256\,f}{255 - G_\sigma * (255 - f)}$",
    summary="Gray → negative → Gaussian blur → divide the gray image by the inverted blur (\"color dodge\", Ch.2 "
            "image division). Where the image is flat the ratio is ~1 (white paper); at edges it drops: pencil lines. "
            "Turn on 'Show the steps' to see all four stages.",
    params=(Param("blur", "Blur size", "odd_int", 21, 3, 81, 2, widget="slider", tooltip="Larger = softer, wider lines"),
            Param("show_steps", "Show the steps (2×2)", "bool", False, tooltip="Gray, negative, blurred, sketch")),
    fn=pencil_sketch,
    code=lambda p: source(_tiles, pencil_sketch, call=f"result = pencil_sketch(img, {p['blur']}, {p['show_steps']})"),
    tooltip="Gray, negative, blur, divide",
))


# ----- cartoon ------------------------------------------------------------------------------
def cartoon(img: np.ndarray, colors: int, block: int, c: float) -> np.ndarray:
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    smooth = cv2.medianBlur(color, 7)                                        # median: flat areas, sharp edges
    gray = cv2.cvtColor(smooth, cv2.COLOR_BGR2GRAY)
    edges = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, block, c)
    data = cv2.cvtColor(smooth, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(4360)
    _, labels, centers = cv2.kmeans(data, min(colors, len(data)), None, criteria, 2, cv2.KMEANS_PP_CENTERS)
    lab = centers.astype(np.uint8)[labels.ravel()].reshape(color.shape)
    flat = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)                              # k-means: a few flat colors
    return cv2.bitwise_and(flat, flat, mask=edges)                           # black outlines on top


register(Operation(
    id="botticelli.cartoon", name="Cartoon", section="botticelli", chapter=CHAPTERS,
    formula=r"$g = \mathrm{kmeans}_K(\mathrm{median}(f)) \wedge \mathrm{adaptive}(f)$",
    summary="Median filter (flat regions, sharp edges) → k-means to K flat colors → adaptive threshold for dark "
            "outlines → combine with a mask (AND).",
    params=(Param("colors", "Colors K", "int", 8, 2, 16, 1, widget="slider", tooltip="Number of flat colors"),
            Param("block", "Outline block size", "odd_int", 9, 3, 51, 2, widget="slider",
                  tooltip="Adaptive-threshold neighbourhood"),
            Param("c", "Outline C", "float", 2.0, -10.0, 20.0, 0.5, widget="slider", tooltip="Higher = fewer outlines")),
    fn=cartoon, heavy=True,
    code=lambda p: source(cartoon, call=f"result = cartoon(img, {p['colors']}, {p['block']}, {p['c']})"),
    tooltip="Flat colors with dark outlines",
))


# ----- pop art -----------------------------------------------------------------------------
POP_MAPS = ("HSV", "SPRING", "COOL", "AUTUMN")


def pop_art(img: np.ndarray, bits: int) -> np.ndarray:
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    step = 2 ** (8 - bits)
    poster = ((gray // step) * step).astype(np.uint8)                        # quantization (Ch.2)
    h, w = gray.shape
    small = cv2.resize(poster, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_NEAREST)
    maps = [cv2.COLORMAP_HSV, cv2.COLORMAP_SPRING, cv2.COLORMAP_COOL, cv2.COLORMAP_AUTUMN]
    tiles = [cv2.applyColorMap(small, m) for m in maps]                      # pseudo-color (Ch.6)
    return np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])])


register(Operation(
    id="botticelli.popart", name="Pop-Art 2×2", section="botticelli", chapter=CHAPTERS,
    formula=r"$s = \mathrm{colormap}_i\!\left(\lfloor r/\Delta \rfloor \Delta\right),\quad i = 1..4$",
    summary="Quantize the gray image to a few levels (Ch.2), then paint four copies with four colormaps "
            "(pseudo-color, Ch.6) in a 2×2 grid.",
    params=(Param("bits", "Levels (bits)", "int", 2, 1, 4, 1, widget="slider", tooltip="2^b gray levels per tile"),),
    fn=pop_art,
    code=lambda p: source(pop_art, call=f"result = pop_art(img, {p['bits']})"),
    tooltip="Four colormapped, posterized copies",
))


# ----- emboss -------------------------------------------------------------------------------
LIGHT = ("Top-left", "Top", "Top-right", "Right", "Bottom-right", "Bottom", "Bottom-left", "Left")


def emboss_kernel(light: str) -> np.ndarray:
    """A directional derivative: negative weights toward the light, positive away from it."""
    base = {"Top-left": [[-2, -1, 0], [-1, 0, 1], [0, 1, 2]], "Top": [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]}
    names = ("Top-left", "Top", "Top-right", "Right", "Bottom-right", "Bottom", "Bottom-left", "Left")
    i = names.index(light)
    k = np.array(base["Top-left" if i % 2 == 0 else "Top"], np.float64)
    return np.rot90(k, -(i // 2)).copy()                                     # 90° steps clockwise


def emboss(img: np.ndarray, light: str, strength: float) -> np.ndarray:
    gray = (img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)).astype(np.float64)
    relief = cv2.filter2D(gray, cv2.CV_64F, emboss_kernel(light))
    return np.clip(128 + strength * relief, 0, 255).astype(np.uint8)         # mid-gray + relief


register(Operation(
    id="botticelli.emboss", name="Emboss", section="botticelli", chapter=CHAPTERS,
    formula=r"$g = 128 + a\,(K_\theta * f)$",
    summary="A directional derivative kernel K (negative toward the light, positive away from it) on a mid-gray "
            "base: edges facing the light look raised, the others sunken — a custom kernel with filter2D.",
    params=(Param("light", "Light from", "choice", "Top-left", choices=LIGHT, tooltip="Direction of the light"),
            Param("strength", "Strength a", "float", 1.0, 0.1, 4.0, 0.1, widget="slider", tooltip="Relief height")),
    fn=emboss, kernel=lambda p: emboss_kernel(p["light"]), kernel_note="Custom emboss kernel K.",
    code=lambda p: source(emboss_kernel, emboss, call=f"result = emboss(img, {p['light']!r}, {p['strength']})"),
    tooltip="Raised relief from a directional kernel",
))
