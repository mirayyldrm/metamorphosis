"""Matisse Lab (Ch.6): color spaces, pseudo-color, color segmentation and color adjustments.

The functions are self-contained (only cv2 and numpy, plus the HSI helpers), so
"Show code" prints their real source.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register, source
from ops.color import bgr_to_hsi

CH6 = "Ch.6 · Color image processing"


def _bgr(img: np.ndarray) -> np.ndarray:
    return img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


# ----- channel viewer --------------------------------------------------------------------------
SPACES = ("RGB", "HSV", "HSI", "Lab", "YCrCb")


def channel_view(img: np.ndarray, space: str) -> np.ndarray:
    """2×2 grid: the image and its three channels in the chosen color space, each scaled to 0–255."""
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if space == "RGB":
        names, chans = ("R", "G", "B"), [color[..., 2], color[..., 1], color[..., 0]]
    elif space == "HSV":
        hsv = cv2.cvtColor(color, cv2.COLOR_BGR2HSV)
        names, chans = ("H", "S", "V"), [(hsv[..., 0].astype(np.float64) * 255 / 179).astype(np.uint8),
                                         hsv[..., 1], hsv[..., 2]]
    elif space == "HSI":
        names = ("H", "S", "I")
        chans = [np.clip(np.round(c * 255), 0, 255).astype(np.uint8) for c in bgr_to_hsi(color)]
    elif space == "Lab":
        lab = cv2.cvtColor(color, cv2.COLOR_BGR2LAB)
        names, chans = ("L", "a", "b"), [lab[..., 0], lab[..., 1], lab[..., 2]]
    else:
        ycc = cv2.cvtColor(color, cv2.COLOR_BGR2YCrCb)
        names, chans = ("Y", "Cr", "Cb"), [ycc[..., 0], ycc[..., 1], ycc[..., 2]]
    h, w = color.shape[:2]
    th, tw = max(1, h // 2), max(1, w // 2)
    tiles = [cv2.resize(color, (tw, th), interpolation=cv2.INTER_AREA)]
    for name, ch in zip(names, chans):
        tiles.append(cv2.cvtColor(cv2.resize(ch, (tw, th), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR))
    for tile, label in zip(tiles, (space, *names)):
        if th >= 24 and tw >= 60:
            cv2.rectangle(tile, (0, 0), (58, 20), (0, 0, 0), -1)
            cv2.putText(tile, label, (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])])


register(Operation(
    id="matisse.channels", name="Channel Viewer", section="matisse", chapter=CH6,
    formula=r"$I = \frac{R+G+B}{3},\ \ S = 1 - \frac{3\,\min(R,G,B)}{R+G+B},\ \ H = \theta\ \mathrm{or}\ 360^\circ - \theta$",
    summary="Shows the image and its three channels in RGB, HSV, HSI (written by hand from the slide formulas), "
            "Lab or YCrCb. Compare how each space separates brightness from color: V, I, L and Y look like a "
            "grayscale photo; H, a/b and Cr/Cb carry the color.",
    params=(Param("space", "Color space", "choice", "HSI", choices=SPACES, tooltip="Which channels to show"),),
    fn=channel_view,
    code=lambda p: source(bgr_to_hsi, channel_view, call=f"result = channel_view(img, {p['space']!r})"),
    tooltip="See R, G, B / H, S, V / H, S, I / L, a, b / Y, Cr, Cb",
))


# ----- pseudo-color ------------------------------------------------------------------------------
MAPS = ("JET", "HOT", "VIRIDIS", "TURBO", "PARULA", "INFERNO", "BONE", "OCEAN")



def pseudo_color(gray: np.ndarray, mode: str, colormap: str, bands: int) -> np.ndarray:
    if mode == "Colormap":
        return cv2.applyColorMap(gray, getattr(cv2, f"COLORMAP_{colormap}"))
    palette = np.array([(213, 179, 127), (39, 162, 201), (139, 154, 108), (78, 193, 242), (43, 57, 192),
                        (152, 165, 232), (120, 90, 60), (230, 230, 230)], np.uint8)
    index = (gray.astype(np.int32) * bands) // 256        # intensity slicing into equal bands
    return palette[index]


def _pseudo_curve(img: np.ndarray, p: dict) -> dict:
    lut = pseudo_color(np.arange(256, dtype=np.uint8).reshape(16, 16), p["mode"], p["colormap"], p["bands"])
    lut = lut.reshape(256, 3)
    return {"B": lut[:, 0], "G": lut[:, 1], "R": lut[:, 2]}


register(Operation(
    id="matisse.pseudo", name="Pseudo-Color", section="matisse", chapter=CH6,
    formula=r"$(R, G, B) = \left(T_R(r),\ T_G(r),\ T_B(r)\right)$",
    summary="Maps each gray level to a color so small intensity differences become visible. A colormap uses three "
            "smooth transfer functions (the R, G, B curves); intensity slicing splits the range into equal bands "
            "with one color each.",
    params=(Param("mode", "Mode", "choice", "Colormap", choices=("Colormap", "Intensity slicing (bands)"),
                  tooltip="Continuous colormap or equal bands"),
            Param("colormap", "Colormap", "choice", "TURBO", choices=MAPS, active_when=("mode", ("Colormap",)),
                  tooltip="OpenCV colormap"),
            Param("bands", "Number of bands", "int", 5, 2, 8, 1, widget="slider",
                  active_when=("mode", ("Intensity slicing (bands)",)), tooltip="How many equal bands")),
    fn=pseudo_color, input_kind="gray", curve=_pseudo_curve,
    code=lambda p: source(pseudo_color, call=f"result = pseudo_color(img, {p['mode']!r}, {p['colormap']!r}, {p['bands']})"),
    tooltip="False color from gray levels",
))


# ----- hue segmentation --------------------------------------------------------------------------
HUE_OUT = ("Keep color, gray elsewhere", "Mask", "Keep color, black elsewhere")


def hue_segment(img: np.ndarray, h_lo: int, h_hi: int, s_min: int, v_min: int, output: str) -> np.ndarray:
    """Pixels whose hue is in [h_lo, h_hi] (OpenCV hue runs 0–179; h_lo > h_hi wraps around red)."""
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    hsv = cv2.cvtColor(color, cv2.COLOR_BGR2HSV)
    if h_lo <= h_hi:
        mask = cv2.inRange(hsv, (h_lo, s_min, v_min), (h_hi, 255, 255))
    else:
        mask = cv2.inRange(hsv, (h_lo, s_min, v_min), (179, 255, 255)) | \
            cv2.inRange(hsv, (0, s_min, v_min), (h_hi, 255, 255))
    if output == "Mask":
        return mask
    if output == "Keep color, black elsewhere":
        return cv2.bitwise_and(color, color, mask=mask)
    gray = cv2.cvtColor(cv2.cvtColor(color, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    return np.where(mask[..., None] > 0, color, gray)


register(Operation(
    id="matisse.hue", name="Hue Segmentation (HSV)", section="matisse", chapter=CH6,
    formula=r"$\mathrm{mask} = [\,H_{lo} \leq H \leq H_{hi}\,] \wedge [\,S \geq S_{min}\,] \wedge [\,V \geq V_{min}\,]$",
    summary="Selects colors by hue, which doesn't change much with lighting — easier than thresholding R, G and B. "
            "OpenCV stores hue as 0–179 (degrees ÷ 2): red 0, yellow 30, green 60, cyan 90, blue 120, magenta 150 — "
            "the strip under the sliders shows the selected range. The S and V minimums drop grays and dark pixels, "
            "whose hue is meaningless. Try the color wheel.",
    params=(Param("h_lo", "Hue from (0–179)", "int", 35, 0, 179, 1, widget="slider", tooltip="Start of the hue range"),
            Param("h_hi", "Hue to (0–179)", "int", 85, 0, 179, 1, widget="slider",
                  tooltip="End of the hue range; smaller than 'from' wraps around red"),
            Param("s_min", "Min saturation", "int", 60, 0, 255, 1, widget="slider", tooltip="Drop grayish pixels"),
            Param("v_min", "Min value", "int", 40, 0, 255, 1, widget="slider", tooltip="Drop dark pixels"),
            Param("output", "Show", "choice", HUE_OUT[0], choices=HUE_OUT, tooltip="How to show the selection")),
    fn=hue_segment, hue_strip=("h_lo", "h_hi"),
    code=lambda p: source(hue_segment, call=f"result = hue_segment(img, {p['h_lo']}, {p['h_hi']}, {p['s_min']}, "
                                             f"{p['v_min']}, {p['output']!r})"),
    tooltip="Select a hue range with a live mask",
))


# ----- color slicing -------------------------------------------------------------------------------
def color_slice(img: np.ndarray, r: int, g: int, b: int, width: int, shape: str) -> np.ndarray:
    """Keep colors near the prototype (cube of side W or sphere of radius R0); others become neutral gray."""
    color = (img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)).astype(np.float64)
    diff = color - np.array([b, g, r], np.float64)
    if shape == "Cube":
        inside = np.all(np.abs(diff) <= width / 2, axis=-1)
    else:
        inside = np.sqrt((diff ** 2).sum(axis=-1)) <= width
    out = np.full_like(color, 128.0)
    out[inside] = color[inside]
    return out.astype(np.uint8)


register(Operation(
    id="matisse.color_slice", name="Color Slicing", section="matisse", chapter=CH6,
    formula=r"$s_i = r_i\ \ \mathrm{if}\ \ \sum_j (r_j - a_j)^2 \leq R_0^2,\ \ \mathrm{else}\ \ 0.5$",
    summary="Keeps the colors close to a prototype color a = (R, G, B) — inside a cube of side W or a sphere of "
            "radius R₀ in RGB space — and turns everything else neutral gray, like the slide example. Click the "
            "image to pick the prototype from a pixel; the box under the sliders shows it.",
    params=(Param("r", "Prototype R", "int", 200, 0, 255, 1, widget="slider", tooltip="Red of the prototype"),
            Param("g", "Prototype G", "int", 60, 0, 255, 1, widget="slider", tooltip="Green of the prototype"),
            Param("b", "Prototype B", "int", 60, 0, 255, 1, widget="slider", tooltip="Blue of the prototype"),
            Param("width", "W (cube side) / R₀ (sphere radius)", "int", 120, 1, 442, 1, widget="slider",
                  tooltip="How far a color may be from the prototype"),
            Param("shape", "Region", "choice", "Sphere", choices=("Sphere", "Cube"), tooltip="Distance rule")),
    fn=color_slice, pick=("r", "g", "b"),
    code=lambda p: source(color_slice, call=f"result = color_slice(img, {p['r']}, {p['g']}, {p['b']}, {p['width']}, "
                                             f"{p['shape']!r})"),
    tooltip="Keep colors near a prototype color — click the image to pick it",
))


# ----- k-means color quantization --------------------------------------------------------------
def kmeans_colors(img: np.ndarray, k: int) -> tuple[np.ndarray, float]:
    """Cluster the pixels in Lab (perceptual distances) and paint each with its cluster's mean color."""
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    lab = cv2.cvtColor(color, cv2.COLOR_BGR2LAB)
    data = lab.reshape(-1, 3).astype(np.float32)
    k = min(k, len(data))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(4360)                                    # same clusters every run
    compactness, labels, centers = cv2.kmeans(data, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    quant = centers.astype(np.uint8)[labels.ravel()].reshape(lab.shape)
    return cv2.cvtColor(quant, cv2.COLOR_LAB2BGR), float(compactness)


register(Operation(
    id="matisse.kmeans", name="k-Means Color Quantization", section="matisse", chapter=CH6,
    formula=r"$\min_{\mu_1 \ldots \mu_K}\ \sum_i\ |\,x_i - \mu_{c(i)}\,|^2\quad (x_i\ \mathrm{in\ Lab})$",
    summary="Groups all pixel colors into K clusters and paints each pixel with its cluster's mean — a poster with "
            "K colors. Clustering in Lab makes the distances closer to what the eye perceives than RGB.",
    params=(Param("k", "Number of colors K", "int", 6, 2, 16, 1, widget="slider", tooltip="Number of clusters"),),
    fn=lambda img, k=6: kmeans_colors(img, k)[0], heavy=True,
    info=lambda img, p: {"Clusters K": p["k"]},
    code=lambda p: source(kmeans_colors, call=f"result, compactness = kmeans_colors(img, {p['k']})"),
    tooltip="Reduce the image to K colors",
))


# ----- white balance, saturation/brightness, skin -------------------------------------------------
def gray_world(img: np.ndarray) -> np.ndarray:
    """Scale B, G, R so their means are equal: the average color of the scene becomes gray."""
    color = (img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)).astype(np.float64)
    means = color.reshape(-1, 3).mean(axis=0)
    gain = means.mean() / np.maximum(means, 1e-6)
    return np.clip(np.round(color * gain), 0, 255).astype(np.uint8)


register(Operation(
    id="matisse.grayworld", name="Gray-World White Balance", section="matisse", chapter=CH6,
    formula=r"$c' = c \cdot \frac{\bar{k}}{\bar{c}},\quad \bar{k} = \frac{\bar{R} + \bar{G} + \bar{B}}{3}$",
    summary="Assumes the scene averages to gray. Each channel is scaled so its mean equals the overall mean, which "
            "removes a uniform color cast (e.g. warm indoor light).",
    params=(), fn=gray_world, instant=True,
    info=lambda img, p: {"Channel means (B, G, R)": str(tuple(round(float(m), 1) for m in _bgr(img).reshape(-1, 3).mean(0)))},
    code=lambda p: source(gray_world, call="result = gray_world(img)"),
    tooltip="Remove a color cast",
))


def adjust_sv(img: np.ndarray, sat: float, val: float) -> np.ndarray:
    """Scale S and V in HSV, keeping H. Works in float HSV (H in degrees, S and V in 0–1):
    OpenCV's 8-bit HSV rounds hue to 0–179, so even a = b = 1 would shift colors slightly."""
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    hsv = cv2.cvtColor(color.astype(np.float32) / 255.0, cv2.COLOR_BGR2HSV)
    hsv[..., 1] = np.clip(hsv[..., 1] * sat, 0.0, 1.0)
    hsv[..., 2] = np.clip(hsv[..., 2] * val, 0.0, 1.0)
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    return np.clip(np.round(bgr * 255.0), 0, 255).astype(np.uint8)


register(Operation(
    id="matisse.sv", name="Saturation & Brightness (HSV)", section="matisse", chapter=CH6,
    formula=r"$S' = \min(1,\ a\,S),\qquad V' = \min(1,\ b\,V)\qquad (S, V \in [0, 1])$",
    summary="Scales saturation and value in HSV while keeping hue: colors get more vivid (a > 1) or washed out "
            "(a < 1) without shifting toward another color.",
    params=(Param("sat", "Saturation × a", "float", 1.5, 0.1, 4.0, 0.01, widget="slider", scale="log",
                  tooltip="Multiply S"),
            Param("val", "Brightness × b", "float", 1.0, 0.1, 4.0, 0.01, widget="slider", scale="log",
                  tooltip="Multiply V")),
    fn=adjust_sv,
    code=lambda p: source(adjust_sv, call=f"result = adjust_sv(img, {p['sat']}, {p['val']})"),
    tooltip="Change saturation and brightness",
))


def skin_mask(img: np.ndarray, cr_lo: int, cr_hi: int, cb_lo: int, cb_hi: int, output: str) -> np.ndarray:
    """Classic skin rule in YCrCb: skin tones fall in a small Cr–Cb box whatever their brightness Y."""
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    ycc = cv2.cvtColor(color, cv2.COLOR_BGR2YCrCb)
    mask = cv2.inRange(ycc, (0, cr_lo, cb_lo), (255, cr_hi, cb_hi))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))   # drop isolated pixels
    if output == "Mask":
        return mask
    return cv2.bitwise_and(color, color, mask=mask)


register(Operation(
    id="matisse.skin", name="Skin Detection (YCrCb)", section="matisse", chapter=CH6,
    formula=r"$\mathrm{skin} = [\,133 \leq C_r \leq 173\,] \wedge [\,77 \leq C_b \leq 127\,]$",
    summary="Skin of very different brightness has similar chroma, so a box in the Cr–Cb plane (ignoring Y) finds "
            "it. A 5×5 opening removes isolated pixels. Try it with a webcam or a photo; the color patches sample "
            "has two skin-like swatches.",
    params=(Param("cr_lo", "Cr from", "int", 133, 0, 255, 1, tooltip="Lower Cr"),
            Param("cr_hi", "Cr to", "int", 173, 0, 255, 1, tooltip="Upper Cr"),
            Param("cb_lo", "Cb from", "int", 77, 0, 255, 1, tooltip="Lower Cb"),
            Param("cb_hi", "Cb to", "int", 127, 0, 255, 1, tooltip="Upper Cb"),
            Param("output", "Show", "choice", "Skin only", choices=("Skin only", "Mask"), tooltip="Output")),
    fn=skin_mask,
    code=lambda p: source(skin_mask, call=f"result = skin_mask(img, {p['cr_lo']}, {p['cr_hi']}, {p['cb_lo']}, "
                                           f"{p['cb_hi']}, {p['output']!r})"),
    tooltip="Find skin tones with a Cr–Cb box",
))
