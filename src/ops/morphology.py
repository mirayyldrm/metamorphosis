"""F · Thresholding (Ch.5) and morphological operations (Ch.4)."""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register

CHAPTER_T = "Ch.5 · Thresholding"
CHAPTER_M = "Ch.4 · Morphological image processing"


# ----- iterative global threshold (SPEC §9 · 2, explained line by line in the study notes) ----
def iterative_global_threshold(gray: np.ndarray, eps: float = 0.5,
                               max_iter: int = 100) -> tuple[float, int, np.ndarray]:
    """Ch.5 basic global thresholding. Returns (T, iterations, binary).

    1. T₀ = mean intensity.
    2. Split into G1 (f > T) and G2 (f ≤ T); μ1, μ2 = their means.
    3. T = (μ1 + μ2) / 2.
    4. Repeat until |ΔT| < eps.
    """
    T = float(gray.mean())
    iterations = 0
    while iterations < max_iter:
        iterations += 1
        g1 = gray[gray > T]
        g2 = gray[gray <= T]
        mu1 = float(g1.mean()) if g1.size else T
        mu2 = float(g2.mean()) if g2.size else T
        T_new = (mu1 + mu2) / 2
        converged = abs(T_new - T) < eps
        T = T_new
        if converged:
            break
    binary = np.where(gray > T, 255, 0).astype(np.uint8)
    return T, iterations, binary


THRESH_METHODS = ("Manual (fixed T)", "Iterative (Ch.5)", "Otsu")


def threshold(gray: np.ndarray, method: str = "Otsu", T: int = 128, invert: bool = False) -> np.ndarray:
    return _threshold(gray, method, T, invert)[0]


def _threshold(gray: np.ndarray, method: str, T: int, invert: bool) -> tuple[np.ndarray, dict]:
    info: dict = {}
    if method == THRESH_METHODS[0]:
        _, binary = cv2.threshold(gray, T, 255, cv2.THRESH_BINARY)
        info["T"] = float(T)
    elif method == THRESH_METHODS[1]:
        t, n, binary = iterative_global_threshold(gray)
        info.update({"T": round(t, 2), "Iterations": n, "_note": f"{n} iteration{'s' if n != 1 else ''}"})
    else:
        t, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        info["T"] = float(t)
    if invert:
        binary = 255 - binary
    info["Foreground (white)"] = f"{100.0 * np.count_nonzero(binary) / binary.size:.1f} %"
    return binary, info


_ITER_CODE = ("T = img.mean()  # T0 = mean intensity\n"
              "while True:\n"
              "    mu1 = img[img > T].mean()   # mean of G1\n"
              "    mu2 = img[img <= T].mean()  # mean of G2\n"
              "    T_new = (mu1 + mu2) / 2\n"
              "    done = abs(T_new - T) < 0.5\n"
              "    T = T_new\n"
              "    if done:\n"
              "        break\n"
              "result = np.where(img > T, 255, 0).astype(np.uint8)")


def _threshold_code(p: dict) -> str:
    if p["method"] == THRESH_METHODS[0]:
        code = f"_, result = cv2.threshold(img, {p['T']}, 255, cv2.THRESH_BINARY)"
    elif p["method"] == THRESH_METHODS[1]:
        code = _ITER_CODE
    else:
        code = "T, result = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)"
    return code + ("\nresult = 255 - result  # invert: objects darker than the background" if p["invert"] else "")


def _threshold_curve(gray: np.ndarray, p: dict) -> tuple[np.ndarray, np.ndarray]:
    t = _threshold(gray, p["method"], p["T"], False)[1]["T"]
    r = np.arange(256)
    s = np.where(r > t, 255, 0)
    return r, (255 - s) if p["invert"] else s


THRESH_FORMULAS = {
    THRESH_METHODS[0]: r"$g(x,y) = 255\ \mathrm{if}\ f(x,y) > T,\ \mathrm{else}\ 0$",
    THRESH_METHODS[1]: r"$T_{k+1} = \frac{\mu_1(T_k) + \mu_2(T_k)}{2},\quad \mathrm{stop\ when}\ |T_{k+1} - T_k| < 0.5$",
    THRESH_METHODS[2]: r"$T^{*} = \arg\max_{T}\ \sigma_B^2(T),\quad \sigma_B^2 = P_1 P_2\,(\mu_1 - \mu_2)^2$",
}

register(Operation(
    id="morph.threshold", name="Threshold (binary)", section="F", chapter=CHAPTER_T,
    formula=THRESH_FORMULAS["Otsu"], formula_for=lambda p: THRESH_FORMULAS[p["method"]],
    summary=("Turns a gray image into black and white. Manual uses a fixed T; Iterative repeats T = (μ1 + μ2)/2 "
             "from T0 = mean until T changes by less than 0.5; Otsu tries every T and keeps the one with the "
             "largest between-class variance σB² (P1, P2 = class fractions, μ1, μ2 = class means). "
             "T is drawn on the histogram. Invert makes dark objects white."),
    params=(Param("method", "Method", "choice", "Otsu", choices=THRESH_METHODS, tooltip="How T is chosen"),
            Param("T", "T", "int", 128, 0, 255, 1, active_when=("method", (THRESH_METHODS[0],)), found=True,
                  tooltip="Fixed threshold for Manual; Iterative and Otsu show the T they found here"),
            Param("invert", "Invert (objects darker than background)", "bool", False,
                  tooltip="Swap black and white, like THRESH_BINARY_INV")),
    fn=threshold, input_kind="gray", code=_threshold_code, curve=_threshold_curve,
    # "_input" lets the histogram dock draw T over the histogram of the image that was thresholded.
    info=lambda img, p: {**_threshold(img, p["method"], p["T"], p["invert"])[1], "_input": img},
    tooltip="Global (manual or iterative) or Otsu threshold",
))


# ----- morphology ---------------------------------------------------------------
SE_SHAPES = ("Rect", "Ellipse (disk)", "Cross", "Line (horizontal)", "Line (vertical)")
_CV_SHAPES = {"Rect": "MORPH_RECT", "Ellipse (disk)": "MORPH_ELLIPSE", "Cross": "MORPH_CROSS"}


def structuring_element(shape: str, size: int) -> np.ndarray:
    if shape == "Line (horizontal)":
        return np.ones((1, size), np.uint8)
    if shape == "Line (vertical)":
        return np.ones((size, 1), np.uint8)
    return cv2.getStructuringElement(getattr(cv2, _CV_SHAPES[shape]), (size, size))


def _se_code(p: dict) -> str:
    k = p["size"]
    if p["shape"] == "Line (horizontal)":
        return f"se = np.ones((1, {k}), np.uint8)\n"
    if p["shape"] == "Line (vertical)":
        return f"se = np.ones(({k}, 1), np.uint8)\n"
    return f"se = cv2.getStructuringElement(cv2.{_CV_SHAPES[p['shape']]}, ({k}, {k}))\n"


SE_PARAMS = (
    Param("shape", "Structuring element", "choice", "Rect", choices=SE_SHAPES,
          tooltip="Shape of the structuring element B"),
    Param("size", "SE size", "odd_int", 5, 1, 51, 2, widget="slider", tooltip="B is size×size (lines: 1×size)"),
    Param("iterations", "Iterations", "int", 1, 1, 10, 1, tooltip="How many times to apply the operation"),
)


def _morph(op_id: str, name: str, formula: str, summary: str, cv_op: str, tooltip: str) -> None:
    def fn(img: np.ndarray, shape: str = "Rect", size: int = 5, iterations: int = 1) -> np.ndarray:
        se = structuring_element(shape, size)
        if cv_op == "erode":
            return cv2.erode(img, se, iterations=iterations)
        if cv_op == "dilate":
            return cv2.dilate(img, se, iterations=iterations)
        return cv2.morphologyEx(img, getattr(cv2, cv_op), se, iterations=iterations)

    def code(p: dict) -> str:
        call = (f"cv2.{cv_op}(img, se, iterations={p['iterations']})" if cv_op in ("erode", "dilate")
                else f"cv2.morphologyEx(img, cv2.{cv_op}, se, iterations={p['iterations']})")
        return _se_code(p) + f"result = {call}"

    register(Operation(id=f"morph.{op_id}", name=name, section="F", chapter=CHAPTER_M, formula=formula,
                       summary=summary, params=SE_PARAMS, fn=fn, input_kind="binary", code=code, tooltip=tooltip,
                       kernel=lambda p: structuring_element(p["shape"], p["size"]),
                       kernel_kind="se", kernel_note="Structuring element B (black = 1, part of B)."))


_morph("erode", "Erode", r"$A \ominus B = \{\, z \mid (B)_z \subseteq A \,\}$",
       "Keeps a pixel only if the structuring element fits entirely inside the object there: objects shrink, "
       "thin parts and small specks disappear. On gray images it is a local minimum.",
       "erode", "Erosion: shrink objects")
_morph("dilate", "Dilate", r"$A \oplus B = \{\, z \mid (\hat{B})_z \cap A \neq \emptyset \,\}$",
       "Sets a pixel if the structuring element touches the object there: objects grow, small gaps and holes "
       "close. On gray images it is a local maximum.",
       "dilate", "Dilation: grow objects")
_morph("open", "Open", r"$A \circ B = (A \ominus B) \oplus B$",
       "Erosion followed by dilation: removes small bright noise and breaks thin bridges while keeping the size "
       "of larger objects. Idempotent: opening twice changes nothing.",
       "MORPH_OPEN", "Opening: remove small specks")
_morph("close", "Close", r"$A \bullet B = (A \oplus B) \ominus B$",
       "Dilation followed by erosion: fills small holes and joins narrow gaps while keeping the size of objects. "
       "Idempotent: closing twice changes nothing.",
       "MORPH_CLOSE", "Closing: fill small holes")
