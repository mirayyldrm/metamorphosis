"""Mondrian Lab (Ch.5): segmentation — local thresholds, multi-level Otsu, edges, Hough, region growing, watershed.

The functions are self-contained (only cv2 and numpy), so "Show code" prints their real source.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register, source

CH5 = "Ch.5 · Image segmentation"


# ----- adaptive (local) thresholds ---------------------------------------------------------
def adaptive_threshold(gray: np.ndarray, method: str, block: int, c: float, invert: bool) -> np.ndarray:
    kind = cv2.ADAPTIVE_THRESH_MEAN_C if method == "Mean" else cv2.ADAPTIVE_THRESH_GAUSSIAN_C
    mode = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    return cv2.adaptiveThreshold(gray, 255, kind, mode, block, c)


register(Operation(
    id="mondrian.adaptive", name="Adaptive Threshold", section="mondrian", chapter=CH5,
    formula=r"$T(x,y) = m_{S_{xy}} - C\quad \mathrm{(mean\ or\ Gaussian\ weighted\ mean)}$",
    summary="Each pixel gets its own threshold: the (Gaussian-weighted) mean of its block×block neighbourhood minus "
            "C. It follows slow lighting changes, so it succeeds on the uneven-light text sample where one global "
            "threshold fails.",
    params=(Param("method", "Local mean", "choice", "Gaussian", choices=("Mean", "Gaussian"),
                  tooltip="Plain or Gaussian-weighted neighbourhood mean"),
            Param("block", "Block size", "odd_int", 31, 3, 151, 2, widget="slider", tooltip="Neighbourhood size"),
            Param("c", "C", "float", 10.0, -30.0, 30.0, 0.5, widget="slider", tooltip="Subtracted from the local mean"),
            Param("invert", "Invert", "bool", False, tooltip="Dark objects become white")),
    fn=adaptive_threshold, input_kind="gray",
    code=lambda p: source(adaptive_threshold, call=f"result = adaptive_threshold(img, {p['method']!r}, {p['block']}, "
                                                    f"{p['c']}, {p['invert']})"),
    tooltip="Local mean / Gaussian threshold",
))


NIBLACK = ("Niblack", "Sauvola")


def local_threshold(gray: np.ndarray, method: str, block: int, k: float, r: float) -> np.ndarray:
    kind = cv2.ximgproc.BINARIZATION_NIBLACK if method == "Niblack" else cv2.ximgproc.BINARIZATION_SAUVOLA
    return cv2.ximgproc.niBlackThreshold(gray, 255, cv2.THRESH_BINARY, block, k, binarizationMethod=kind, r=r)


register(Operation(
    id="mondrian.niblack", name="Niblack / Sauvola", section="mondrian", chapter=CH5,
    formula=r"$T_{Niblack} = m + k\,s,\qquad T_{Sauvola} = m\,[\,1 + k\,(s / R - 1)\,]$",
    summary="Local thresholds from the neighbourhood mean m and standard deviation s. Niblack follows texture "
            "closely (and amplifies background noise); Sauvola damps that by scaling with s/R — a standard choice "
            "for documents. Uses OpenCV contrib.",
    params=(Param("method", "Method", "choice", "Sauvola", choices=NIBLACK, tooltip="Formula for T"),
            Param("block", "Block size", "odd_int", 31, 3, 151, 2, widget="slider", tooltip="Neighbourhood size"),
            Param("k", "k", "float", 0.2, -1.0, 1.0, 0.01, widget="slider",
                  tooltip="Niblack: usually negative (−0.2); Sauvola: 0.2–0.5"),
            Param("r", "R (Sauvola)", "float", 128.0, 1.0, 255.0, 1.0, widget="slider",
                  active_when=("method", ("Sauvola",)), tooltip="Dynamic range of the standard deviation")),
    fn=local_threshold, input_kind="gray",
    code=lambda p: source(local_threshold, call=f"result = local_threshold(img, {p['method']!r}, {p['block']}, "
                                                 f"{p['k']}, {p['r']})"),
    tooltip="Niblack and Sauvola local thresholds",
))


# ----- multi-level (two-threshold) Otsu ------------------------------------------------------
def two_thresholds(gray: np.ndarray) -> tuple[int, int]:
    """Otsu with two thresholds: maximise Σ ω_k μ_k² over all t1 < t2 (same as the between-class variance)."""
    p = np.bincount(gray.ravel(), minlength=256) / gray.size
    w = np.cumsum(p)                                   # ω(t): fraction of pixels ≤ t
    mu = np.cumsum(p * np.arange(256))                 # first moment up to t
    best, best_t = -1.0, (85, 170)
    with np.errstate(divide="ignore", invalid="ignore"):
        for t1 in range(1, 254):
            t2 = np.arange(t1 + 1, 255)
            w0, w1, w2 = w[t1], w[t2] - w[t1], 1 - w[t2]
            m0, m1, m2 = mu[t1], mu[t2] - mu[t1], mu[-1] - mu[t2]
            score = np.nan_to_num(m0 ** 2 / w0) + np.nan_to_num(m1 ** 2 / w1) + np.nan_to_num(m2 ** 2 / w2)
            i = int(np.argmax(score))
            if score[i] > best:
                best, best_t = float(score[i]), (t1, int(t2[i]))
    return best_t


def three_classes(gray: np.ndarray, t1: int, t2: int) -> np.ndarray:
    """0 below t1, 128 between, 255 above t2."""
    return np.where(gray <= t1, 0, np.where(gray <= t2, 128, 255)).astype(np.uint8)


def multi_threshold(gray: np.ndarray, method: str = "Two-level Otsu", t1: int = 85, t2: int = 170) -> np.ndarray:
    if method == "Two-level Otsu":
        t1, t2 = two_thresholds(gray)
    return three_classes(gray, min(t1, t2), max(t1, t2))


def _multi_info(gray: np.ndarray, p: dict) -> dict:
    t1, t2 = two_thresholds(gray) if p["method"] == "Two-level Otsu" else (p["t1"], p["t2"])
    return {"t1": min(t1, t2), "t2": max(t1, t2)}


def _multi_code(p: dict) -> str:
    if p["method"] == "Two-level Otsu":
        return source(two_thresholds, three_classes, call="t1, t2 = two_thresholds(img)\n"
                                                          "result = three_classes(img, t1, t2)")
    return source(three_classes, call=f"result = three_classes(img, {min(p['t1'], p['t2'])}, {max(p['t1'], p['t2'])})")


_MANUAL = ("method", ("Manual",))
register(Operation(
    id="mondrian.multi", name="Multi-Level Threshold (3 classes)", section="mondrian", chapter=CH5,
    formula=r"$\{t_1^*, t_2^*\} = \arg\max_{t_1 < t_2}\ \sum_{k=0}^{2} \omega_k\,(\mu_k - \mu_T)^2$",
    summary="Two thresholds split the histogram into dark, middle and bright classes (0 / 128 / 255). Two-level "
            "Otsu tries every pair t1 < t2 and keeps the one with the largest between-class variance.",
    params=(Param("method", "Method", "choice", "Two-level Otsu", choices=("Two-level Otsu", "Manual"),
                  tooltip="Find t1, t2 automatically or set them"),
            Param("t1", "t1", "int", 85, 0, 255, 1, active_when=_MANUAL, found=True, tooltip="Lower threshold"),
            Param("t2", "t2", "int", 170, 0, 255, 1, active_when=_MANUAL, found=True, tooltip="Upper threshold")),
    fn=multi_threshold, input_kind="gray", info=_multi_info, code=_multi_code,
    curve=lambda img, p: (np.arange(256), three_classes(np.arange(256, dtype=np.uint8), *_multi_info(img, p).values())),
    tooltip="Three classes with two thresholds",
))


# ----- edge detectors -------------------------------------------------------------------------
EDGE_METHODS = ("Roberts", "Prewitt", "Sobel", "Scharr", "LoG", "Canny")


def edge_kernels(method: str) -> tuple[np.ndarray, np.ndarray]:
    """(Gx, Gy) kernels of the gradient operators."""
    if method == "Roberts":
        gx = np.array([[1, 0], [0, -1]], np.float64)
        return gx, np.array([[0, 1], [-1, 0]], np.float64)
    if method == "Prewitt":
        gx = np.array([[-1, 0, 1], [-1, 0, 1], [-1, 0, 1]], np.float64)
    elif method == "Sobel":
        gx = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], np.float64)
    else:  # Scharr
        gx = np.array([[-3, 0, 3], [-10, 0, 10], [-3, 0, 3]], np.float64)
    return gx, gx.T.copy()


def detect_edges(gray: np.ndarray, method: str, t1: int, t2: int, sigma: float) -> np.ndarray:
    if method == "Canny":
        return cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), t1, t2)
    if method == "LoG":
        smooth = cv2.GaussianBlur(gray, (0, 0), sigma)
        log = cv2.Laplacian(smooth, cv2.CV_64F, ksize=3)
        return cv2.normalize(np.abs(log), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    gx_k, gy_k = edge_kernels(method)
    f = gray.astype(np.float64)
    gx = cv2.filter2D(f, cv2.CV_64F, gx_k)
    gy = cv2.filter2D(f, cv2.CV_64F, gy_k)
    return cv2.convertScaleAbs(cv2.magnitude(gx, gy))


_CANNY = ("method", ("Canny",))
register(Operation(
    id="mondrian.edges", name="Edge Detectors", section="mondrian", chapter=CH5,
    formula=r"$|\nabla f| = \sqrt{G_x^2 + G_y^2}\qquad \mathrm{(Roberts,\ Prewitt,\ Sobel,\ Scharr;\ LoG;\ Canny)}$",
    summary="Gradient operators differ in their kernels: Roberts 2×2 diagonals, Prewitt equal weights, Sobel and "
            "Scharr weight the center row more. LoG smooths with a Gaussian, then takes the Laplacian. Canny adds "
            "non-maximum suppression (1-pixel edges) and hysteresis with two thresholds T1 < T2.",
    params=(Param("method", "Detector", "choice", "Canny", choices=EDGE_METHODS, tooltip="Edge operator"),
            Param("t1", "Canny T1 (low)", "int", 50, 0, 500, 1, widget="slider", active_when=_CANNY,
                  tooltip="Weak edges above T1 are kept only if they connect to strong ones"),
            Param("t2", "Canny T2 (high)", "int", 150, 0, 500, 1, widget="slider", active_when=_CANNY,
                  tooltip="Edges above T2 are strong"),
            Param("sigma", "LoG σ", "float", 2.0, 0.5, 8.0, 0.1, widget="slider", active_when=("method", ("LoG",)),
                  tooltip="Gaussian scale of the LoG")),
    fn=detect_edges, input_kind="gray",
    kernel=lambda p: edge_kernels(p["method"])[0] if p["method"] in EDGE_METHODS[:4] else None,
    kernel_note="Gx kernel (Gy is its transpose).",
    code=lambda p: source(edge_kernels, detect_edges, call=f"result = detect_edges(img, {p['method']!r}, {p['t1']}, "
                                                            f"{p['t2']}, {p['sigma']})"),
    tooltip="Roberts, Prewitt, Sobel, Scharr, LoG and Canny",
))


# ----- Hough transform -----------------------------------------------------------------------
def hough_lines(gray: np.ndarray, votes: int, min_length: int, max_gap: int) -> tuple[np.ndarray, int]:
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, votes, minLineLength=min_length, maxLineGap=max_gap)
    out = cv2.cvtColor(gray // 2, cv2.COLOR_GRAY2BGR)
    lines = [] if lines is None else lines[:, 0]
    for x1, y1, x2, y2 in lines:
        cv2.line(out, (int(x1), int(y1)), (int(x2), int(y2)), (39, 162, 201), 2, cv2.LINE_AA)
    cv2.rectangle(out, (0, 0), (150, 28), (0, 0, 0), -1)
    cv2.putText(out, f"{len(lines)} lines", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1,
                cv2.LINE_AA)
    return out, len(lines)


def hough_circles(gray: np.ndarray, min_dist: int, votes: int, min_r: int, max_r: int) -> tuple[np.ndarray, int]:
    circles = cv2.HoughCircles(cv2.medianBlur(gray, 5), cv2.HOUGH_GRADIENT, 1.2, min_dist,
                               param1=100, param2=votes, minRadius=min_r, maxRadius=max_r)
    out = cv2.cvtColor(gray // 2, cv2.COLOR_GRAY2BGR)
    circles = [] if circles is None else np.round(circles[0]).astype(int)
    for x, y, r in circles:
        cv2.circle(out, (int(x), int(y)), int(r), (39, 162, 201), 2, cv2.LINE_AA)
        cv2.circle(out, (int(x), int(y)), 3, (139, 154, 108), -1)
    cv2.rectangle(out, (0, 0), (150, 28), (0, 0, 0), -1)
    cv2.putText(out, f"{len(circles)} circles", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1,
                cv2.LINE_AA)
    return out, len(circles)


def hough(gray: np.ndarray, mode: str = "Lines", votes: int = 80, min_length: int = 40, max_gap: int = 10,
          min_dist: int = 60, acc: int = 30, min_r: int = 20, max_r: int = 90) -> np.ndarray:
    if mode == "Lines":
        return hough_lines(gray, votes, min_length, max_gap)[0]
    return hough_circles(gray, min_dist, acc, min_r, max_r)[0]


def _hough_info(gray: np.ndarray, p: dict) -> dict:
    if p["mode"] == "Lines":
        n = hough_lines(gray, p["votes"], p["min_length"], p["max_gap"])[1]
    else:
        n = hough_circles(gray, p["min_dist"], p["acc"], p["min_r"], p["max_r"])[1]
    word = "lines" if p["mode"] == "Lines" else "circles"
    return {f"{word.capitalize()} found": n, "_note": f"{n} {word}"}


def _hough_code(p: dict) -> str:
    if p["mode"] == "Lines":
        return source(hough_lines, call=f"result, n = hough_lines(img, {p['votes']}, {p['min_length']}, {p['max_gap']})")
    return source(hough_circles, call=f"result, n = hough_circles(img, {p['min_dist']}, {p['acc']}, {p['min_r']}, "
                                      f"{p['max_r']})")


_LINES, _CIRCLES = ("mode", ("Lines",)), ("mode", ("Circles",))
register(Operation(
    id="mondrian.hough", name="Hough Lines & Circles", section="mondrian", chapter=CH5,
    formula=r"$\rho = x\cos\theta + y\sin\theta\qquad (x - a)^2 + (y - b)^2 = r^2$",
    summary="Every edge pixel votes for all lines (ρ, θ) — or circles (a, b, r) — through it; shapes with many "
            "votes are drawn in gold. Lines: try the tiling or text samples; circles: the touching discs.",
    params=(Param("mode", "Find", "choice", "Lines", choices=("Lines", "Circles"), tooltip="Shape to detect"),
            Param("votes", "Line votes (threshold)", "int", 80, 10, 400, 1, widget="slider", active_when=_LINES,
                  tooltip="Minimum votes for a line"),
            Param("min_length", "Min line length", "int", 40, 5, 500, 1, widget="slider", active_when=_LINES,
                  tooltip="Shorter segments are dropped"),
            Param("max_gap", "Max gap", "int", 10, 1, 100, 1, widget="slider", active_when=_LINES,
                  tooltip="Segments closer than this are joined"),
            Param("min_dist", "Min center distance", "int", 60, 5, 400, 1, widget="slider", active_when=_CIRCLES,
                  tooltip="Circle centers closer than this are merged"),
            Param("acc", "Circle votes (param2)", "int", 30, 5, 150, 1, widget="slider", active_when=_CIRCLES,
                  tooltip="Lower finds more (and more false) circles"),
            Param("min_r", "Min radius", "int", 20, 0, 400, 1, widget="slider", active_when=_CIRCLES, tooltip="Pixels"),
            Param("max_r", "Max radius", "int", 90, 0, 600, 1, widget="slider", active_when=_CIRCLES,
                  tooltip="Pixels")),
    fn=hough, input_kind="gray", info=_hough_info, code=_hough_code,
    tooltip="Detect straight lines or circles",
))


# ----- region growing -------------------------------------------------------------------------
def region_grow(gray: np.ndarray, seed: tuple[int, int], tolerance: int, connectivity: int) -> np.ndarray:
    """Grow from the seed while |f − f(seed)| ≤ tolerance, through 4- or 8-connected neighbours."""
    h, w = gray.shape
    mask = np.zeros((h + 2, w + 2), np.uint8)
    flags = connectivity | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
    cv2.floodFill(gray.copy(), mask, seed, 0, tolerance, tolerance, flags)
    return mask[1:-1, 1:-1]


def region_overlay(gray: np.ndarray, region: np.ndarray, seed: tuple[int, int]) -> np.ndarray:
    out = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    tint = out.copy()
    tint[region > 0] = (39, 162, 201)
    out = cv2.addWeighted(out, 0.45, tint, 0.55, 0)
    cv2.circle(out, seed, 5, (255, 255, 255), -1)
    cv2.circle(out, seed, 5, (0, 0, 0), 1)
    return out


def region_growing(gray: np.ndarray, seed_x: int = 190, seed_y: int = 250, tolerance: int = 20,
                   connectivity: str = "8", output: str = "Overlay") -> np.ndarray:
    h, w = gray.shape
    seed = (min(max(seed_x, 0), w - 1), min(max(seed_y, 0), h - 1))
    region = region_grow(gray, seed, tolerance, int(connectivity))
    return region if output == "Mask" else region_overlay(gray, region, seed)


def _grow_info(gray: np.ndarray, p: dict) -> dict:
    h, w = gray.shape
    seed = (min(max(p["seed_x"], 0), w - 1), min(max(p["seed_y"], 0), h - 1))
    n = int(np.count_nonzero(region_grow(gray, seed, p["tolerance"], int(p["connectivity"]))))
    return {"Seed": f"({seed[0]}, {seed[1]}), f = {int(gray[seed[1], seed[0]])}",
            "Region": f"{n} px ({100 * n / gray.size:.1f} %)"}


def _grow_code(p: dict) -> str:
    seed = f"(min(max({p['seed_x']}, 0), img.shape[1] - 1), min(max({p['seed_y']}, 0), img.shape[0] - 1))"
    call = f"seed = {seed}\nregion = region_grow(img, seed, {p['tolerance']}, {p['connectivity']})\n"
    if p["output"] == "Mask":
        return source(region_grow, call=call + "result = region")
    return source(region_grow, region_overlay, call=call + "result = region_overlay(img, region, seed)")


register(Operation(
    id="mondrian.region", name="Region Growing (click a seed)", section="mondrian", chapter=CH5,
    formula=r"$R = \{\,p\ \mathrm{connected\ to\ seed} : |f(p) - f(\mathrm{seed})| \leq \tau\,\}$",
    summary="Click on the image to place the seed. The region grows to every neighbour whose value is within the "
            "tolerance τ of the seed's value. 4-connectivity grows through edges only, 8-connectivity also "
            "through corners (Ch.2 neighbours).",
    params=(Param("seed_x", "Seed x (click the image)", "int", 190, 0, 20000, 1, bound="x", tooltip="Column of the seed"),
            Param("seed_y", "Seed y", "int", 250, 0, 20000, 1, bound="y", tooltip="Row of the seed"),
            Param("tolerance", "Tolerance τ", "int", 20, 0, 255, 1, widget="slider",
                  tooltip="How far from the seed's value a pixel may be"),
            Param("connectivity", "Connectivity", "choice", "8", choices=("4", "8"), tooltip="4 or 8 neighbours"),
            Param("output", "Show", "choice", "Overlay", choices=("Overlay", "Mask"),
                  tooltip="Tinted region over the image, or a binary mask")),
    fn=region_growing, input_kind="gray", info=_grow_info, code=_grow_code, click=("seed_x", "seed_y"),
    tooltip="Grow a region from a clicked seed point",
))


# ----- marker-controlled watershed --------------------------------------------------------------
def watershed_split(img: np.ndarray, alpha: float, invert: bool, sigma: float = 2.5) -> tuple[np.ndarray, int]:
    """Separate touching objects: markers from the distance transform, then cv2.watershed."""
    color = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    gray = cv2.cvtColor(color, cv2.COLOR_BGR2GRAY)
    mode = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    _, binary = cv2.threshold(gray, 0, 255, mode + cv2.THRESH_OTSU)
    kernel = np.ones((3, 3), np.uint8)
    opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=2)
    sure_bg = cv2.dilate(opened, kernel, iterations=3)
    dist = cv2.distanceTransform(opened, cv2.DIST_L2, 5)
    _, sure_fg = cv2.threshold(dist, alpha * dist.max(), 255, cv2.THRESH_BINARY)
    sure_fg = sure_fg.astype(np.uint8)
    unknown = cv2.subtract(sure_bg, sure_fg)
    n, markers = cv2.connectedComponents(sure_fg)
    markers = markers + 1                      # background = 1, objects = 2 … n
    markers[unknown == 255] = 0                # 0 = let the watershed decide
    # cv2.watershed floods along color differences; on the raw photo the noise makes jagged lines,
    # so flood a smoothed copy: the lines stay on real edges and become smooth.
    markers = cv2.watershed(cv2.GaussianBlur(color, (0, 0), sigma), markers)
    rng = np.random.default_rng(4360)
    colors = rng.integers(70, 256, (n + 2, 3)).astype(np.uint8)
    colors[1] = 0                              # background
    out = cv2.addWeighted(color, 0.4, colors[np.clip(markers, 1, n + 1)], 0.6, 0)   # −1 lines count as background
    lines = markers == -1                      # watershed lines (OpenCV also marks the image border: skip it)
    lines[[0, -1], :] = False
    lines[:, [0, -1]] = False
    out[lines] = (255, 255, 255)
    count = n - 1
    cv2.rectangle(out, (0, 0), (150, 28), (0, 0, 0), -1)
    cv2.putText(out, f"{count} objects", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    return out, count


register(Operation(
    id="mondrian.watershed", name="Watershed (separate & count)", section="mondrian", chapter=CH5,
    formula=r"$\mathrm{markers} = \{\,D(x,y) > \alpha \max D\,\},\quad D = \mathrm{distance\ to\ background}$",
    summary="Touching objects are one blob after thresholding. The distance transform peaks at each object's "
            "center; those peaks become markers, and the watershed floods from them until the floods meet — the "
            "white lines. Try it on the touching discs.",
    params=(Param("alpha", "Marker level α", "float", 0.7, 0.1, 0.9, 0.01, widget="slider",
                  tooltip="Higher = smaller markers (splits more), lower = merges more"),
            Param("invert", "Objects darker than background", "bool", False, tooltip="Invert the Otsu threshold")),
    fn=lambda img, alpha=0.7, invert=False: watershed_split(img, alpha, invert)[0],
    info=lambda img, p: {"Objects": (n := watershed_split(img, p["alpha"], p["invert"])[1]), "_note": f"{n} objects"},
    code=lambda p: source(watershed_split, call=f"result, count = watershed_split(img, {p['alpha']}, {p['invert']})"),
    tooltip="Separate touching objects and count them",
))
