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

from PySide6.QtCore import QRect, QSettings, Qt  # noqa: E402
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
    print(f"Screenshots written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
