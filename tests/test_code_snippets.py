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
    "inRange", "ximgproc",
}
# Constant families that exist in 4.x (COLOR_BGR2GRAY, ROTATE_180, INTER_LINEAR, ...).
OPENCV4_CONSTANT = re.compile(r"^(COLOR|ROTATE|INTER|BORDER|THRESH|MORPH|NORM|CV|IMREAD|IMWRITE|COLORMAP|"
                              r"ADAPTIVE|CC|RETR|CHAIN|DIST|HOUGH|KMEANS|TERM|FILLED|LINE|FLOODFILL)_")

OPS = [op for op in R.all_ops() if op.code is not None]


def cv2_names(code: str) -> set[str]:
    return set(re.findall(r"\bcv2\.([A-Za-z_][A-Za-z0-9_]*)", code))


@pytest.mark.parametrize("op", OPS, ids=lambda op: op.id)
def test_snippet_uses_only_opencv4_api(op):
    code = op.code(op.defaults())
    bad = {n for n in cv2_names(code) if n not in OPENCV4_FUNCTIONS and not OPENCV4_CONSTANT.match(n)}
    assert not bad, f"{op.id} uses cv2 names not checked against OpenCV 4.x: {sorted(bad)}"


@pytest.mark.parametrize("op", OPS, ids=lambda op: op.id)
def test_snippet_reproduces_the_app_result(op):
    img = load_sample("low_contrast")
    params = op.defaults()
    for p in op.params:  # use a non-default value where possible, so parameters really matter
        if p.kind == "float" and p.max is not None:
            params[p.key] = p.coerce((p.default + p.max) / 2)
    scope = {"cv2": cv2, "np": np, "img": img.copy()}
    exec(op.code(params), scope)  # noqa: S102 — our own snippet, run in a test
    assert "result" in scope, f"{op.id}: the snippet must assign `result`"
    expected = R.run(op, img, params).image
    assert np.array_equal(scope["result"], expected), f"{op.id}: snippet output differs from the app"
