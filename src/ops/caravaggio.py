"""Caravaggio Lab (Ch.2–3 extras): log, intensity slicing, bit planes, quantization, unsharp masking.

All point operations here are built as 256-entry lookup tables, like the
required intensity transformations.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register

CH3 = "Ch.3 · Intensity transformations"
R = np.arange(256)


def _lut(values: np.ndarray) -> np.ndarray:
    return np.clip(np.round(values), 0, 255).astype(np.uint8)


# ----- log transform ---------------------------------------------------------
def log_lut(r_max: int) -> np.ndarray:
    """s = c · log(1 + r) with c = 255 / log(1 + r_max), so the brightest pixel maps to 255."""
    if r_max <= 0:
        return R.astype(np.uint8)
    c = 255.0 / np.log(1 + r_max)
    return _lut(c * np.log1p(R))


def log_transform(img: np.ndarray) -> np.ndarray:
    return cv2.LUT(img, log_lut(int(img.max())))


register(Operation(
    id="lab.log", name="Log Transform", section="caravaggio", chapter=CH3,
    formula=r"$s = c\,\log(1 + r),\quad c = \frac{255}{\log(1 + r_{max})}$",
    summary="Expands dark values and compresses bright ones, so detail hidden in the shadows becomes visible. "
            "c is chosen so the brightest pixel stays at 255. Typical use: displaying a wide dynamic range.",
    params=(), fn=log_transform, instant=True,
    curve=lambda img, p: (R, log_lut(int(img.max()))),
    info=lambda img, p: {"r_max": int(img.max()),
                         "c": round(255.0 / np.log(1 + int(img.max())), 3) if img.max() > 0 else "—"},
    code=lambda p: ("r_max = int(img.max())\n"
                    "c = 255 / np.log(1 + r_max)\n"
                    "lut = np.clip(np.round(c * np.log1p(np.arange(256))), 0, 255).astype(np.uint8)\n"
                    "result = cv2.LUT(img, lut)"),
    tooltip="Log transform: brighten the shadows",
))


# ----- intensity-level slicing ---------------------------------------------------
SLICE_MODES = ("Binary (highlight range)", "Retain background")


def slice_lut(lo: int, hi: int, mode: str, level: int, background: int = 50) -> np.ndarray:
    inside = (R >= min(lo, hi)) & (R <= max(lo, hi))
    other = background if mode == SLICE_MODES[0] else R
    return np.where(inside, level, other).astype(np.uint8)


def intensity_slicing(img: np.ndarray, lo: int = 100, hi: int = 180, mode: str = SLICE_MODES[0],
                      level: int = 255, background: int = 50) -> np.ndarray:
    return cv2.LUT(img, slice_lut(lo, hi, mode, level, background))


def _slice_info(gray: np.ndarray, p: dict) -> dict:
    a, b = min(p["lo"], p["hi"]), max(p["lo"], p["hi"])
    share = 100.0 * np.count_nonzero((gray >= a) & (gray <= b)) / gray.size
    note = f"{share:.1f} % of the pixels are in [{a}, {b}]"
    if share == 0:
        note += f" — the input only has levels {int(gray.min())}–{int(gray.max())}"
    return {"In range": f"{share:.1f} %", "_note": note, "_input": gray, "_range": (a, b)}


register(Operation(
    id="lab.slicing", name="Intensity-Level Slicing", section="caravaggio", chapter=CH3,
    formula=r"$s = L_h\ \ \mathrm{if}\ \ A \leq r \leq B,\ \ \mathrm{else}\ \ L_b\ \ \mathrm{(or}\ r\mathrm{)}$",
    summary="Highlights one range of intensities [A, B], shaded on the histogram with the share of pixels inside "
            "it. Binary mode sets everything else to the background level L_b (50, as in the slide's "
            "intensity_slice_binary example); Retain background keeps the other pixels unchanged. If [A, B] holds "
            "almost no pixels, Binary mode shows an almost uniform image: check the histogram.",
    params=(Param("lo", "A (range start)", "int", 100, 0, 255, 1, tooltip="Lowest highlighted intensity"),
            Param("hi", "B (range end)", "int", 180, 0, 255, 1, tooltip="Highest highlighted intensity"),
            Param("mode", "Outside the range", "choice", SLICE_MODES[0], choices=SLICE_MODES,
                  tooltip="Binary: others become 0; Retain background: others stay as they are"),
            Param("level", "Highlight level L_h", "int", 255, 0, 255, 1, tooltip="Output value inside [A, B]"),
            Param("background", "Background level L_b", "int", 50, 0, 255, 1, active_when=("mode", (SLICE_MODES[0],)),
                  tooltip="Output value outside [A, B] in Binary mode (the slide's example uses 50)")),
    fn=intensity_slicing, input_kind="gray", info=_slice_info,
    curve=lambda img, p: (R, slice_lut(p["lo"], p["hi"], p["mode"], p["level"], p["background"])),
    code=lambda p: ("r = np.arange(256)\n"
                    f"inside = (r >= {min(p['lo'], p['hi'])}) & (r <= {max(p['lo'], p['hi'])})\n"
                    f"lut = np.where(inside, {p['level']}, {p['background'] if p['mode'] == SLICE_MODES[0] else 'r'})"
                    ".astype(np.uint8)\n"
                    "result = cv2.LUT(img, lut)"),
    tooltip="Highlight a range of gray levels",
))


# ----- bit-plane slicing ----------------------------------------------------------
BIT_MODES = ("Single plane", "All 8 planes (grid)", "Reconstruct from top planes")


def bit_plane(gray: np.ndarray, k: int) -> np.ndarray:
    """Plane k (0 = least significant) as a black/white image."""
    return (((gray >> k) & 1) * 255).astype(np.uint8)


def plane_grid(gray: np.ndarray) -> np.ndarray:
    """Planes 7…4 on the top row and 3…0 below, each at half size, labeled."""
    h, w = gray.shape
    th, tw = max(1, h // 2), max(1, w // 2)
    tiles = []
    for k in range(7, -1, -1):
        tile = cv2.resize(bit_plane(gray, k), (tw, th), interpolation=cv2.INTER_NEAREST)
        if th >= 24 and tw >= 60:
            cv2.rectangle(tile, (0, 0), (58, 20), 128, -1)
            cv2.putText(tile, f"bit {k}", (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, 255, 1, cv2.LINE_AA)
        tiles.append(tile)
    return np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])


def bit_planes(gray: np.ndarray, mode: str = BIT_MODES[0], plane: int = 7, top: int = 4) -> np.ndarray:
    if mode == BIT_MODES[0]:
        return bit_plane(gray, plane)
    if mode == BIT_MODES[1]:
        return plane_grid(gray)
    mask = (0xFF << (8 - top)) & 0xFF  # keep the `top` most significant bits
    return gray & np.uint8(mask)


def _bit_curve(img: np.ndarray, p: dict):
    if p["mode"] == BIT_MODES[0]:
        return R, ((R >> p["plane"]) & 1) * 255
    if p["mode"] == BIT_MODES[2]:
        return R, R & ((0xFF << (8 - p["top"])) & 0xFF)
    return None


def _bit_code(p: dict) -> str:
    if p["mode"] == BIT_MODES[0]:
        return f"result = (((img >> {p['plane']}) & 1) * 255).astype(np.uint8)  # bit plane {p['plane']}"
    if p["mode"] == BIT_MODES[2]:
        mask = (0xFF << (8 - p["top"])) & 0xFF
        return f"result = img & np.uint8(0b{mask:08b})  # keep the top {p['top']} bit planes"
    return ("h, w = img.shape\n"
            "planes = [cv2.resize((((img >> k) & 1) * 255).astype(np.uint8), (w // 2, h // 2),\n"
            "                     interpolation=cv2.INTER_NEAREST) for k in range(7, -1, -1)]\n"
            "for k, tile in zip(range(7, -1, -1), planes):  # label each tile\n"
            "    cv2.rectangle(tile, (0, 0), (58, 20), 128, -1)\n"
            "    cv2.putText(tile, f'bit {k}', (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, 255, 1, cv2.LINE_AA)\n"
            "result = np.vstack([np.hstack(planes[:4]), np.hstack(planes[4:])])")


register(Operation(
    id="lab.bitplanes", name="Bit-Plane Slicing", section="caravaggio", chapter=CH3,
    formula=r"$r = \sum_{k=0}^{7} b_k\,2^k,\qquad \mathrm{plane}_k = b_k = \lfloor r / 2^k \rfloor\ \mathrm{mod}\ 2$",
    summary="An 8-bit pixel is the sum of 8 bits. Each bit plane is a binary image: the top planes carry the "
            "shapes, the bottom ones look like noise. Keeping only the top n planes rebuilds an approximation "
            "of the image — the same as quantizing to n bits.",
    params=(Param("mode", "Show", "choice", BIT_MODES[0], choices=BIT_MODES,
                  tooltip="One plane, all eight as a grid, or a reconstruction from the most significant planes"),
            Param("plane", "Plane k (0 = LSB, 7 = MSB)", "int", 7, 0, 7, 1,
                  active_when=("mode", (BIT_MODES[0],)), tooltip="Which bit to show"),
            Param("top", "Keep the top n planes", "int", 4, 1, 8, 1,
                  active_when=("mode", (BIT_MODES[2],)), tooltip="Planes 7 … 8−n are kept, the rest set to 0")),
    fn=bit_planes, input_kind="gray", curve=_bit_curve, code=_bit_code,
    tooltip="Show bit planes or rebuild from the most significant ones",
))


# ----- quantization (Ch.2) ---------------------------------------------------------
def quantize_lut(bits: int) -> np.ndarray:
    step = 2 ** (8 - bits)
    return ((R // step) * step).astype(np.uint8)


def quantize(img: np.ndarray, bits: int = 3) -> np.ndarray:
    """Keep 2^bits gray levels: s = ⌊r / Δ⌋ · Δ with Δ = 2^(8 − bits)."""
    return cv2.LUT(img, quantize_lut(bits))


register(Operation(
    id="lab.quantize", name="Quantization", section="caravaggio", chapter="Ch.2 · Sampling and quantization",
    formula=r"$s = \lfloor r / \Delta \rfloor \cdot \Delta,\qquad \Delta = 2^{\,8-b}$",
    summary="Reduces the number of gray levels to 2^b. With few levels, smooth gradients break into visible "
            "bands (false contouring). The transfer curve is a staircase with 2^b steps.",
    params=(Param("bits", "Bits per channel b", "int", 3, 1, 8, 1, widget="slider",
                  tooltip="Number of bits kept: 2^b levels (8 = unchanged)"),),
    fn=quantize, curve=lambda img, p: (R, quantize_lut(p["bits"])),
    info=lambda img, p: {"Levels": 2 ** p["bits"], "Step Δ": 2 ** (8 - p["bits"])},
    code=lambda p: (f"step = 2 ** (8 - {p['bits']})  # {2 ** p['bits']} levels\n"
                    "lut = ((np.arange(256) // step) * step).astype(np.uint8)\n"
                    "result = cv2.LUT(img, lut)"),
    tooltip="Reduce to 2^b gray levels (Ch.2)",
))


# ----- unsharp masking / high-boost ---------------------------------------------------
def unsharp_kernel(amount: float, k: int, sigma: float) -> np.ndarray:
    """f + a(f − G∗f) = ((1 + a)δ − a·G) ∗ f: unsharp masking is one linear filter."""
    g = np.outer(cv2.getGaussianKernel(k, sigma), cv2.getGaussianKernel(k, sigma))
    delta = np.zeros_like(g)
    delta[k // 2, k // 2] = 1
    return (1 + amount) * delta - amount * g


def unsharp(img: np.ndarray, amount: float = 1.0, k: int = 5, sigma: float = 0.0) -> np.ndarray:
    """g = f + amount · (f − blur(f)); amount = 1 is unsharp masking, > 1 is high-boost filtering."""
    f = img.astype(np.float64)
    blur = cv2.GaussianBlur(img, (k, k), sigma).astype(np.float64)
    return np.clip(f + amount * (f - blur), 0, 255).astype(np.uint8)


register(Operation(
    id="lab.unsharp", name="Unsharp Mask / High-Boost", section="caravaggio", chapter="Ch.3 · Spatial filtering",
    formula=r"$g = f + k\,(f - \bar{f})$",
    summary="Subtracting a blurred copy leaves the edges (the mask); adding the mask back makes edges stand out. "
            "k = 1 is unsharp masking, k > 1 is high-boost filtering, k < 1 a gentler sharpening.",
    params=(Param("amount", "k (amount)", "float", 1.0, 0.0, 5.0, 0.1, widget="slider",
                  tooltip="1 = unsharp masking, > 1 = high-boost"),
            Param("k", "Blur kernel size", "odd_int", 5, 3, 31, 2, widget="slider",
                  tooltip="Size of the Gaussian used for the blurred copy f̄"),
            Param("sigma", "Blur σ", "float", 0.0, 0.0, 10.0, 0.1, widget="slider", tooltip="0 = derived from k")),
    fn=unsharp, kernel=lambda p: unsharp_kernel(p["amount"], p["k"], p["sigma"]),
    kernel_note="equivalent single kernel (1 + k)·δ − k·G",
    code=lambda p: ("f = img.astype(np.float64)\n"
                    f"blur = cv2.GaussianBlur(img, ({p['k']}, {p['k']}), {p['sigma']}).astype(np.float64)\n"
                    f"result = np.clip(f + {p['amount']} * (f - blur), 0, 255).astype(np.uint8)  # g = f + k(f - f̄)"),
    tooltip="Sharpen with unsharp masking or high-boost",
))
