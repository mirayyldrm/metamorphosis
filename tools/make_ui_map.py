"""Annotated screenshot for the README: numbered callouts placed on the real widget geometry.

    .venv/bin/python tools/make_ui_map.py      # -> docs/ui_map.png
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QPoint, QRect, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from app.main_window import MainWindow  # noqa: E402
from core import registry as R  # noqa: E402
from ops import load_all  # noqa: E402

ACCENT = QColor("#C9A227")
OUT = ROOT / "docs" / "ui_map.png"


def rect_of(win: MainWindow, widget: QWidget) -> QRect:
    top_left = widget.mapTo(win, QPoint(0, 0))
    return QRect(top_left, widget.size())


def callouts(win: MainWindow) -> list[tuple[int, str, QRect]]:
    menu = rect_of(win, win.menuBar()).united(rect_of(win, win.findChild(QWidget, "MainToolbar")))
    history_tab = win.lesson_tabs.tabBar().tabRect(1).translated(win.lesson_tabs.tabBar().mapTo(win, QPoint(0, 0)))
    return [
        (1, "Menus & toolbar", menu),
        (2, "Operations (A–F + Labs) and parameters", rect_of(win, win.op_panel)),
        (3, "Original", rect_of(win, win.original_panel)),
        (4, "Result", rect_of(win, win.result_panel)),
        (5, "Histogram / Pixel Inspector", rect_of(win, win.analysis_tabs)),
        (6, "Theory: formula, curve or kernel, code", rect_of(win, win.lesson_tabs)),
        (7, "History", history_tab),
        (8, "Status bar", rect_of(win, win.statusBar())),
    ]


def main() -> int:
    app = QApplication.instance() or QApplication([])
    load_all()
    settings = QSettings(str(Path(tempfile.mkdtemp()) / "map.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings)
    win.resize(1440, 900)
    win.show()
    win.load_sample("text")
    op = R.get("morph.threshold")
    win.op_panel.select_op(op)
    win.op_panel.set_params({"method": "Otsu"})
    win.preview(op, win.op_panel.params())
    for _ in range(5):
        app.processEvents()
    win.fit()
    app.processEvents()
    shot = win.grab().toImage()
    p = QPainter(shot)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont()
    font.setPixelSize(20)
    font.setBold(True)
    p.setFont(font)
    for number, _label, r in callouts(win):
        p.setPen(QPen(ACCENT, 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r.adjusted(2, 2, -2, -2))
        badge = QRect(r.center().x() - 16, r.top() + 6, 32, 32)  # top center: titles stay readable
        if number == 7:  # the History tab is small: put the badge just to its right
            badge.moveTo(r.right() + 6, r.top() - 2)
        elif number == 8:  # the status bar is short: a smaller badge, vertically centered
            badge = QRect(r.center().x() - 11, r.center().y() - 11, 22, 22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ACCENT)
        p.drawEllipse(badge)
        p.setPen(QColor("#1B1916"))
        p.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(number))
    p.end()
    OUT.parent.mkdir(exist_ok=True)
    shot.save(str(OUT))
    win.close()
    print(f"Wrote {OUT}")
    for number, label, _ in callouts(win):
        print(f"  {number}. {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
