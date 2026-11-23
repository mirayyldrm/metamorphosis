"""D · Spatial filters (Ch.3): mean, Gaussian, median, Laplacian and Sobel.

Linear filters slide a kernel over the image and replace each pixel by the
weighted sum of its neighbourhood; the median filter is nonlinear (an
order-statistics filter).
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register

CHAPTER = "Ch.3 · Spatial filtering"
KSIZES = ("1", "3", "5", "7")


def _k(min_: int, default: int = 5) -> Param:
    return Param("k", "Kernel size k", "odd_int", default, min_, 31, 2, widget="slider",
                 tooltip="Neighbourhood is k×k pixels; k must be odd so the kernel has a center")


# ----- smoothing --------------------------------------------------------------
def mean_filter(img: np.ndarray, k: int = 5) -> np.ndarray:
    return cv2.blur(img, (k, k))


register(Operation(
    id="filters.mean", name="Mean / Box", section="D", chapter=CHAPTER,
    formula=r"$g(x,y) = \frac{1}{k^2}\sum_{(s,t)\in S_{xy}} f(s,t)$",
    summary="Replaces each pixel by the average of its k×k neighbourhood (all weights 1/k²). "
            "It reduces noise but also blurs edges; larger k blurs more.",
    params=(_k(1),), fn=mean_filter,
    kernel=lambda p: np.full((p["k"], p["k"]), 1.0 / p["k"] ** 2),
    code=lambda p: f"result = cv2.blur(img, ({p['k']}, {p['k']}))",
    tooltip="Box (average) filter",
))


def gaussian_filter(img: np.ndarray, k: int = 5, sigma: float = 0.0) -> np.ndarray:
    return cv2.GaussianBlur(img, (k, k), sigma)


register(Operation(
    id="filters.gaussian", name="Gaussian", section="D", chapter=CHAPTER,
    formula=r"$G(x,y) = \frac{1}{2\pi\sigma^2}\,e^{-\frac{x^2+y^2}{2\sigma^2}}$",
    summary="Weighted average whose weights follow a 2-D Gaussian: near pixels count more than far ones, "
            "so it blurs more gently than the box filter. σ = 0 lets OpenCV derive σ from k.",
    params=(_k(1), Param("sigma", "σ (sigma)", "float", 0.0, 0.0, 10.0, 0.1, widget="slider",
                         tooltip="Spread of the Gaussian; 0 = derived from k")),
    fn=gaussian_filter,
    kernel=lambda p: np.outer(cv2.getGaussianKernel(p["k"], p["sigma"]), cv2.getGaussianKernel(p["k"], p["sigma"])),
    code=lambda p: f"result = cv2.GaussianBlur(img, ({p['k']}, {p['k']}), {p['sigma']})",
    tooltip="Gaussian smoothing",
))


def median_filter(img: np.ndarray, k: int = 5) -> np.ndarray:
    return cv2.medianBlur(img, k)


register(Operation(
    id="filters.median", name="Median", section="D", chapter=CHAPTER,
    formula=r"$g(x,y) = \mathrm{median}\,\{\,f(s,t) : (s,t)\in S_{xy}\,\}$",
    summary="Nonlinear (order-statistics) filter: sorts the k×k neighbourhood and takes the middle value. "
            "Isolated salt-and-pepper pixels never reach the middle, so they vanish while edges stay sharp.",
    params=(_k(3),), fn=median_filter,
    kernel=lambda p: np.ones((p["k"], p["k"])), kernel_kind="window",
    kernel_note="Nonlinear: no weights. The k×k values are sorted and the middle one is the output.",
    code=lambda p: f"result = cv2.medianBlur(img, {p['k']})",
    tooltip="Median filter (best for salt-and-pepper noise)",
))


# ----- derivatives -------------------------------------------------------------
def laplacian_kernel(ksize: int) -> np.ndarray:
    """The kernel cv2.Laplacian uses: its response to a single bright pixel (it is symmetric)."""
    size = max(3, ksize)
    delta = np.zeros((size + 2, size + 2))
    delta[size // 2 + 1, size // 2 + 1] = 1
    return cv2.Laplacian(delta, cv2.CV_64F, ksize=ksize)[1:-1, 1:-1]


def sobel_kernel(ksize: int, y: bool = False) -> np.ndarray:
    """Gx (or Gy) kernel as an outer product of a smoothing and a derivative filter."""
    dx, dy = (0, 1) if y else (1, 0)
    kx, ky = cv2.getDerivKernels(dx, dy, ksize)
    return np.outer(ky, kx)


def _smoothed(gray: np.ndarray, smooth: bool) -> np.ndarray:
    return cv2.GaussianBlur(gray, (5, 5), 0) if smooth else gray


LAPLACE_MODES = ("|∇²f| (absolute)", "Normalized 0–255", "Sharpened  g = f − c∇²f")


def laplacian(gray: np.ndarray, smooth: bool = True, ksize: str = "1", mode: str = LAPLACE_MODES[0],
              c: float = 1.0) -> np.ndarray:
    lap = cv2.Laplacian(_smoothed(gray, smooth), cv2.CV_64F, ksize=int(ksize))
    if mode == LAPLACE_MODES[0]:
        return cv2.convertScaleAbs(lap)
    if mode == LAPLACE_MODES[1]:
        return cv2.normalize(lap, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return np.clip(gray.astype(np.float64) - c * lap, 0, 255).astype(np.uint8)


def _laplacian_code(p: dict) -> str:
    src = "cv2.GaussianBlur(img, (5, 5), 0)" if p["smooth"] else "img"
    code = f"lap = cv2.Laplacian({src}, cv2.CV_64F, ksize={p['ksize']})  # keep negatives: 64-bit float\n"
    if p["mode"] == LAPLACE_MODES[0]:
        return code + "result = cv2.convertScaleAbs(lap)  # |∇²f|"
    if p["mode"] == LAPLACE_MODES[1]:
        return code + "result = cv2.normalize(lap, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)"
    return code + f"result = np.clip(img.astype(np.float64) - {p['c']} * lap, 0, 255).astype(np.uint8)  # g = f - c∇²f"


register(Operation(
    id="filters.laplacian", name="Laplacian", section="D", chapter=CHAPTER,
    formula=r"$\nabla^2 f = \frac{\partial^2 f}{\partial x^2} + \frac{\partial^2 f}{\partial y^2},\quad g = f - c\,\nabla^2 f$",
    summary="Second derivative: zero in flat areas, strong on both sides of an edge. ksize 1 is the slide's "
            "4-neighbour kernel [[0,1,0],[1,−4,1],[0,1,0]]. It amplifies noise, so a 5×5 Gaussian smooths first. "
            "Subtracting it from the image sharpens edges.",
    params=(Param("smooth", "Gaussian 5×5 pre-smoothing", "bool", True, tooltip="Reduce noise before differentiating"),
            Param("ksize", "ksize", "choice", "1", choices=KSIZES, tooltip="1 = 4-neighbour kernel; 3/5/7 = larger kernels"),
            Param("mode", "Output", "choice", LAPLACE_MODES[0], choices=LAPLACE_MODES,
                  tooltip="Absolute value, min–max normalized, or sharpened image"),
            Param("c", "Sharpening strength c", "float", 1.0, 0.1, 5.0, 0.1, widget="slider",
                  active_when=("mode", (LAPLACE_MODES[2],)), tooltip="g = f − c·∇²f")),
    fn=laplacian, input_kind="gray", code=_laplacian_code, kernel=lambda p: laplacian_kernel(int(p["ksize"])),
    tooltip="Second-derivative edges and Laplacian sharpening",
))


SOBEL_MODES = ("X  (∂f/∂x)", "Y  (∂f/∂y)", "Magnitude  √(Gx²+Gy²)", "Direction (HSV colors)")


def sobel(gray: np.ndarray, mode: str = SOBEL_MODES[0], smooth: bool = True, ksize: str = "3") -> np.ndarray:
    src = _smoothed(gray, smooth)
    k = int(ksize)
    gx = cv2.Sobel(src, cv2.CV_64F, 1, 0, ksize=k)
    gy = cv2.Sobel(src, cv2.CV_64F, 0, 1, ksize=k)
    if mode == SOBEL_MODES[0]:
        return cv2.convertScaleAbs(gx)
    if mode == SOBEL_MODES[1]:
        return cv2.convertScaleAbs(gy)
    mag = cv2.magnitude(gx, gy)
    if mode == SOBEL_MODES[2]:
        return cv2.convertScaleAbs(mag)
    angle = np.degrees(np.arctan2(gy, gx)) % 360           # gradient direction 0–360°
    hsv = np.zeros(gray.shape + (3,), np.uint8)
    hsv[..., 0] = (angle / 2).astype(np.uint8)              # OpenCV hue runs 0–179
    hsv[..., 1] = 255
    hsv[..., 2] = cv2.normalize(mag, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def _sobel_code(p: dict) -> str:
    src = "cv2.GaussianBlur(img, (5, 5), 0)" if p["smooth"] else "img"
    k = p["ksize"]
    code = (f"src = {src}\n"
            f"gx = cv2.Sobel(src, cv2.CV_64F, 1, 0, ksize={k})  # 64-bit float keeps negative edges\n"
            f"gy = cv2.Sobel(src, cv2.CV_64F, 0, 1, ksize={k})\n")
    if p["mode"] == SOBEL_MODES[0]:
        return code + "result = cv2.convertScaleAbs(gx)  # |Gx|: vertical edges"
    if p["mode"] == SOBEL_MODES[1]:
        return code + "result = cv2.convertScaleAbs(gy)  # |Gy|: horizontal edges"
    code += "mag = cv2.magnitude(gx, gy)  # sqrt(gx**2 + gy**2)\n"
    if p["mode"] == SOBEL_MODES[2]:
        return code + "result = cv2.convertScaleAbs(mag)"
    return code + ("angle = np.degrees(np.arctan2(gy, gx)) % 360\n"
                   "hsv = np.zeros(img.shape + (3,), np.uint8)\n"
                   "hsv[..., 0] = (angle / 2).astype(np.uint8)  # hue = direction\n"
                   "hsv[..., 1] = 255\n"
                   "hsv[..., 2] = cv2.normalize(mag, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)\n"
                   "result = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)")


register(Operation(
    id="filters.sobel", name="Sobel (X / Y)", section="D", chapter=CHAPTER,
    formula=r"$G_x = \frac{\partial f}{\partial x},\ \ G_y = \frac{\partial f}{\partial y},\ \ |\nabla f| = \sqrt{G_x^2 + G_y^2}$",
    summary="First derivatives: Sobel X responds to vertical edges, Sobel Y to horizontal ones. Results are "
            "computed in 64-bit float and shown as |G| with convertScaleAbs, because uint8 output would clip "
            "the negative edges. Magnitude combines both; Direction colors each edge by its angle.",
    params=(Param("mode", "Output", "choice", SOBEL_MODES[0], choices=SOBEL_MODES,
                  tooltip="X or Y derivative, gradient magnitude, or gradient direction as hue"),
            Param("smooth", "Gaussian 5×5 pre-smoothing", "bool", True, tooltip="Reduce noise before differentiating"),
            Param("ksize", "ksize", "choice", "3", choices=KSIZES, tooltip="Sobel kernel size")),
    fn=sobel, input_kind="gray", code=_sobel_code,
    kernel=lambda p: sobel_kernel(int(p["ksize"]), y=p["mode"] == SOBEL_MODES[1]),
    tooltip="Sobel X / Y edges, magnitude and direction",
))
