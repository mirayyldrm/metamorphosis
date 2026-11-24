"""C · Intensity transformations (Ch.3): point operations s = T(r).

A point operation's output depends only on the pixel's own value, so each one
is computed once as a 256-entry lookup table (LUT) and applied with cv2.LUT.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.registry import Operation, Param, register

CHAPTER = "Ch.3 · Intensity transformations"


# ----- negative ---------------------------------------------------------------
def negative(img: np.ndarray) -> np.ndarray:
    """s = L − 1 − r with L = 256 levels."""
    return 255 - img


register(Operation(
    id="intensity.negative", name="Negative", section="C", chapter=CHAPTER,
    formula=r"$s = L - 1 - r$",
    summary="Reverses the intensity scale (L = 256 levels): black becomes white and dark details in "
            "bright regions become easier to see. Applying it twice gives the original back.",
    params=(), fn=negative, instant=True,
    curve=lambda img, p: (np.arange(256), 255 - np.arange(256)),
    code=lambda p: "result = 255 - img  # s = L - 1 - r",
    tooltip="Invert intensities: s = 255 − r",
))


# ----- gamma ------------------------------------------------------------------
def gamma_lut(gamma: float, c: float = 1.0) -> np.ndarray:
    """256-entry lookup table for s = c · r^γ with r normalized to [0, 1]."""
    r = np.arange(256, dtype=np.float64) / 255.0
    s = c * np.power(r, gamma)
    return np.clip(np.round(s * 255.0), 0, 255).astype(np.uint8)


def gamma_correct(img: np.ndarray, gamma: float = 1.0) -> np.ndarray:
    """Apply the power law to every pixel through a LUT (works for gray and color)."""
    return cv2.LUT(img, gamma_lut(gamma))


def _gamma_code(p: dict) -> str:
    return (
        "r = np.arange(256) / 255.0\n"
        f"lut = np.clip(np.round(255 * r ** {p['gamma']:.2f}), 0, 255).astype(np.uint8)\n"
        "result = cv2.LUT(img, lut)"
    )


register(Operation(
    id="intensity.gamma", name="Gamma Correction", section="C", chapter=CHAPTER,
    formula=r"$s = c\,r^{\gamma}$",
    summary=("Power-law transform with r normalized to [0, 1] and c = 1. "
             "γ < 1 brightens dark tones; γ > 1 darkens them. "
             "Computed once as a 256-entry lookup table, then applied with cv2.LUT."),
    params=(
        Param("gamma", "γ (gamma)", "float", 1.0, 0.10, 5.00, 0.01, widget="slider", scale="log",
              tooltip="γ < 1 brightens, γ > 1 darkens, γ = 1 leaves the image unchanged"),
    ),
    fn=gamma_correct, short=lambda p: f"Gamma {p['gamma']:g}",
    curve=lambda img, p: (np.arange(256), gamma_lut(p["gamma"])),
    code=_gamma_code,
    tooltip="Power-law (gamma) correction with a γ slider",
))


# ----- contrast stretching (SPEC §9 · 1, explained line by line in the study notes) ----
def stretch_value(r: float, r1: float, s1: float, r2: float, s2: float) -> float:
    """T(r) for one intensity r: the slide's three linear pieces through (r1, s1) and (r2, s2)."""
    if r < r1:
        return s1 / r1 * r
    if r <= r2:
        if r2 == r1:
            return s1
        return (s2 - s1) / (r2 - r1) * (r - r1) + s1
    return (255 - s2) / (255 - r2) * (r - r2) + s2


def contrast_stretch(img: np.ndarray, r1: float, s1: float, r2: float, s2: float) -> np.ndarray:
    """Piecewise-linear contrast stretching (slide formula) applied through a LUT.

    r < r1:        s = (s1 / r1) · r
    r1 ≤ r ≤ r2:   s = (s2 − s1) / (r2 − r1) · (r − r1) + s1
    r > r2:        s = (255 − s2) / (255 − r2) · (r − r2) + s2
    """
    if r1 > r2:
        r1, s1, r2, s2 = r2, s2, r1, s1
    lut = np.array([stretch_value(r, r1, s1, r2, s2) for r in range(256)])
    lut = np.clip(np.round(lut), 0, 255).astype(np.uint8)
    return cv2.LUT(img, lut)


PRESETS = ("Auto (min–max)", "Percentile 2–98 %", "Threshold at mean", "Manual")
COLOR_MODES = ("Luminance (Lab L)", "Per channel")


def preset_points(channel: np.ndarray, preset: str, manual: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """(r1, s1, r2, s2) for a preset, measured on one channel."""
    if preset == "Auto (min–max)":
        return int(channel.min()), 0, int(channel.max()), 255
    if preset == "Percentile 2–98 %":
        lo, hi = np.percentile(channel, (2, 98))
        return int(round(lo)), 0, int(round(hi)), 255
    if preset == "Threshold at mean":
        m = int(round(float(channel.mean())))
        return m, 0, m, 255
    return manual


def _stretch_channel(ch: np.ndarray, preset: str, manual: tuple[int, int, int, int]) -> tuple[np.ndarray, tuple]:
    r1, s1, r2, s2 = preset_points(ch, preset, manual)
    if r1 == r2 and preset in ("Auto (min–max)", "Percentile 2–98 %"):
        return ch.copy(), (r1, s1, r2, s2)  # flat channel: nothing to stretch
    return contrast_stretch(ch, r1, s1, r2, s2), (r1, s1, r2, s2)


def contrast_stretching(img: np.ndarray, preset: str = PRESETS[0], r1: int = 70, s1: int = 0, r2: int = 180,
                        s2: int = 255, color_mode: str = COLOR_MODES[0]) -> np.ndarray:
    manual = (r1, s1, r2, s2)
    if img.ndim == 2:
        return _stretch_channel(img, preset, manual)[0]
    if color_mode == COLOR_MODES[0]:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = _stretch_channel(lab[:, :, 0], preset, manual)[0]
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    return cv2.merge([_stretch_channel(c, preset, manual)[0] for c in cv2.split(img)])


def _stretch_info(img: np.ndarray, p: dict) -> dict:
    manual = (p["r1"], p["s1"], p["r2"], p["s2"])
    if img.ndim == 2:
        channels = {"gray": img}
    elif p["color_mode"] == COLOR_MODES[0]:
        channels = {"L": cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[:, :, 0]}
    else:
        channels = dict(zip("BGR", cv2.split(img)))
    pts = {name: _stretch_channel(ch, p["preset"], manual)[1] for name, ch in channels.items()}
    if len(pts) == 1:  # one curve: report the points it used, so the r1…s2 boxes can show them
        info: dict = dict(zip(("r1", "s1", "r2", "s2"), next(iter(pts.values()))))
    else:
        info = {f"(r1, s1, r2, s2) {name}": str(v) for name, v in pts.items()}
    info["_points"] = pts
    return info


_STRETCH_FN = (
    "def T(r, r1, s1, r2, s2):  # the slide's three linear pieces\n"
    "    if r < r1:\n"
    "        return s1 / r1 * r\n"
    "    if r <= r2:\n"
    "        return s1 if r2 == r1 else (s2 - s1) / (r2 - r1) * (r - r1) + s1\n"
    "    return (255 - s2) / (255 - r2) * (r - r2) + s2\n\n"
    "def stretch(ch, r1, s1, r2, s2):\n"
    "    lut = np.array([T(r, r1, s1, r2, s2) for r in range(256)])\n"
    "    return cv2.LUT(ch, np.clip(np.round(lut), 0, 255).astype(np.uint8))\n\n"
)


def _stretch_code(p: dict) -> str:
    pts = p.get("_points") or {"L": (p["r1"], p["s1"], p["r2"], p["s2"])}
    code = _STRETCH_FN + f"# preset: {p['preset']}\n"
    if "gray" in pts:
        return code + f"result = stretch(img, *{pts['gray']})"
    if "L" in pts:
        return code + ("lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)  # stretch only L: the hue is kept\n"
                       f"lab[:, :, 0] = stretch(lab[:, :, 0], *{pts['L']})\n"
                       "result = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)")
    return code + ("b, g, r = cv2.split(img)\n"
                   f"result = cv2.merge([stretch(b, *{pts['B']}), stretch(g, *{pts['G']}), stretch(r, *{pts['R']})])")


def _stretch_curve(img: np.ndarray, p: dict) -> dict[str, np.ndarray]:
    pts = _stretch_info(img, p)["_points"]
    return {("" if name in ("gray", "L") else name): np.array([stretch_value(r, *_ordered(*v)) for r in range(256)])
            for name, v in pts.items()}


def _ordered(r1, s1, r2, s2):
    return (r2, s2, r1, s1) if r1 > r2 else (r1, s1, r2, s2)


def _stretch_handles(img: np.ndarray, p: dict) -> list[tuple[float, float]]:
    r1, s1, r2, s2 = next(iter(_stretch_info(img, p)["_points"].values()))
    return [(r1, s1), (r2, s2)]


def _stretch_drag(img: np.ndarray, p: dict, index: int, r: int, s: int) -> dict:
    """Dragging a point switches to Manual, starting from the points the preset computed."""
    (r1, s1), (r2, s2) = _stretch_handles(img, p)
    if index == 0:
        r1, s1 = r, s
    else:
        r2, s2 = r, s
    return {"preset": "Manual", "r1": r1, "s1": s1, "r2": r2, "s2": s2}


_MANUAL = ("preset", ("Manual",))
register(Operation(
    id="intensity.stretch", name="Contrast Stretching", section="C", chapter=CHAPTER,
    formula=r"$s = \frac{s_2 - s_1}{r_2 - r_1}\,(r - r_1) + s_1 \quad (r_1 \leq r \leq r_2)$",
    summary=("Piecewise-linear T(r) through (r1, s1) and (r2, s2): below r1 the line goes from (0, 0), above r2 "
             "it goes to (255, 255). Auto maps [min, max] to [0, 255]; Percentile ignores 2 % outliers at each end; "
             "Threshold at mean is the slide's special case r1 = r2 = mean, s1 = 0, s2 = 255."),
    params=(
        Param("preset", "Preset", "choice", PRESETS[0], choices=PRESETS,
              tooltip="How the two control points are chosen; Manual uses the sliders below"),
        Param("r1", "r1", "int", 70, 0, 255, 1, active_when=_MANUAL, found=True,
              tooltip="Input level of the first point (presets show the value they computed)"),
        Param("s1", "s1", "int", 0, 0, 255, 1, active_when=_MANUAL, found=True,
              tooltip="Output level of the first point (presets show the value they computed)"),
        Param("r2", "r2", "int", 180, 0, 255, 1, active_when=_MANUAL, found=True,
              tooltip="Input level of the second point (presets show the value they computed)"),
        Param("s2", "s2", "int", 255, 0, 255, 1, active_when=_MANUAL, found=True,
              tooltip="Output level of the second point (presets show the value they computed)"),
        Param("color_mode", "Color images", "choice", COLOR_MODES[0], choices=COLOR_MODES,
              tooltip="Luminance keeps the hue (stretches Lab L only); Per channel stretches B, G, R separately"),
    ),
    fn=contrast_stretching, code=_stretch_code, info=_stretch_info,
    curve=_stretch_curve, handles=_stretch_handles, drag=_stretch_drag,
    tooltip="Piecewise-linear contrast stretching with presets",
))
