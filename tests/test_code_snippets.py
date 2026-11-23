"""The Theory dock's "Show code" snippets must be truthful and slide-compatible.

Every snippet is executed on a color image and must reproduce the app's own
result exactly. It may only use cv2 names that also exist in OpenCV 4.x (the
version the slides use), even though the app runs on OpenCV 5.x. Add a name to
OPENCV4_FUNCTIONS only after checking that it exists in 4.x.
"""

from __future__ import annotations

import re

import cv2
import numpy as np
import pytest

from app.docks.theory import snippet
from core import registry as R
from core.samples import load_sample

# Functions and submodules available in OpenCV 4.x (main + contrib) that snippets may call.
OPENCV4_FUNCTIONS = {
    "cvtColor", "flip", "rotate", "LUT", "getRotationMatrix2D", "warpAffine", "resize", "transform",
    "blur", "GaussianBlur", "medianBlur", "filter2D", "Laplacian", "Sobel", "Scharr", "convertScaleAbs",
    "getGaussianKernel", "equalizeHist", "calcHist", "normalize", "threshold", "adaptiveThreshold",
    "erode", "dilate", "morphologyEx", "getStructuringElement", "absdiff", "add", "subtract",
    "addWeighted", "multiply", "divide", "bitwise_not", "bitwise_and", "bitwise_or", "bitwise_xor",
    "split", "merge", "magnitude", "cartToPolar", "minMaxLoc", "meanStdDev", "floodFill",
    "connectedComponents", "connectedComponentsWithStats", "findContours", "drawContours", "convexHull",
    "distanceTransform", "watershed", "Canny", "HoughLinesP", "HoughCircles", "kmeans", "applyColorMap",
    "inRange", "ximgproc", "copyMakeBorder", "countNonZero", "putText", "rectangle", "circle", "line",
    "contourArea", "boundingRect", "polylines", "fillPoly", "getTextSize", "setRNGSeed", "HoughLines",
    "pyrMeanShiftFiltering", "Canny", "bilateralFilter", "cvtColor", "addWeighted", "absdiff",
}
# Constant families that exist in 4.x (COLOR_BGR2GRAY, ROTATE_180, INTER_LINEAR, ...).
OPENCV4_CONSTANT = re.compile(r"^(COLOR|ROTATE|INTER|BORDER|THRESH|MORPH|NORM|CV|IMREAD|IMWRITE|COLORMAP|"
                              r"ADAPTIVE|CC|RETR|CHAIN|DIST|HOUGH|KMEANS|TERM|FILLED|LINE|FLOODFILL|FONT)_")

OPS = [op for op in R.all_ops() if op.code is not None]


def cv2_names(code: str) -> set[str]:
    return set(re.findall(r"\bcv2\.([A-Za-z_][A-Za-z0-9_]*)", code))


@pytest.mark.parametrize("op", OPS, ids=lambda op: op.id)
def test_snippet_uses_only_opencv4_api(op):
    code = op.code(op.defaults())
    bad = {n for n in cv2_names(code) if n not in OPENCV4_FUNCTIONS and not OPENCV4_CONSTANT.match(n)}
    assert not bad, f"{op.id} uses cv2 names not checked against OpenCV 4.x: {sorted(bad)}"


def variants(op) -> list[dict]:
    """Defaults, then each choice value and each flipped bool, one at a time (covers every mode)."""
    base = op.defaults()
    for p in op.params:  # a non-default float, so the parameter really matters
        if p.kind == "float" and p.max is not None:
            base[p.key] = p.coerce((p.default + p.max) / 2)
    out = [base]
    for p in op.params:
        if p.kind == "choice":
            out += [{**base, p.key: c} for c in p.choices if c != base[p.key]]
        elif p.kind == "bool":
            out.append({**base, p.key: not base[p.key]})
    return out


CASES = [(op, v) for op in OPS for v in variants(op)]


@pytest.mark.parametrize("op, params", CASES, ids=[f"{op.id}-{i}" for i, (op, _) in enumerate(CASES)])
def test_snippet_reproduces_the_app_result(op, params):
    img = load_sample("holes" if op.input_kind == "binary" else "low_contrast")
    res = R.run(op, img, params)
    src = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if op.input_kind != "any" and img.ndim == 3 else img
    scope = {"cv2": cv2, "np": np, "img": src.copy()}
    exec(snippet(op, res.params, res.info), scope)  # noqa: S102 — our own snippet, run in a test
    assert "result" in scope, f"{op.id}: the snippet must assign `result`"
    assert np.array_equal(scope["result"], res.image), f"{op.id} {params}: snippet output differs from the app"


def test_gray_input_ops_say_so_in_the_snippet():
    op = R.get("filters.sobel")
    assert snippet(op, op.defaults()).startswith("# img is a grayscale image")
