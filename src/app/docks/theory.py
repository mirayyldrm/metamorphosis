"""Theory dock: section, formula (matplotlib mathtext), explanation, parameters and code."""

from __future__ import annotations

import html
import io
from typing import Any

import matplotlib
from matplotlib.font_manager import FontProperties
from matplotlib.figure import Figure
from matplotlib.mathtext import MathTextParser
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QGuiApplication, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from app.theme import ThemeColors
from core import registry as R
from core.registry import Operation

matplotlib.rcParams["mathtext.fontset"] = "cm"  # textbook (Computer Modern) look, like the slides


def render_formula(tex: str, color: str, px: int = 30, dpr: float = 2.0) -> QPixmap:
    """Render a mathtext formula to a transparent, HiDPI-ready pixmap.

    Same layout steps as matplotlib's math_to_image, but saved with a transparent
    background so the formula sits on the dock's own color in both themes.
    """
    prop = FontProperties(size=px)
    width, height, depth, _, _ = MathTextParser("path").parse(tex, dpi=72, prop=prop)
    fig = Figure(figsize=(width / 72.0, height / 72.0))
    fig.text(0, depth / height, tex, fontproperties=prop, color=color)
    buf = io.BytesIO()
    fig.savefig(buf, dpi=72 * dpr, format="png", transparent=True)
    pix = QPixmap()
    pix.loadFromData(buf.getvalue(), "PNG")
    pix.setDevicePixelRatio(dpr)
    return pix


class TheoryPanel(QWidget):
    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TheoryPanel")
        self._colors = colors
        self._op: Operation | None = None
        self._params: dict[str, Any] = {}

        self.stripe = QFrame()
        self.stripe.setFixedWidth(4)
        self.section = QLabel("")
        self.section.setObjectName("SectionLabel")
        self.title = QLabel("Theory")
        self.title.setObjectName("OpTitle")
        self.chapter = QLabel("")
        self.chapter.setObjectName("Muted")
        head_text = QVBoxLayout()
        head_text.setSpacing(2)
        head_text.addWidget(self.section)
        head_text.addWidget(self.title)
        head_text.addWidget(self.chapter)
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(self.stripe)
        head.addLayout(head_text, 1)

        self.formula = QLabel()
        self.formula.setContentsMargins(0, 6, 0, 6)
        self.summary = QLabel("Select an operation to see its formula, an explanation and the equivalent code.")
        self.summary.setWordWrap(True)
        self.params = QLabel("")
        self.params.setObjectName("Muted")
        self.params.setWordWrap(True)

        self.code_toggle = QPushButton("Show code")
        self.code_toggle.setCheckable(True)
        self.code_toggle.setToolTip("The equivalent Python/OpenCV snippet with the current parameter values")
        self.code_toggle.toggled.connect(self._toggle_code)
        self.copy_btn = QPushButton("Copy")
        self.copy_btn.clicked.connect(self._copy_code)
        self.code = QPlainTextEdit()
        self.code.setReadOnly(True)
        self.code.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.code.setFixedHeight(84)
        code_row = QHBoxLayout()
        code_row.addWidget(self.code_toggle)
        code_row.addWidget(self.copy_btn)
        code_row.addStretch(1)

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)
        lay.addLayout(head)
        lay.addWidget(self.formula)
        lay.addWidget(self.summary)
        lay.addWidget(self.params)
        lay.addLayout(code_row)
        lay.addWidget(self.code)
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        self._refresh()

    def show_op(self, op: Operation, params: dict[str, Any] | None = None) -> None:
        self._op = op
        self._params = op.coerce(params)
        self._refresh()

    def update_params(self, params: dict[str, Any]) -> None:
        if self._op is not None:
            self._params = self._op.coerce(params)
            self._refresh_code()

    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        self._refresh()

    def _refresh(self) -> None:
        op = self._op
        has = op is not None
        for w in (self.formula, self.params, self.code_toggle, self.stripe, self.chapter, self.section):
            w.setVisible(has)
        self.copy_btn.setVisible(has and self.code_toggle.isChecked())
        self.code.setVisible(has and self.code_toggle.isChecked())
        if not has:
            return
        sec = R.section(op.section)
        self.stripe.setStyleSheet(f"background: {sec.accent}; border-radius: 2px;")
        self.section.setText(sec.title.upper())
        self.chapter.setText(op.chapter)
        self.title.setText(op.name)
        self.formula.setPixmap(render_formula(op.formula, self._colors.text))
        self.summary.setText(op.summary)
        if op.params:
            items = "".join(f"<li><b>{html.escape(p.label)}</b> — {html.escape(p.tooltip)}</li>"
                            for p in op.params)
            self.params.setText(f"<ul style='margin-left:-24px'>{items}</ul>")
        else:
            self.params.setText("No parameters: the operation is applied directly.")
        self._refresh_code()

    def _refresh_code(self) -> None:
        if self._op is not None and self._op.code is not None:
            self.code.setPlainText(self._op.code(self._params))

    def _toggle_code(self, on: bool) -> None:
        self.code_toggle.setText("Hide code" if on else "Show code")
        self._refresh()

    def _copy_code(self) -> None:
        QGuiApplication.clipboard().setText(self.code.toPlainText())


def placeholder(text: str) -> QWidget:
    """Simple centered caption for docks whose content arrives in a later phase."""
    w = QWidget()
    w.setObjectName("TheoryPanel")
    lay = QVBoxLayout(w)
    label = QLabel(text)
    label.setObjectName("Muted")
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addStretch(1)
    lay.addWidget(label)
    lay.addStretch(1)
    return w
