"""B · Affine transforms (Ch.2): rotation, scale, translation and shear with cv2.warpAffine.

Every operation builds a 2×3 matrix M with [x', y']ᵀ = M · [x, y, 1]ᵀ. The
Theory dock shows M and its 3×3 homogeneous form after each run.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

from core.registry import Operation, Param, register

CHAPTER = "Ch.2 · Geometric transformations"
INTERP = {"Nearest": cv2.INTER_NEAREST, "Bilinear": cv2.INTER_LINEAR, "Bicubic": cv2.INTER_CUBIC}
INTERP_NAME = {"Nearest": "INTER_NEAREST", "Bilinear": "INTER_LINEAR", "Bicubic": "INTER_CUBIC"}
BORDERS = {"Black": ("BORDER_CONSTANT", 0), "White": ("BORDER_CONSTANT", 255),
           "Replicate": ("BORDER_REPLICATE", 0), "Reflect": ("BORDER_REFLECT", 0)}
MAX_OUTPUT_PIXELS = 100_000_000

SHARED = (
    Param("interpolation", "Interpolation", "choice", "Bilinear", choices=tuple(INTERP),
          tooltip="How new pixel values are computed between source pixels (Ch.2 interpolation)"),
    Param("border", "Border", "choice", "Black", choices=tuple(BORDERS),
          tooltip="What fills the area that comes from outside the source image"),
)


def warp(img: np.ndarray, M: np.ndarray, size: tuple[int, int], interpolation: str, border: str) -> np.ndarray:
    """cv2.warpAffine with the shared interpolation and border settings."""
    mode_name, value = BORDERS[border]
    if size[0] * size[1] > MAX_OUTPUT_PIXELS:
        raise ValueError(f"The result would be {size[0]}×{size[1]} pixels; reduce the scale.")
    return cv2.warpAffine(img, M, size, flags=INTERP[interpolation], borderMode=getattr(cv2, mode_name),
                          borderValue=(value, value, value))


def fit_matrix(M: np.ndarray, w: int, h: int) -> tuple[np.ndarray, tuple[int, int]]:
    """Shift M so the transformed image starts at (0, 0); return it with the bounding-box size.

    1. Transform the 4 image corners with M.
    2. Move M by the bounding box's top-left corner.
    3. The output size is the bounding box, so nothing is cropped.
    """
    corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], dtype=np.float64) @ M.T
    x0, y0 = corners.min(axis=0)
    x1, y1 = corners.max(axis=0)
    shifted = M.astype(np.float64).copy()
    shifted[:, 2] -= (x0, y0)
    return shifted, (int(math.ceil(x1 - x0 - 1e-9)), int(math.ceil(y1 - y0 - 1e-9)))


def _shared_code(p: dict) -> str:
    mode_name, value = BORDERS[p["border"]]
    return (f"flags=cv2.{INTERP_NAME[p['interpolation']]}, borderMode=cv2.{mode_name}, "
            f"borderValue=({value}, {value}, {value})")


_FIT_CODE = ("corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], dtype=np.float64) @ M.T\n"
             "x0, y0 = corners.min(axis=0)\n"
             "x1, y1 = corners.max(axis=0)\n"
             "M[:, 2] -= (x0, y0)  # move the bounding box to (0, 0): nothing is cropped\n"
             "size = (int(np.ceil(x1 - x0 - 1e-9)), int(np.ceil(y1 - y0 - 1e-9)))\n")


def _matrix_info(M: np.ndarray, size: tuple[int, int]) -> dict:
    return {"M (2×3)": M, "Homogeneous (3×3)": np.vstack([M, [0, 0, 1]]), "Output size": f"{size[0]}×{size[1]}"}


# ----- rotation ---------------------------------------------------------------
def rotation_matrix(img: np.ndarray, angle: float, expand: bool) -> tuple[np.ndarray, tuple[int, int]]:
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return fit_matrix(M, w, h) if expand else (M, (w, h))


def rotate(img: np.ndarray, angle: float = 30.0, expand: bool = True, interpolation: str = "Bilinear",
           border: str = "Black") -> np.ndarray:
    """Rotate around the image center; positive angles turn counter-clockwise."""
    M, size = rotation_matrix(img, angle, expand)
    return warp(img, M, size, interpolation, border)


def _rotate_code(p: dict) -> str:
    code = ("h, w = img.shape[:2]\n"
            f"M = cv2.getRotationMatrix2D((w / 2, h / 2), {p['angle']}, 1.0)  # positive = counter-clockwise\n")
    code += _FIT_CODE if p["expand"] else "size = (w, h)  # same canvas: the corners are cropped\n"
    return code + f"result = cv2.warpAffine(img, M, size, {_shared_code(p)})"


register(Operation(
    id="affine.rotate", name="Rotation", section="B", chapter=CHAPTER,
    formula=r"$x' = x\cos\theta + y\sin\theta + t_x,\quad y' = -x\sin\theta + y\cos\theta + t_y$",
    summary=("Rotates around the image center by θ degrees; positive θ turns counter-clockwise. "
             "With Expand canvas the output grows to the rotated bounding box; without it the canvas keeps "
             "its size and the corners are cropped, as on the slide."),
    params=(Param("angle", "Angle θ (°)", "float", 30.0, -180.0, 180.0, 0.5, widget="slider",
                  tooltip="Rotation angle in degrees; positive = counter-clockwise"),
            Param("expand", "Expand canvas (no cropping)", "bool", True,
                  tooltip="Grow the output to fit the rotated image instead of cropping the corners")) + SHARED,
    fn=rotate, code=_rotate_code, short=lambda p: f"Rotation {p['angle']:g}°", info=lambda img, p: _matrix_info(*rotation_matrix(img, p["angle"], p["expand"])),
    tooltip="Rotate by any angle around the center",
))


# ----- scale ------------------------------------------------------------------
def scale_matrix(img: np.ndarray, sx: float, sy: float, uniform: bool) -> tuple[np.ndarray, tuple[int, int]]:
    h, w = img.shape[:2]
    sy = sx if uniform else sy
    M = np.array([[sx, 0, 0], [0, sy, 0]], dtype=np.float64)
    return M, (max(1, round(w * sx)), max(1, round(h * sy)))


def scale(img: np.ndarray, sx: float = 1.5, sy: float = 1.5, uniform: bool = True,
          interpolation: str = "Bilinear", border: str = "Black") -> np.ndarray:
    M, size = scale_matrix(img, sx, sy, uniform)
    return warp(img, M, size, interpolation, border)


def _scale_code(p: dict) -> str:
    sy = p["sx"] if p["uniform"] else p["sy"]
    return ("h, w = img.shape[:2]\n"
            f"sx, sy = {p['sx']}, {sy}\n"
            "M = np.array([[sx, 0, 0], [0, sy, 0]], dtype=np.float64)\n"
            "size = (max(1, round(w * sx)), max(1, round(h * sy)))\n"
            f"result = cv2.warpAffine(img, M, size, {_shared_code(p)})")


register(Operation(
    id="affine.scale", name="Scale", section="B", chapter=CHAPTER,
    formula=r"$x' = s_x\,x,\quad y' = s_y\,y$",
    summary=("Multiplies coordinates by sx and sy. The output size is (w·sx, h·sy), as on the slide. "
             "Enlarging needs interpolation to invent the missing pixels; compare Nearest and Bicubic."),
    params=(Param("sx", "Scale X (sx)", "float", 1.5, 0.1, 5.0, 0.01, widget="slider", scale="log",
                  tooltip="Horizontal scale factor; with Uniform on it is used for both axes"),
            Param("sy", "Scale Y (sy)", "float", 1.5, 0.1, 5.0, 0.01, widget="slider", scale="log",
                  tooltip="Vertical scale factor", active_when=("uniform", (False,))),
            Param("uniform", "Uniform (sy = sx)", "bool", True, tooltip="Lock both axes to the same factor"),
            ) + SHARED,
    fn=scale, code=_scale_code, effective=lambda p: {**p, "sy": p["sx"]} if p["uniform"] else p,
    short=lambda p: f"Scale ×{p['sx']:g}" if p["uniform"] else f"Scale ×{p['sx']:g}/{p['sy']:g}",
    info=lambda img, p: _matrix_info(*scale_matrix(img, p["sx"], p["sy"], p["uniform"])),
    tooltip="Resize with uniform or separate X/Y factors",
))


# ----- translation ------------------------------------------------------------
def translate(img: np.ndarray, dx: int = 50, dy: int = 30, interpolation: str = "Bilinear",
              border: str = "Black") -> np.ndarray:
    """Shift by (dx, dy) on the same canvas: content moves out and the border shows."""
    h, w = img.shape[:2]
    M = np.array([[1, 0, dx], [0, 1, dy]], dtype=np.float64)
    return warp(img, M, (w, h), interpolation, border)


def _translate_code(p: dict) -> str:
    return ("h, w = img.shape[:2]\n"
            f"M = np.array([[1, 0, {p['dx']}], [0, 1, {p['dy']}]], dtype=np.float64)\n"
            f"result = cv2.warpAffine(img, M, (w, h), {_shared_code(p)})")


def _translate_info(img: np.ndarray, p: dict) -> dict:
    h, w = img.shape[:2]
    return _matrix_info(np.array([[1, 0, p["dx"]], [0, 1, p["dy"]]], dtype=np.float64), (w, h))


register(Operation(
    id="affine.translate", name="Translate", section="B", chapter=CHAPTER,
    formula=r"$x' = x + d_x,\quad y' = y + d_y$",
    summary=("Moves every pixel by (dx, dy). The canvas keeps its size, so content leaves on one side "
             "and the border fills the other, like on the slide."),
    params=(Param("dx", "dx (pixels)", "int", 50, -20000, 20000, 1, bound="width",
                  tooltip="Horizontal shift; positive moves right"),
            Param("dy", "dy (pixels)", "int", 30, -20000, 20000, 1, bound="height",
                  tooltip="Vertical shift; positive moves down")) + SHARED,
    fn=translate, code=_translate_code, info=_translate_info,
    tooltip="Shift the image by (dx, dy)",
))


# ----- shear ------------------------------------------------------------------
def shear_matrix(img: np.ndarray, mode: str, shx: float, shy: float) -> tuple[np.ndarray, tuple[int, int]]:
    h, w = img.shape[:2]
    shx = 0.0 if mode == "Y" else shx
    shy = 0.0 if mode == "X" else shy
    return fit_matrix(np.array([[1, shx, 0], [shy, 1, 0]], dtype=np.float64), w, h)


def shear(img: np.ndarray, mode: str = "X", shx: float = 0.3, shy: float = 0.3, interpolation: str = "Bilinear",
          border: str = "Black") -> np.ndarray:
    """Shear along X, Y or both; the canvas grows so negative shear is not cropped."""
    M, size = shear_matrix(img, mode, shx, shy)
    return warp(img, M, size, interpolation, border)


def _shear_code(p: dict) -> str:
    shx = 0.0 if p["mode"] == "Y" else p["shx"]
    shy = 0.0 if p["mode"] == "X" else p["shy"]
    return ("h, w = img.shape[:2]\n"
            f"M = np.array([[1, {shx}, 0], [{shy}, 1, 0]], dtype=np.float64)\n"
            + _FIT_CODE + f"result = cv2.warpAffine(img, M, size, {_shared_code(p)})")


register(Operation(
    id="affine.shear", name="Shear", section="B", chapter=CHAPTER,
    formula=r"$x' = x + sh_x\,y,\quad y' = sh_y\,x + y$",
    summary=("Slants the image: X shear shifts each row in proportion to y, Y shear shifts each column "
             "in proportion to x. The canvas grows to the sheared bounding box, which also handles "
             "negative shear (a fixed output size would crop it)."),
    params=(Param("mode", "Mode", "choice", "X", choices=("X", "Y", "Both"),
                  tooltip="Shear along X only, Y only, or both"),
            Param("shx", "shx", "float", 0.3, -1.0, 1.0, 0.01, widget="slider",
                  tooltip="Horizontal shear factor", active_when=("mode", ("X", "Both"))),
            Param("shy", "shy", "float", 0.3, -1.0, 1.0, 0.01, widget="slider",
                  tooltip="Vertical shear factor", active_when=("mode", ("Y", "Both")))) + SHARED,
    fn=shear, code=_shear_code,
    info=lambda img, p: _matrix_info(*shear_matrix(img, p["mode"], p["shx"], p["shy"])),
    tooltip="Shear along X, Y or both",
))
