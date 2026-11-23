"""Placeholders shown in the image panels before an image is loaded."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from app.icon import draw_icon
from core.io import SUPPORTED_EXTS


def empty_state(on_open: Callable[[], None], samples_menu: QMenu) -> QWidget:
    """Original panel before an image is loaded: logo, hint and the two entry buttons."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.addStretch(1)
    logo = QLabel()
    pix = QPixmap.fromImage(draw_icon(192))
    pix.setDevicePixelRatio(2.0)
    logo.setPixmap(pix)
    title = QLabel("Drop an image here or press Ctrl+O")
    title.setObjectName("EmptyTitle")
    formats = QLabel("  ·  ".join(e[1:].upper() for e in SUPPORTED_EXTS if e not in (".jpeg", ".tif")))
    formats.setObjectName("Muted")
    open_btn = QPushButton("Open image…")
    open_btn.clicked.connect(on_open)
    sample_btn = QPushButton("Load sample image")
    sample_btn.setProperty("primary", True)
    sample_btn.setMenu(samples_menu)
    buttons = QHBoxLayout()
    buttons.addStretch(1)
    buttons.addWidget(open_btn)
    buttons.addWidget(sample_btn)
    buttons.addStretch(1)
    for wid in (logo, title, formats):
        lay.addWidget(wid, 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addSpacing(8)
    lay.addLayout(buttons)
    lay.addStretch(1)
    return w


def result_placeholder() -> QWidget:
    """Result panel before an image is loaded."""
    w = QWidget()
    lay = QVBoxLayout(w)
    title = QLabel("The result appears here")
    title.setObjectName("EmptyTitle")
    sub = QLabel("Pick an operation on the left. Operations chain on the Result.")
    sub.setObjectName("Muted")
    lay.addStretch(1)
    lay.addWidget(title, 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(sub, 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addStretch(1)
    return w
