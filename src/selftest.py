"""Headless self-test, used to verify the frozen exe: `DIP_Midterm --selftest report.txt`.

Runs every registered operation on generated images, checks the OpenCV contrib
module, unicode-path I/O, mathtext rendering and the Qt main window
(offscreen). Writes a plain-text report and returns 0 (all passed) or 1.
"""

from __future__ import annotations

import os
import platform
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Callable

import numpy as np


class Report:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.failures = 0

    def check(self, name: str, fn: Callable[[], str | None]) -> None:
        t0 = time.perf_counter()
        try:
            detail = fn() or ""
        except Exception:  # the report must record every failure, whatever it is
            self.failures += 1
            tb = traceback.format_exc().rstrip().replace("\n", "\n      ")
            self.lines.append(f"FAIL  {name}\n      {tb}")
            return
        ms = (time.perf_counter() - t0) * 1000
        self.lines.append(f"PASS  {name}  ({ms:.0f} ms){'  ' + detail if detail else ''}")


def _test_images() -> dict[str, np.ndarray]:
    from core.samples import load_sample
    return {
        "color 640x480": load_sample("low_contrast"),
        "gray 640x480": load_sample("discs"),
        "gray 1x1": np.zeros((1, 1), np.uint8),
        "color 3x3": np.full((3, 3, 3), 200, np.uint8),
        "uniform gray": np.full((32, 48), 128, np.uint8),
    }


def _check_ximgproc() -> str:
    import cv2
    img = np.zeros((40, 40), np.uint8)
    img[10:30, 8:32] = 255
    thin = cv2.ximgproc.thinning(img)
    assert thin.shape == img.shape and thin.dtype == np.uint8
    return f"cv2 {cv2.__version__}"


def _check_io() -> str:
    from core.io import read_image, write_image
    img = np.random.default_rng(0).integers(0, 256, (20, 30, 3), dtype=np.uint8)
    with tempfile.TemporaryDirectory() as tmp:
        path = write_image(Path(tmp) / "görüntü_şğü.png", img)
        back, _ = read_image(path)
    assert np.array_equal(back, img)
    return "unicode path round-trip"


def _check_samples() -> str:
    from core.samples import SAMPLES
    for s in SAMPLES:
        img = s.make()
        assert img.dtype == np.uint8 and img.ndim in (2, 3), s.key
    return f"{len(SAMPLES)} samples"


def _op_check(op, images: dict[str, np.ndarray]) -> Callable[[], str]:
    from core import registry as R

    def run() -> str:
        for label, img in images.items():
            res = R.run(op, img)
            out = res.image
            assert out.dtype == np.uint8, f"{label}: dtype {out.dtype}"
            assert out.ndim in (2, 3) and out.size > 0, f"{label}: shape {out.shape}"
        return f"{len(images)} images"
    return run


def _check_mathtext() -> str:
    import io

    from matplotlib.mathtext import math_to_image

    from core import registry as R
    formulas = {f for op in R.all_ops() for f in op.all_formulas()}
    for tex in formulas:
        buf = io.BytesIO()
        math_to_image(tex, buf, dpi=100, format="png")
        assert buf.getbuffer().nbytes > 100, tex
    return f"{len(formulas)} formulas"


def _check_snippets() -> str:
    """Every op's code must be available: Lab ops print their real source via inspect.getsource,
    which in the frozen exe needs the ops/*.py files shipped as data."""
    from core import registry as R
    for op in R.all_ops():
        if op.code is not None:
            assert len(op.code(op.defaults())) > 10, op.id
    return f"{sum(op.code is not None for op in R.all_ops())} snippets"


def _check_gui() -> str:
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    from app.main_window import MainWindow
    from core import registry as R
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        settings = QSettings(str(Path(tmp) / "selftest.ini"), QSettings.Format.IniFormat)
        win = MainWindow(settings)
        win.resize(1280, 800)
        win.show()
        win.load_sample("tiling")
        win.apply_instant(R.get("basics.flip_v"))
        win.preview(R.get("intensity.gamma"), {"gamma": 0.5})
        win.apply(R.get("intensity.gamma"), {"gamma": 0.5})
        win.runner.heavy_pixels = 0                      # exercise the worker thread too
        win.preview(R.get("filters.median"), {"k": 5})
        win.runner.wait()
        for _ in range(5):
            app.processEvents()
        assert win._preview is not None, "worker thread result did not arrive"
        win.set_theme("light")
        app.processEvents()
        shot = win.grab()
        assert not shot.isNull() and shot.width() > 0
        win.close()
        settings.sync()
    return f"Qt platform '{app.platformName()}', worker thread OK"


def run_selftest(report_path: str | os.PathLike) -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    rep = Report()
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    rep.check("imports", _versions)
    from core import registry as R
    from ops import load_all
    load_all()
    rep.check("cv2.ximgproc (opencv-contrib)", _check_ximgproc)
    rep.check("image I/O", _check_io)
    rep.check("sample images", _check_samples)
    images = _test_images()
    for op in R.all_ops():
        rep.check(f"op {op.id}", _op_check(op, images))
    rep.check("mathtext formulas", _check_mathtext)
    rep.check("Show code snippets (op sources bundled)", _check_snippets)
    rep.check("Qt main window (offscreen)", _check_gui)

    total = len(rep.lines)
    status = "ALL PASSED" if rep.failures == 0 else f"{rep.failures} FAILED"
    header = [
        "Metamorphosis — COMP 4360 Image Lab · self-test",
        f"started   {started}",
        f"python    {sys.version.split()[0]} ({platform.machine()}) on {platform.platform()}",
        f"frozen    {bool(getattr(sys, 'frozen', False))}",
        f"result    {status} ({total - rep.failures}/{total} checks)",
        "",
    ]
    Path(report_path).write_text("\n".join(header + rep.lines) + "\n", encoding="utf-8")
    return 0 if rep.failures == 0 else 1


def _versions() -> str:
    import cv2
    import matplotlib
    import PySide6
    return f"numpy {np.__version__} · cv2 {cv2.__version__} · matplotlib {matplotlib.__version__} · PySide6 {PySide6.__version__}"
