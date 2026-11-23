"""Pixel Inspector dock: values under the cursor in both panels and the 5×5 neighbourhood around it."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from app.theme import ThemeColors
from core.utils import pixel_text

CHANNELS = ("Intensity", "R", "G", "B")
N = 5  # neighbourhood size


def channel_values(img: np.ndarray, channel: str) -> np.ndarray:
    """One number per pixel: gray value / luminance, or a single color channel (gray images: the gray value)."""
    if img.ndim == 2:
        return img
    if channel == "Intensity":
        y = 0.114 * img[..., 0] + 0.587 * img[..., 1] + 0.299 * img[..., 2]
        return np.clip(np.round(y), 0, 255).astype(np.uint8)
    return img[..., {"B": 0, "G": 1, "R": 2}[channel]]


class InspectorPanel(QWidget):
    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TheoryPanel")
        self._colors = colors
        self.where = QLabel("Move the cursor over an image.")
        self.where.setObjectName("Muted")
        self.channel = QComboBox()
        self.channel.addItems(CHANNELS)
        self.channel.setToolTip("Which value to show in the grids (Intensity = luminance for color images)")
        self._last: tuple | None = None
        self.channel.currentTextChanged.connect(lambda _: self._last and self.show_pixel(*self._last))
        top = QHBoxLayout()
        top.addWidget(self.where, 1)
        top.addWidget(self.channel)
        self.tables = {}
        grids = QGridLayout()
        for col, name in enumerate(("Original", "Result")):
            caption = QLabel(name.upper())
            caption.setObjectName("SectionLabel")
            value = QLabel("")
            value.setObjectName("Muted")
            table = QTableWidget(N, N)
            table.horizontalHeader().setVisible(False)
            table.verticalHeader().setVisible(False)
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
            table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            for i in range(N):
                table.setColumnWidth(i, 38)
                table.setRowHeight(i, 22)
            table.setFixedSize(38 * N + 4, 22 * N + 4)
            grids.addWidget(caption, 0, col)
            grids.addWidget(value, 1, col)
            grids.addWidget(table, 2, col)
            self.tables[name] = (table, value)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.addLayout(top)
        lay.addLayout(grids)
        lay.addStretch(1)

    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        if self._last:
            self.show_pixel(*self._last)

    def show_pixel(self, x: int, y: int, original: np.ndarray | None, result: np.ndarray | None) -> None:
        self._last = (x, y, original, result)
        self.where.setText(f"x = {x}, y = {y}   ·   {N}×{N} neighbourhood (center: bold, underlined)")
        for name, img in (("Original", original), ("Result", result)):
            table, value = self.tables[name]
            value.setText(pixel_text(img, x, y) if img is not None else "—")
            self._fill(table, img, x, y)

    def _fill(self, table: QTableWidget, img: np.ndarray | None, x: int, y: int) -> None:
        vals = channel_values(img, self.channel.currentText()) if img is not None else None
        h, w = vals.shape[:2] if vals is not None else (0, 0)
        bold = QFont(table.font())
        bold.setBold(True)
        bold.setUnderline(True)
        for i in range(N):
            for j in range(N):
                yy, xx = y + i - N // 2, x + j - N // 2
                inside = vals is not None and 0 <= yy < h and 0 <= xx < w
                v = int(vals[yy, xx]) if inside else None
                item = QTableWidgetItem("" if v is None else str(v))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if v is not None:  # shade each cell with its own gray level, like a zoomed-in pixel
                    item.setBackground(QColor(v, v, v))
                    item.setForeground(QColor("black" if v > 140 else "white"))
                if i == j == N // 2:
                    item.setFont(bold)  # the pixel under the cursor
                table.setItem(i, j, item)
