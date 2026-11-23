"""Filter shoot-out: mean vs Gaussian vs median at the same kernel size, with PSNR against the Original."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QGridLayout, QHBoxLayout, QLabel, QLayout, QSpinBox, QVBoxLayout,
                               QWidget)

from app.image_view import to_qimage
from app.theme import ThemeColors
from core.quality import filter_shootout

TILE_W, TILE_H = 360, 270


class ShootoutDialog(QDialog):
    def __init__(self, noisy: np.ndarray, reference: np.ndarray | None, colors: ThemeColors,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Filter Shoot-out — mean vs Gaussian vs median")
        self._noisy, self._reference, self._colors = noisy, reference, colors
        self.k = QSpinBox()
        self.k.setRange(3, 15)
        self.k.setSingleStep(2)
        self.k.setValue(5)
        self.k.setToolTip("Same odd kernel size for all three filters")
        self.k.valueChanged.connect(self._run)
        top = QHBoxLayout()
        top.addWidget(QLabel("Kernel size k"))
        top.addWidget(self.k)
        top.addStretch(1)
        self.grid = QGridLayout()
        self.grid.setVerticalSpacing(14)
        self.grid.setHorizontalSpacing(12)
        self.tiles: list[tuple[QLabel, QLabel]] = []
        for i in range(4):
            img, caption = QLabel(), QLabel()
            img.setFixedSize(TILE_W, TILE_H)
            img.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caption.setFixedHeight(24)
            box = QVBoxLayout()
            box.setSpacing(4)
            box.addWidget(img)
            box.addWidget(caption)
            self.grid.addLayout(box, i // 2, i % 2)
            self.tiles.append((img, caption))
        note = QLabel("PSNR is measured against the Original (higher = closer). On salt-and-pepper noise the median "
                      "wins: an isolated black or white pixel never becomes the middle value of its neighbourhood, "
                      "while mean and Gaussian spread it into a gray smudge. On Gaussian noise the three are closer.")
        note.setWordWrap(True)
        note.setObjectName("Muted")
        note.setFixedWidth(2 * TILE_W + 12)
        lay = QVBoxLayout(self)
        lay.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)  # the dialog takes exactly the tiles' size
        lay.addLayout(top)
        lay.addLayout(self.grid)
        lay.addWidget(note)
        self._run()

    def results(self) -> list[tuple[str, np.ndarray, float | None]]:
        return self._results

    def _run(self) -> None:
        k = self.k.value() | 1  # odd
        self._results = filter_shootout(self._noisy, self._reference, k)
        scores = [p for _, _, p in self._results[1:] if p is not None]
        best = max(scores) if scores else None
        for (img_label, caption), (name, img, p) in zip(self.tiles, self._results):
            # Leave room for the 3 px highlight border, which is drawn inside the fixed-size label.
            pix = QPixmap.fromImage(to_qimage(img)).scaled(TILE_W - 8, TILE_H - 8, Qt.AspectRatioMode.KeepAspectRatio,
                                                           Qt.TransformationMode.SmoothTransformation)
            img_label.setPixmap(pix)
            winner = p is not None and p == best and name != "Input"
            img_label.setStyleSheet(f"border: 3px solid {self._colors.accent if winner else 'transparent'};")
            score = "—" if p is None else ("∞ dB" if math.isinf(p) else f"{p:.1f} dB")
            caption.setText(f"<b>{name}</b> · PSNR {score}" + ("  ★ best" if winner else ""))
