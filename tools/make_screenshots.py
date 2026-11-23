"""Render the checkpoint screenshots offscreen.

    .venv/bin/python tools/make_screenshots.py [out_dir]

Default output: tests/artifacts/screens/. Used at checkpoints so Miray can
review layout and theme without running the app.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPointF, QRect, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import theme  # noqa: E402
from app.icon import draw_icon  # noqa: E402
from app.image_view import to_qimage  # noqa: E402
from app.main_window import MainWindow  # noqa: E402
from core import registry as R  # noqa: E402
from core.samples import SAMPLES  # noqa: E402
from ops import load_all  # noqa: E402

_tmp = tempfile.TemporaryDirectory()


def make_window(theme_key: str, size: tuple[int, int]) -> MainWindow:
    settings = QSettings(str(Path(_tmp.name) / f"{theme_key}.ini"), QSettings.Format.IniFormat)
    settings.setValue("theme", theme_key)
    win = MainWindow(settings)
    win.resize(*size)
    win.show()
    QApplication.processEvents()
    return win


def settle(win: MainWindow) -> None:
    for _ in range(3):
        QApplication.processEvents()
    win.fit()
    QApplication.processEvents()


def gamma_state(win: MainWindow) -> None:
    win.load_sample("low_contrast")
    op = R.get("intensity.gamma")
    win.op_panel.select_op(op)
    win.op_panel.set_params({"gamma": 0.5})
    win.preview(op, win.op_panel.params())
    settle(win)


def compose(parts: list[tuple[QImage, str]], bg: str, fg: str, cols: int, pad: int = 24) -> QImage:
    """Grid of images with captions underneath."""
    w = max(p.width() for p, _ in parts)
    h = max(p.height() for p, _ in parts)
    rows = (len(parts) + cols - 1) // cols
    cap = 26
    out = QImage(pad + cols * (w + pad), pad + rows * (h + cap + pad), QImage.Format.Format_RGB32)
    out.fill(QColor(bg))
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    f = QFont(QApplication.font())
    f.setPixelSize(14)
    p.setFont(f)
    p.setPen(QColor(fg))
    for i, (img, caption) in enumerate(parts):
        r, c = divmod(i, cols)
        x, y = pad + c * (w + pad), pad + r * (h + cap + pad)
        p.drawImage(x + (w - img.width()) // 2, y + (h - img.height()) // 2, img)
        p.drawText(QRect(x, y + h + 4, w, cap), Qt.AlignmentFlag.AlignHCenter, caption)
    p.end()
    return out


def icon_sheet() -> QImage:
    """The app icon at 256/64/32/16 px on both theme backgrounds."""
    parts = []
    for bg, name in ((theme.DARK.bg, "dark"), (theme.LIGHT.bg, "light")):
        tile = QImage(560, 300, QImage.Format.Format_RGB32)
        tile.fill(QColor(bg))
        p = QPainter(tile)
        x = 20
        for s in (256, 64, 32, 16):
            p.drawImage(x, (300 - s) // 2, draw_icon(s))
            x += s + 40
        p.end()
        parts.append((tile, f"{name} background · 256/64/32/16 px"))
    return compose(parts, theme.DARK.panel, theme.DARK.text, cols=2)


def samples_sheet() -> QImage:
    parts = []
    for s in SAMPLES:
        q = to_qimage(s.make()).scaled(400, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
        parts.append((q, s.title))
    return compose(parts, theme.DARK.panel, theme.DARK.text, cols=4)


def scene(win: MainWindow, sample: str, steps: list[tuple[str, dict]], tab: str = "Theory") -> None:
    """Load a sample, apply all but the last step, then preview the last one with its params."""
    win.load_sample(sample)
    *applied, (last_id, last_params) = steps
    for op_id, params in applied:
        op = R.get(op_id)
        if op.instant:
            win.apply_instant(op)
        else:
            win.apply(op, {**op.defaults(), **params})
    op = R.get(last_id)
    win.op_panel.select_op(op)
    if op.instant:
        win.apply_instant(op)
    else:
        win.op_panel.set_params({**op.defaults(), **last_params})
        win.preview(op, win.op_panel.params())
    win.lesson_tabs.setCurrentIndex(0 if tab == "Theory" else 1)
    settle(win)


PHASE1 = [
    ("p1_01_contrast_stretch.png", "dark", "low_contrast", [("intensity.stretch", {})], "Theory"),
    ("p1_02_threshold_otsu.png", "dark", "text", [("morph.threshold", {"method": "Otsu"})], "Theory"),
    ("p1_03_rotation_matrix.png", "dark", "tiling", [("affine.rotate", {"angle": 30.0})], "Theory"),
    ("p1_04_equalization_cdf.png", "dark", "low_contrast", [("histogram.equalize", {})], "Theory"),
    ("p1_05_sobel_direction.png", "dark", "discs",
     [("filters.sobel", {"mode": "Direction (HSV colors)"})], "Theory"),
    ("p1_06_history_morphology.png", "dark", "holes",
     [("morph.open", {"shape": "Ellipse (disk)", "size": 5}), ("morph.close", {"shape": "Rect", "size": 9}),
      ("morph.erode", {"shape": "Cross", "size": 5})], "History"),
    ("p1_07_light_shear.png", "light", "tiling", [("affine.shear", {"mode": "Both", "shx": 0.3, "shy": -0.2})],
     "Theory"),
]


def phase1(out: Path) -> None:
    for name, theme_key, sample, steps, tab in PHASE1:
        win = make_window(theme_key, (1440, 900))
        scene(win, sample, steps, tab)
        win.grab().save(str(out / name))
        win.close()


def phase2(out: Path) -> None:
    """Phase 2 checkpoint scenes (Tier 1 tools and Caravaggio Lab)."""
    def shot(name: str, win: MainWindow) -> None:
        settle_keep(win)
        win.grab().save(str(out / name))
        win.close()

    win = make_window("dark", (1440, 900))
    scene(win, "low_contrast", [("intensity.stretch", {})])
    win.theory._handle_moved(1, 150, 230)            # drag the second point on the curve
    win.op_panel._debounce.timeout.emit()
    shot("p2_01_stretch_drag.png", win)

    for name, sample, steps in (
            ("p2_02_bitplanes_grid.png", "text", [("lab.bitplanes", {"mode": "All 8 planes (grid)"})]),
            ("p2_03_quantization.png", "low_contrast", [("lab.quantize", {"bits": 3})]),
            ("p2_04_laplacian_kernel.png", "text", [("filters.laplacian", {"ksize": "3",
                                                                          "mode": "Sharpened  g = f − c∇²f"})])):
        win = make_window("dark", (1440, 900))
        scene(win, sample, steps)
        shot(name, win)

    win = make_window("dark", (1440, 900))
    scene(win, "discs", [("lab.unsharp", {"amount": 3.0, "k": 9})])
    win.set_view_mode("Split (wipe)")
    win.result_panel.split_slider.setValue(40)
    shot("p2_05_split_wipe_highboost.png", win)

    win = make_window("dark", (1440, 900))
    scene(win, "checker", [("lab.noise", {"kind": "Salt & pepper", "density": 8.0}), ("filters.median", {"k": 3})])
    win.set_view_mode("Difference |O − R|")
    shot("p2_06_difference_after_median.png", win)

    win = make_window("dark", (1440, 900))
    scene(win, "wheel", [("intensity.gamma", {"gamma": 0.6})])
    win.cancel_preview()
    for v in (win.original_panel.view, win.result_panel.view):
        v.set_view(36.0, QPointF(300, 200))
    win.analysis_tabs.setCurrentWidget(win.inspector)
    win._hovered(300, 200)
    win.grab().save(str(out / "p2_07_pixel_grid_inspector.png"))
    win.close()

    win = make_window("dark", (1440, 900))
    win.load_sample("tiling")  # a clean reference: the checkerboard sample already contains noise
    noise = R.get("lab.noise")
    win.apply(noise, {**noise.defaults(), "kind": "Salt & pepper", "density": 10.0})
    dialog = win.shootout_dialog()
    dialog.show()
    QApplication.processEvents()
    dialog.grab().save(str(out / "p2_08_filter_shootout.png"))
    dialog.close()
    win.close()

    win = make_window("light", (1440, 900))
    scene(win, "text", [("morph.threshold", {"method": "Iterative (Ch.5)"})])
    shot("p2_09_light_threshold_found.png", win)

    win = make_window("dark", (1440, 900))
    win.load_sample("low_contrast")
    win.op_panel.select_op(R.get("lab.log"))
    QApplication.processEvents()
    compose([(win.op_panel.grab().toImage(), "Caravaggio Lab with its tagline")], theme.DARK.bg, theme.DARK.text,
            cols=1).save(str(out / "p2_10_tree_tagline.png"))
    win.close()


PHASE3 = [
    ("p3_01_components_count.png", "dark", "holes", [("escher.components", {"min_area": 50})]),
    ("p3_02_hit_or_miss_grid.png", "dark", "holes", [("escher.hitmiss", {})]),
    ("p3_03_skeleton.png", "dark", "holes", [("escher.skeleton", {})]),
    ("p3_04_watershed_count.png", "dark", "discs", [("mondrian.watershed", {})]),
    ("p3_05_region_growing.png", "dark", "low_contrast", [("mondrian.region", {"seed_x": 470, "seed_y": 380,
                                                                                 "tolerance": 12})]),
    ("p3_06_hough_circles.png", "dark", "discs", [("mondrian.hough", {"mode": "Circles"})]),
    ("p3_07_channels_hsi.png", "dark", "wheel", [("matisse.channels", {"space": "HSI"})]),
    ("p3_08_light_hue_segmentation.png", "light", "wheel", [("matisse.hue", {})]),
    ("p3_09_pencil_sketch_steps.png", "dark", "tiling", [("botticelli.sketch", {"show_steps": True})]),
]


def phase3(out: Path) -> None:
    for name, theme_key, sample, steps in PHASE3:
        win = make_window(theme_key, (1440, 900))
        scene(win, sample, steps)
        win.grab().save(str(out / name))
        win.close()
    # Kernel plots: a 9×9 heat map with a hovered cell, and the median's unweighted neighbourhood.
    from types import SimpleNamespace
    parts = []
    win = make_window("dark", (1440, 900))
    scene(win, "discs", [("lab.unsharp", {"k": 9})])
    ax = win.theory.plot.figure.axes[0]
    win.theory.plot._motion(SimpleNamespace(inaxes=ax, xdata=4.0, ydata=4.0))
    QApplication.processEvents()
    parts.append((win.lesson_tabs.grab().toImage(), "9×9 kernel: heat map, value on hover"))
    scene(win, "discs", [("filters.median", {"k": 5})])
    parts.append((win.lesson_tabs.grab().toImage(), "Median: neighbourhood, no weights"))
    compose(parts, theme.DARK.bg, theme.DARK.text, cols=1).save(str(out / "p3_10_kernel_views.png"))
    win.close()
    # Webcam live mode with a stand-in camera (the real one needs hardware).
    win = make_window("dark", (1440, 900))

    class Cam:
        def read(self):
            from core.samples import load_sample
            return True, load_sample("discs")

        def release(self):
            pass

    win.op_panel.select_op(R.get("mondrian.edges"))
    dialog = win.open_webcam(Cam())
    dialog.tick()
    QApplication.processEvents()
    dialog.grab().save(str(out / "p3_11_webcam_live.png"))
    dialog.close()
    win.close()


def settle_keep(win: MainWindow) -> None:
    """Process events without re-fitting (keeps a zoom or wipe set by the scene)."""
    for _ in range(3):
        QApplication.processEvents()


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "artifacts" / "screens"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    load_all()

    win = make_window("dark", (1440, 900))
    settle(win)
    win.grab().save(str(out / "01_dark_empty.png"))

    win.load_sample("low_contrast")
    flip = R.get("basics.flip_h")
    win.op_panel.select_op(flip)
    win.apply_instant(flip)
    settle(win)
    win.grab().save(str(out / "02_dark_basics.png"))
    win.close()

    panels = []
    for key in ("dark", "light"):
        win = make_window(key, (1440, 900))
        gamma_state(win)
        win.grab().save(str(out / ("03_dark_gamma.png" if key == "dark" else "04_light_gamma.png")))
        panels.append((win.op_panel.grab().toImage(), f"{key} theme"))
        win.close()
    c = theme.DARK
    compose(panels, c.bg, c.text, cols=2).save(str(out / "05_section_accents.png"))

    icon_sheet().save(str(out / "06_icon.png"))
    samples_sheet().save(str(out / "07_samples.png"))

    win = make_window("dark", (1280, 800))
    gamma_state(win)
    win.grab().save(str(out / "08_dark_1280x800.png"))
    about = win.about_box()
    about.show()
    QApplication.processEvents()
    splash = QImage(str(ROOT / "src" / "assets" / "splash.png"))
    compose([(about.grab().toImage(), "About dialog"), (splash, "Windows splash screen")],
            theme.DARK.panel, theme.DARK.text, cols=2).save(str(out / "09_about_splash.png"))
    about.close()
    win.close()
    phase1(out)
    phase2(out)
    phase3(out)
    print(f"Screenshots written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
