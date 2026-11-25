"""Small visual aids under some parameter forms: the OpenCV hue strip and a color swatch."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

HUE_TICKS = (0, 30, 60, 90, 120, 150, 179)
HUE_NAMES = "0 red · 30 yellow · 60 green · 90 cyan · 120 blue · 150 magenta · 179 red again"


class HueStrip(QWidget):
    """OpenCV's hue scale 0–179 (degrees ÷ 2) with the selected range [lo, hi] bright and the rest dimmed.

    lo > hi wraps around red, like the operation itself.
    """

    STRIP = 16

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lo, self.hi = 0, 179
        self.setMinimumHeight(self.STRIP + 16)
        self.setToolTip("OpenCV hue (0–179): " + HUE_NAMES + ".\nThe bright part is the selected range.")

    def set_range(self, lo: int, hi: int) -> None:
        self.lo, self.hi = int(lo), int(hi)
        self.update()

    def _x(self, hue: float) -> float:
        return 1 + (self.width() - 2) * hue / 179.0

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        strip = QRectF(1, 1, self.width() - 2, self.STRIP)
        grad = QLinearGradient(strip.left(), 0, strip.right(), 0)
        for h in range(0, 180, 15):
            grad.setColorAt(h / 179.0, QColor.fromHsv(h * 2, 230, 235))
        grad.setColorAt(1.0, QColor.fromHsv(358, 230, 235))
        p.fillRect(strip, grad)
        shade = QColor(self.palette().window().color())
        shade.setAlpha(190)
        if self.lo <= self.hi:
            outside = [(0, self.lo), (self.hi + 1, 180)]
        else:
            outside = [(self.hi + 1, self.lo)]
        for a, b in outside:
            if b > a:
                left, right = self._x(a) if a else strip.left(), self._x(b) if b < 180 else strip.right()
                p.fillRect(QRectF(left, strip.top(), right - left, strip.height()), shade)
        text = self.palette().windowText().color()
        p.setPen(QPen(text, 2))
        for h in (self.lo, self.hi):
            p.drawLine(int(self._x(h)), int(strip.top()), int(self._x(h)), int(strip.bottom()))
        p.setPen(text)
        font = p.font()
        font.setPointSizeF(max(font.pointSizeF() - 2, 7))
        p.setFont(font)
        for h in HUE_TICKS:  # tick labels, kept inside the widget at both ends
            left = min(max(self._x(h) - 15, 0), self.width() - 30)
            p.drawText(QRectF(left, strip.bottom() + 1, 30, 14), Qt.AlignmentFlag.AlignHCenter, str(h))
        p.end()


class ColorSwatch(QWidget):
    """A small box filled with the chosen color, its RGB values and how to pick another one."""

    def __init__(self, hint: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.box = QLabel()
        self.box.setFixedSize(30, 20)
        self.text = QLabel("")
        self.text.setObjectName("Muted")
        self.text.setWordWrap(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.box)
        lay.addWidget(self.text, 1)
        self._hint = hint
        self.rgb = (0, 0, 0)

    def set_rgb(self, r: int, g: int, b: int) -> None:
        self.rgb = (int(r), int(g), int(b))
        self.box.setStyleSheet(f"background: rgb({r}, {g}, {b}); border: 1px solid palette(mid); border-radius: 3px;")
        self.text.setText(f"RGB ({r}, {g}, {b}) · {self._hint}")
