"""Escher Lab (Ch.4): morphological algorithms built from erosion and dilation.

The functions are self-contained (only cv2 and numpy), so "Show code" prints
their real source.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register, source
from ops.morphology import iterative_global_threshold

CH4 = "Ch.4 · Morphological image processing"
SHAPES = ("Ellipse (disk)", "Rect", "Cross")


# ----- black-and-white input for the shape algorithms ------------------------------------------
BIN_METHODS = ("Otsu", "Iterative (Ch.5)", "Manual (fixed T)")


def binarize(gray: np.ndarray, method: str, T: int, invert: bool) -> tuple[np.ndarray, float | None]:
    """A 0/255 image passes through; any other gray image is thresholded first. Returns (binary, T used)."""
    t = None
    if np.isin(gray, (0, 255)).all():
        binary = gray
    elif method == "Otsu":
        t, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    elif method == "Iterative (Ch.5)":
        t, _, binary = iterative_global_threshold(gray)
    else:
        t, binary = cv2.threshold(gray, T, 255, cv2.THRESH_BINARY)
    return (cv2.bitwise_not(binary) if invert else binary), t


BIN_PARAMS = (
    Param("binarize", "Threshold method", "choice", BIN_METHODS[0], choices=BIN_METHODS,
          tooltip="These algorithms need a black-and-white image: a gray or color input is thresholded first "
                  "with this method (a 0/255 input is used as it is)"),
    Param("T", "T", "int", 128, 0, 255, 1, active_when=("binarize", (BIN_METHODS[2],)), found=True,
          tooltip="Fixed T for Manual; Otsu and Iterative show the T they found here"),
    Param("invert", "Invert (objects darker than background)", "bool", False,
          tooltip="Objects must be white: tick this when they are dark on a bright background"))


def _bin(p: dict) -> tuple:
    return p["binarize"], p["T"], p["invert"]


def bin_call(p: dict) -> str:
    return f"binary, T = binarize(img, {p['binarize']!r}, {p['T']}, {p['invert']})\n"


def bin_info(gray: np.ndarray, p: dict) -> dict:
    """What the threshold step did: T (shown in the T box and on the histogram) and one line for the panel."""
    _, t = binarize(gray, *_bin(p))
    inverted = ", inverted" if p["invert"] else ""
    if t is None:
        return {"Threshold": "none (input already binary)" + inverted,
                "_threshold": "Input already binary (0/255): no threshold" + inverted}
    line = f"{p['binarize']}, T = {t:.0f}{inverted}"
    return {"T": round(float(t), 1), "_input": gray, "_found_note": p["binarize"] + inverted, "Threshold": line,
            "_threshold": "Input thresholded: " + line}


def make_se(shape: str, size: int) -> np.ndarray:
    kinds = {"Rect": cv2.MORPH_RECT, "Ellipse (disk)": cv2.MORPH_ELLIPSE, "Cross": cv2.MORPH_CROSS}
    return cv2.getStructuringElement(kinds[shape], (size, size))


def _se_params(default_shape: str = "Ellipse (disk)", default_size: int = 5, max_size: int = 51) -> tuple[Param, ...]:
    return (Param("shape", "Structuring element B", "choice", default_shape, choices=SHAPES,
                  tooltip="Shape of the structuring element"),
            Param("size", "B size", "odd_int", default_size, 3, max_size, 2, widget="slider",
                  tooltip="B is size×size pixels"))


def _se_kernel(p: dict) -> np.ndarray:
    return make_se(p["shape"], p["size"])


def _register(op_id: str, name: str, formula: str, summary: str, fn, call, params, input_kind: str,
              tooltip: str, helpers=(make_se,), kernel=_se_kernel, kernel_kind: str = "se", **extra) -> None:
    register(Operation(
        id=f"escher.{op_id}", name=name, section="escher", chapter=CH4, formula=formula, summary=summary,
        params=params, fn=fn, input_kind=input_kind, tooltip=tooltip,
        code=lambda p: source(*helpers, fn, call=call(p)),
        kernel=kernel, kernel_kind=kernel_kind,
        kernel_note="Structuring element B (black = 1)." if kernel_kind == "se" else "", **extra))


# ----- gradient, top-hat, black-hat -----------------------------------------------------
GRAD_KINDS = ("Gradient", "Top-hat", "Black-hat")
GRAD_FORMULAS = {"Gradient": r"$g = (A \oplus B) - (A \ominus B)$",
                 "Top-hat": r"$T_{hat}(A) = A - (A \circ B)$",
                 "Black-hat": r"$B_{hat}(A) = (A \bullet B) - A$"}


HAT_DISPLAY = ("Raw values", "Stretch min–max", "Equalize histogram")
_HATS = ("kind", ("Top-hat", "Black-hat"))


def morph_transform(img: np.ndarray, kind: str, shape: str, size: int, hat_size: int, display: str) -> np.ndarray:
    """Gradient uses the small B (size), the hats the large one (hat_size); then an optional display stretch."""
    ops = {"Gradient": cv2.MORPH_GRADIENT, "Top-hat": cv2.MORPH_TOPHAT, "Black-hat": cv2.MORPH_BLACKHAT}
    b = size if kind == "Gradient" else hat_size
    out = cv2.morphologyEx(img, ops[kind], make_se(shape, b))
    if display == "Stretch min–max":
        out = cv2.normalize(out, None, 0, 255, cv2.NORM_MINMAX)   # top-hat values are small: spread them
    elif display == "Equalize histogram":
        out = cv2.equalizeHist(out)                                # what the slide does after a top-hat
    return out


def _transform_info(img: np.ndarray, p: dict) -> dict:
    raw = morph_transform(img, p["kind"], p["shape"], p["size"], p["hat_size"], HAT_DISPLAY[0])
    lo, hi = int(raw.min()), int(raw.max())
    if p["display"] == HAT_DISPLAY[1]:
        note = f"values {lo}–{hi} stretched to 0–255 for display"
    elif p["display"] == HAT_DISPLAY[2]:
        note = f"values {lo}–{hi}, histogram equalized for display"
    else:
        note = f"values {lo}–{hi}" + (" — try 'Stretch min–max' to see them" if hi < 64 else "")
    return {"Raw values": f"{lo}–{hi}", "_note": note}


_register("gradient", "Gradient / Top-hat / Black-hat", GRAD_FORMULAS["Top-hat"],
          "Gradient = dilation − erosion: an outline of every edge (small B). Top-hat = image − opening: the bright "
          "details smaller than B that the opening removed, e.g. rice grains on an uneven background (the slide "
          "uses a 40×40 rectangle). Black-hat = closing − image: the small dark details. Hat values are small, so "
          "the result is stretched for display by default; the slide equalizes it and then thresholds with Otsu.",
          morph_transform, lambda p: (f"result = morph_transform(img, {p['kind']!r}, {p['shape']!r}, {p['size']}, "
                                      f"{p['hat_size']}, {p['display']!r})"),
          (Param("kind", "Transform", "choice", "Top-hat", choices=GRAD_KINDS, tooltip="Which transform"),
           Param("shape", "Structuring element B", "choice", "Rect", choices=SHAPES,
                 tooltip="Shape of the structuring element"),
           Param("size", "B size", "odd_int", 3, 3, 51, 2, widget="slider", active_when=("kind", ("Gradient",)),
                 tooltip="B is size×size pixels; small for a thin outline"),
           Param("hat_size", "B size (larger than the details)", "odd_int", 41, 3, 151, 2, widget="slider",
                 active_when=_HATS, tooltip="Details smaller than B are kept; larger shapes count as background"),
           Param("display", "Show the result", "choice", HAT_DISPLAY[1], choices=HAT_DISPLAY,
                 tooltip="Raw values, or spread them over 0–255 so they can be seen")),
          "gray", "Morphological gradient, top-hat and black-hat",
          kernel=lambda p: make_se(p["shape"], p["size"] if p["kind"] == "Gradient" else p["hat_size"]),
          formula_for=lambda p: GRAD_FORMULAS[p["kind"]], info=_transform_info)


# ----- illumination correction ----------------------------------------------------------------
def illumination_correction(img: np.ndarray, shape: str, size: int) -> np.ndarray:
    se = make_se(shape, size)
    tophat = cv2.morphologyEx(img, cv2.MORPH_TOPHAT, se)
    blackhat = cv2.morphologyEx(img, cv2.MORPH_BLACKHAT, se)
    return cv2.subtract(cv2.add(img, tophat), blackhat)  # saturating: stays in 0–255


_register("illumination", "Illumination Correction", r"$g = A + T_{hat}(A) - B_{hat}(A)$",
          "Adds the bright details (top-hat) and subtracts the dark ones (black-hat): contrast of small features "
          "increases while the slow background varies less. Use B larger than the details, e.g. 31.",
          illumination_correction, lambda p: f"result = illumination_correction(img, {p['shape']!r}, {p['size']})",
          _se_params(default_size=31, max_size=101), "gray", "img + top-hat − black-hat")


# ----- boundary extraction --------------------------------------------------------------------
def boundary(img: np.ndarray, shape: str, size: int) -> np.ndarray:
    return cv2.subtract(img, cv2.erode(img, make_se(shape, size)))


_register("boundary", "Boundary Extraction", r"$\beta(A) = A - (A \ominus B)$",
          "Subtracting the eroded set leaves only the pixels erosion removed: the boundary. A larger B gives a "
          "thicker boundary.",
          boundary, lambda p: f"result = boundary(img, {p['shape']!r}, {p['size']})",
          _se_params(default_shape="Cross", default_size=3), "binary", "Boundary: A − (A ⊖ B)")


# ----- hole filling (SPEC §9 · 4, explained line by line in the study notes) ------------------------
def fill_holes(binary: np.ndarray) -> np.ndarray:
    """Fill every background region that cannot be reached from outside the object."""
    h, w = binary.shape
    padded = cv2.copyMakeBorder(binary, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    flood = padded.copy()
    mask = np.zeros((h + 4, w + 4), np.uint8)
    cv2.floodFill(flood, mask, (0, 0), 255)
    holes = cv2.bitwise_not(flood)
    filled = cv2.bitwise_or(padded, holes)
    return filled[1:-1, 1:-1]


register(Operation(
    id="escher.fill_holes", name="Hole Filling", section="escher", chapter=CH4,
    formula=r"$X_k = (X_{k-1} \oplus B) \cap A^c,\qquad \mathrm{filled} = A \cup X^c_{\mathrm{outside}}$",
    summary="Flood-fills the background from outside the image: everything the flood cannot reach is a hole. "
            "Holes = NOT(flood); result = A OR holes. A 1-pixel border is added first, so it works even when an "
            "object touches the image corner.",
    params=BIN_PARAMS, fn=lambda img, **p: fill_holes(binarize(img, *_bin(p))[0]), input_kind="gray",
    info=bin_info,
    code=lambda p: source(iterative_global_threshold, binarize, fill_holes, call=bin_call(p) + "result = fill_holes(binary)"),
    tooltip="Fill holes inside objects",
))


# ----- connected components with a minimum area --------------------------------------------------
def count_objects(binary: np.ndarray, connectivity: int, min_area: int) -> tuple[np.ndarray, int]:
    """Label connected components, drop the ones smaller than min_area, number and count the rest."""
    n, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=connectivity)
    rng = np.random.default_rng(4360)
    colors = rng.integers(70, 256, (n, 3)).astype(np.uint8)
    colors[0] = 0                                                # background stays black
    small = stats[:, cv2.CC_STAT_AREA] < min_area
    small[0] = False
    colors[small] = 60                                           # too small: dark gray, not counted
    out = colors[labels]
    count = 0
    for i in range(1, n):
        if small[i]:
            continue
        count += 1
        x, y = int(centroids[i][0]), int(centroids[i][1])
        cv2.putText(out, str(count), (x - 7, y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(out, str(count), (x - 7, y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.rectangle(out, (0, 0), (150, 28), (0, 0, 0), -1)
    cv2.putText(out, f"{count} objects", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    return out, count


def _components(img: np.ndarray, connectivity: str = "8", min_area: int = 50, **p) -> np.ndarray:
    return count_objects(binarize(img, *_bin(p))[0], int(connectivity), min_area)[0]


def _components_info(img: np.ndarray, p: dict) -> dict:
    binary = binarize(img, *_bin(p))[0]
    n, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=int(p["connectivity"]))
    count = int((stats[1:, cv2.CC_STAT_AREA] >= p["min_area"]).sum())
    return {"Objects": count, "Too small (not counted)": n - 1 - count,
            "_note": f"{count} objects (area ≥ {p['min_area']} px)", **bin_info(img, p)}


register(Operation(
    id="escher.components", name="Connected Components (count)", section="escher", chapter=CH4,
    formula=r"$X_k = (X_{k-1} \oplus B) \cap A,\qquad \mathrm{count} = \#\{\,C : |C| \geq A_{min}\,\}$",
    summary="Gives each group of touching white pixels its own color and number, like counting cells in "
            "Assignment 1. Components smaller than the minimum area (noise specks) are shown in dark gray and not "
            "counted. 8-connectivity also joins pixels that touch only at a corner; 4-connectivity doesn't.",
    params=(Param("connectivity", "Connectivity", "choice", "8", choices=("4", "8"),
                  tooltip="4: only edge neighbours connect; 8: diagonal neighbours connect too (Ch.2)"),
            Param("min_area", "Minimum area (pixels)", "int", 50, 0, 5000, 1, widget="slider",
                  tooltip="Smaller components are ignored: they are usually noise")) + BIN_PARAMS,
    fn=_components, input_kind="gray", info=_components_info,
    code=lambda p: source(iterative_global_threshold, binarize, count_objects, call=bin_call(p) + (
        f"result, count = count_objects(binary, {p['connectivity']}, {p['min_area']})")),
    tooltip="Label, number and count objects (with a minimum area)",
))


# ----- convex hull -----------------------------------------------------------------------------
def convex_hulls(binary: np.ndarray, min_area: int) -> np.ndarray:
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = cv2.cvtColor(binary // 2, cv2.COLOR_GRAY2BGR)          # dim the objects
    for c in contours:
        if cv2.contourArea(c) >= min_area:
            cv2.drawContours(out, [cv2.convexHull(c)], -1, (139, 154, 108), 2, cv2.LINE_AA)
    return out


register(Operation(
    id="escher.hull", name="Convex Hull", section="escher", chapter=CH4,
    formula=r"$C(A) = \bigcup_i D_i,\qquad D_i = \mathrm{convergence\ of}\ (X \circledast B^i) \cup A$",
    summary="The smallest convex shape that contains each object, drawn over the image. The area between an "
            "object and its hull shows its concavities.",
    params=(Param("min_area", "Minimum area (pixels)", "int", 50, 0, 5000, 1, widget="slider",
                  tooltip="Skip tiny specks"),) + BIN_PARAMS,
    fn=lambda img, min_area=50, **p: convex_hulls(binarize(img, *_bin(p))[0], min_area), input_kind="gray",
    info=bin_info,
    code=lambda p: source(iterative_global_threshold, binarize, convex_hulls,
                          call=bin_call(p) + f"result = convex_hulls(binary, {p['min_area']})"),
    tooltip="Draw the convex hull of each object",
))


# ----- hit-or-miss ------------------------------------------------------------------------------
CORNER = ((-1, -1, 0), (-1, 1, 1), (0, 1, 0))


def hit_or_miss(binary: np.ndarray, kernel: tuple) -> np.ndarray:
    hits = cv2.morphologyEx(binary, cv2.MORPH_HITMISS, np.array(kernel, dtype=np.int32))
    out = cv2.cvtColor(binary // 3, cv2.COLOR_GRAY2BGR)          # dim the image, mark every hit
    for y, x in zip(*np.nonzero(hits)):
        cv2.circle(out, (int(x), int(y)), 4, (39, 162, 201), -1)
    return out


def _matches(img: np.ndarray, p: dict) -> int:
    binary = binarize(img, *_bin(p))[0]
    return int(np.count_nonzero(cv2.morphologyEx(binary, cv2.MORPH_HITMISS, np.array(p["kernel"], dtype=np.int32))))


register(Operation(
    id="escher.hitmiss", name="Hit-or-Miss", section="escher", chapter=CH4,
    formula=r"$A \circledast B = (A \ominus B_1) \cap (A^c \ominus B_2)$",
    summary="Finds an exact pattern: cells with 1 must be foreground, −1 must be background, · (0) don't matter. "
            "The default finds top-left corners. Click the cells to edit the pattern; matches are marked in gold.",
    params=(Param("kernel", "Pattern (click: 1 → · → −1)", "matrix", CORNER, levels=(1, 0, -1),
                  tooltip="1 = foreground, −1 = background, · = don't care"),) + BIN_PARAMS,
    fn=lambda img, kernel=CORNER, **p: hit_or_miss(binarize(img, *_bin(p))[0], kernel), input_kind="gray",
    kernel=lambda p: np.array(p["kernel"], dtype=float), kernel_kind="pattern",
    kernel_note="1 = must be foreground (red), −1 = must be background (blue), 0 = don't care.",
    info=lambda img, p: {**bin_info(img, p), "_note": f"{_matches(img, p)} matches"},
    code=lambda p: source(iterative_global_threshold, binarize, hit_or_miss,
                          call=bin_call(p) + f"result = hit_or_miss(binary, {p['kernel']})"),
    tooltip="Find a 3×3 pattern of foreground and background",
))


# ----- thinning and skeleton -------------------------------------------------------------------
THINNING = ("Zhang–Suen", "Guo–Hall")


def thinning(binary: np.ndarray, method: str) -> np.ndarray:
    kind = cv2.ximgproc.THINNING_ZHANGSUEN if method == "Zhang–Suen" else cv2.ximgproc.THINNING_GUOHALL
    return cv2.ximgproc.thinning(binary, thinningType=kind)


register(Operation(
    id="escher.thinning", name="Thinning", section="escher", chapter=CH4,
    formula=r"$A \otimes B = A - (A \circledast B)$",
    summary="Repeatedly peels boundary pixels that are not needed to keep the shape connected, until each object "
            "is a one-pixel-wide line. Uses OpenCV contrib (cv2.ximgproc).",
    params=(Param("method", "Algorithm", "choice", THINNING[0], choices=THINNING, tooltip="Thinning algorithm"),)
    + BIN_PARAMS,
    fn=lambda img, method=THINNING[0], **p: thinning(binarize(img, *_bin(p))[0], method), input_kind="gray",
    info=bin_info,
    code=lambda p: source(iterative_global_threshold, binarize, thinning,
                          call=bin_call(p) + f"result = thinning(binary, {p['method']!r})"),
    tooltip="Thin objects to 1-pixel lines",
))


# Lantuéjoul's morphological skeleton (SPEC §9 · 5, explained line by line in the study notes)
def morph_skeleton(binary: np.ndarray, se: np.ndarray) -> np.ndarray:
    """S(A) = ∪_k [(A ⊖ kB) − (A ⊖ kB) ∘ B], for k = 0, 1, … until A ⊖ kB is empty."""
    skeleton = np.zeros_like(binary)
    eroded = binary.copy()
    while cv2.countNonZero(eroded) > 0:
        opened = cv2.morphologyEx(eroded, cv2.MORPH_OPEN, se)
        skeleton = cv2.bitwise_or(skeleton, cv2.subtract(eroded, opened))
        smaller = cv2.erode(eroded, se)
        if np.array_equal(smaller, eroded):  # a set that fills the image never shrinks: stop
            break
        eroded = smaller
    return skeleton


register(Operation(
    id="escher.skeleton", name="Morphological Skeleton", section="escher", chapter=CH4,
    formula=r"$S(A) = \bigcup_{k=0}^{K} \left[ (A \ominus kB) - (A \ominus kB) \circ B \right]$",
    summary="Lantuéjoul's skeleton: erode again and again; at each step keep what an opening would remove. "
            "Unlike thinning, it may be disconnected, but the shape can be rebuilt from it.",
    params=_se_params(default_shape="Cross", default_size=3, max_size=9) + BIN_PARAMS,
    fn=lambda img, shape="Cross", size=3, **p: morph_skeleton(binarize(img, *_bin(p))[0], make_se(shape, size)),
    input_kind="gray", info=bin_info,
    code=lambda p: source(iterative_global_threshold, binarize, make_se, morph_skeleton, call=bin_call(p) + (
        f"result = morph_skeleton(binary, make_se({p['shape']!r}, {p['size']}))")),
    kernel=_se_kernel, kernel_kind="se", kernel_note="Structuring element B (black = 1).",
    tooltip="Skeleton by repeated erosion and opening",
))


# ----- custom structuring element --------------------------------------------------------------
DISK5 = ((0, 1, 1, 1, 0), (1, 1, 1, 1, 1), (1, 1, 1, 1, 1), (1, 1, 1, 1, 1), (0, 1, 1, 1, 0))
CUSTOM_OPS = ("Erode", "Dilate", "Open", "Close")


def morph_custom(img: np.ndarray, operation: str, se: tuple) -> np.ndarray:
    kernel = np.array(se, dtype=np.uint8)
    if not kernel.any():
        return img.copy()  # an empty B would erase everything
    ops = {"Erode": cv2.MORPH_ERODE, "Dilate": cv2.MORPH_DILATE, "Open": cv2.MORPH_OPEN, "Close": cv2.MORPH_CLOSE}
    return cv2.morphologyEx(img, ops[operation], kernel)


register(Operation(
    id="escher.custom_se", name="Custom Structuring Element", section="escher", chapter=CH4,
    formula=r"$A \ominus B,\ \ A \oplus B,\ \ A \circ B,\ \ A \bullet B\quad (B\ \mathrm{drawn\ by\ hand})$",
    summary="Draw B on the 5×5 grid (click a cell to toggle it) and see how its shape changes the result: a "
            "horizontal bar only acts horizontally, a diagonal only diagonally.",
    params=(Param("operation", "Operation", "choice", "Open", choices=CUSTOM_OPS, tooltip="Which operation"),
            Param("se", "B (click cells)", "matrix", DISK5, levels=(1, 0), tooltip="1 = part of B")),
    fn=morph_custom, input_kind="binary",
    kernel=lambda p: np.array(p["se"], dtype=float), kernel_kind="se", kernel_note="Your structuring element B.",
    code=lambda p: source(morph_custom, call=f"result = morph_custom(img, {p['operation']!r}, {p['se']})"),
    tooltip="Erode/dilate/open/close with a hand-drawn B",
))
