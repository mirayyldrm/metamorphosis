"""Theory dock: section, formula (matplotlib mathtext), explanation, parameters and code."""

from __future__ import annotations

import html
import io
from typing import Any

import matplotlib
import numpy as np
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


def render_formula(tex: str, color: str, px: int = 30, dpr: float = 2.0, max_width: int = 560) -> QPixmap:
    """Render a mathtext formula to a transparent, HiDPI-ready pixmap.

    Same layout steps as matplotlib's math_to_image, but saved with a transparent
    background so the formula sits on the dock's own color in both themes.
    Long formulas are rendered smaller so they fit in `max_width` logical pixels.
    """
    parser = MathTextParser("path")
    width = parser.parse(tex, dpi=72, prop=FontProperties(size=px))[0]
    if width > max_width:
        px = max(14, int(px * max_width / width))
    prop = FontProperties(size=px)
    width, height, depth, _, _ = parser.parse(tex, dpi=72, prop=prop)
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
        self._info: dict[str, Any] = {}
        self._formula_width = 0
        self._formula_tex = ""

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
        self.info_caption = QLabel("LAST RUN")
        self.info_caption.setObjectName("SectionLabel")
        self.info = QLabel("")
        self.info.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.code_toggle = QPushButton("Show code")
        self.code_toggle.setCheckable(True)
        self.code_toggle.setToolTip("The equivalent Python/OpenCV snippet with the current parameter values")
        self.code_toggle.toggled.connect(self._toggle_code)
        self.copy_btn = QPushButton("Copy")
        self.copy_btn.clicked.connect(self._copy_code)
        self.code = QPlainTextEdit()
        self.code.setReadOnly(True)
        self.code.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.code.setFixedHeight(150)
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
        lay.addWidget(self.info_caption)
        lay.addWidget(self.info)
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
        self._info = {}
        self._refresh()

    def update_run(self, params: dict[str, Any], info: dict[str, Any]) -> None:
        """Parameters and info of the latest preview/apply (matrix, T, used points, ...)."""
        if self._op is not None:
            self._params = self._op.coerce(params)
            self._info = info
            if self._op.formula_of(self._params) != self._formula_tex:
                self._render_formula()
            self._refresh_info()
            self._refresh_code()

    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        self._refresh()

    def _refresh(self) -> None:
        op = self._op
        has = op is not None
        for w in (self.formula, self.params, self.code_toggle, self.stripe, self.chapter, self.section):
            w.setVisible(has)
        if not has:
            self.info.setVisible(False)
            self.info_caption.setVisible(False)
        self.copy_btn.setVisible(has and self.code_toggle.isChecked())
        self.code.setVisible(has and self.code_toggle.isChecked())
        if not has:
            return
        sec = R.section(op.section)
        self.stripe.setStyleSheet(f"background: {sec.accent}; border-radius: 2px;")
        self.section.setText(sec.title.upper())
        self.chapter.setText(op.chapter)
        self.title.setText(op.name)
        self._render_formula()
        self.summary.setText(op.summary)
        if op.params:
            items = "".join(f"<li><b>{html.escape(p.label)}</b> — {html.escape(p.tooltip)}</li>"
                            for p in op.params)
            self.params.setText(f"<ul style='margin-left:-24px'>{items}</ul>")
        else:
            self.params.setText("No parameters: the operation is applied directly.")
        self._refresh_info()
        self._refresh_code()

    def _render_formula(self) -> None:
        if self._op is not None:
            width = max(280, self.width() - 48)
            self._formula_width = width
            self._formula_tex = self._op.formula_of(self._params)
            self.formula.setPixmap(render_formula(self._formula_tex, self._colors.text, max_width=width))

    def set_params(self, params: dict[str, Any]) -> None:
        """A control changed: the formula may depend on a choice (e.g. the threshold method)."""
        if self._op is None:
            return
        self._params = self._op.coerce(params)
        if self._op.formula_of(self._params) != self._formula_tex:
            self._render_formula()
        self._refresh_code()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if abs(max(280, self.width() - 48) - self._formula_width) > 24:  # avoid re-rendering on every pixel
            self._render_formula()

    def _refresh_info(self) -> None:
        text = format_info(self._info)
        self.info.setText(text)
        self.info.setVisible(bool(text))
        self.info_caption.setVisible(bool(text))

    def _refresh_code(self) -> None:
        if self._op is not None:
            self.code.setPlainText(snippet(self._op, self._params, self._info))

    def _toggle_code(self, on: bool) -> None:
        self.code_toggle.setText("Hide code" if on else "Show code")
        self._refresh()

    def _copy_code(self) -> None:
        QGuiApplication.clipboard().setText(self.code.toPlainText())


def format_info(info: dict[str, Any]) -> str:
    """Values from the last run as monospace text; matrices are printed row by row."""
    lines: list[str] = []
    for key, value in info.items():
        if key.startswith("_"):
            continue
        if isinstance(value, np.ndarray) and value.ndim == 2:
            lines.append(f"{key}:")
            lines += ["  [ " + "  ".join(f"{v:9.3f}" for v in row) + " ]" for row in value]
        elif isinstance(value, float):
            lines.append(f"{key}: {value:.2f}")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)


GRAY_NOTE = "# img is a grayscale image (color input is converted with cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))\n"


def snippet(op: Operation, params: dict[str, Any], info: dict[str, Any] | None = None) -> str:
    """The op's equivalent code for these params and the last run's info."""
    if op.code is None:
        return ""
    prefix = GRAY_NOTE if op.input_kind != "any" else ""
    return prefix + op.code({**params, **(info or {})})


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
