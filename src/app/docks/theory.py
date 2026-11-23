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
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase, QGuiApplication, QPixmap
from PySide6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from app.docks.curve import MathPlot
from app.theme import ThemeColors
from core.utils import ensure_gray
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
        px = max(9, int(px * max_width / width))
    prop = FontProperties(size=px)
    width, height, depth, _, _ = parser.parse(tex, dpi=72, prop=prop)
    fig = Figure(figsize=(width / 72.0, height / 72.0))
    fig.text(0, depth / height, tex, fontproperties=prop, color=color)
    buf = io.BytesIO()
    fig.savefig(buf, dpi=72 * dpr, format="png", transparent=True)
    pix = QPixmap()
    pix.loadFromData(buf.getvalue(), "PNG")
    if pix.width() > max_width * dpr:  # still too wide at the smallest font: scale the picture itself
        pix = pix.scaledToWidth(int(max_width * dpr), Qt.TransformationMode.SmoothTransformation)
    pix.setDevicePixelRatio(dpr)
    return pix


class TheoryPanel(QWidget):
    paramsDragged = Signal(dict)  # parameter changes from dragging a point on the transfer curve

    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TheoryPanel")
        self._colors = colors
        self._op: Operation | None = None
        self._params: dict[str, Any] = {}
        self._info: dict[str, Any] = {}
        self._formula_width = 0
        self._formula_tex = ""
        self._input: np.ndarray | None = None

        self.stripe = QFrame()
        self.stripe.setFixedWidth(4)
        self.section = QLabel("")
        self.section.setWordWrap(True)
        self.section.setObjectName("SectionLabel")
        self.title = QLabel("Theory")
        self.title.setWordWrap(True)
        self.title.setObjectName("OpTitle")
        self.chapter = QLabel("")
        self.chapter.setWordWrap(True)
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
        self.formula.setMinimumWidth(1)
        self.formula.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.formula.setContentsMargins(0, 6, 0, 6)
        self.summary = QLabel("Select an operation to see its formula, an explanation and the equivalent code.")
        self.summary.setWordWrap(True)
        self.params = QLabel("")
        self.params.setObjectName("Muted")
        self.params.setWordWrap(True)
        self.info_caption = QLabel("LAST RUN")
        self.info_caption.setObjectName("SectionLabel")
        self.info = QLabel("")
        self.info.setWordWrap(True)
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

        # Right column: live transfer curve or kernel / structuring element of the selected operation.
        self.plot = MathPlot(colors)
        self.plot.handleMoved.connect(self._handle_moved)
        self.plot_note = QLabel("")
        self.plot_note.setObjectName("Muted")
        self.plot_note.setWordWrap(True)
        self.plot_note.setFixedWidth(240)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.addWidget(self.plot)
        right.addWidget(self.plot_note)
        right.addStretch(1)
        self.plot_box = QWidget()
        self.plot_box.setLayout(right)

        left = QVBoxLayout()
        left.setSpacing(6)
        left.addLayout(head)
        left.addWidget(self.formula)
        left.addWidget(self.summary)
        left.addWidget(self.params)
        left.addWidget(self.info_caption)
        left.addWidget(self.info)
        left.addLayout(code_row)
        left.addWidget(self.code)
        left.addStretch(1)
        # Side by side when there is room; the plot moves under the text in a narrow dock.
        self.content = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.content.setSpacing(14)
        self.content.addLayout(left, 1)
        self.content.addWidget(self.plot_box, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        content = self.content

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)
        lay.addLayout(content, 1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # text wraps instead
        scroll.setWidget(body)
        self.scroll = scroll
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
        self.plot.set_colors(colors)
        self._refresh()

    def _refresh(self) -> None:
        op = self._op
        has = op is not None
        for w in (self.formula, self.params, self.code_toggle, self.stripe, self.chapter, self.section):
            w.setVisible(has)
        if not has:
            self.info.setVisible(False)
            self.info_caption.setVisible(False)
            self.plot_box.setVisible(False)
        self.copy_btn.setVisible(has and self.code_toggle.isChecked())
        self.code.setVisible(has and self.code_toggle.isChecked())
        if not has:
            return
        sec = R.section(op.section)
        self._refresh_plot()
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

    STACK_BELOW = 640  # narrower than this: the plot goes under the text

    def _stacked(self) -> bool:
        return self.width() < self.STACK_BELOW

    def _formula_room(self) -> int:
        """Width left for the formula (next to the plot, or the full width when the plot is below)."""
        plot = 254 if self.plot_box.isVisible() and not self._stacked() else 0
        return max(160, self.width() - 52 - plot)

    def _render_formula(self) -> None:
        if self._op is not None:
            width = self._formula_room()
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
        self._refresh_plot()
        self._refresh_code()

    def set_input(self, img: np.ndarray | None) -> None:
        """The image the selected operation would run on (the current Result), for live curves."""
        self._input = img
        if self._op is not None:
            self._refresh_plot()

    def _op_input(self) -> np.ndarray | None:
        if self._input is None or self._op is None:
            return None
        return ensure_gray(self._input)[0] if self._op.input_kind != "any" else self._input

    def _refresh_plot(self) -> None:
        """Transfer curve for point operations, kernel / SE grid for filters and morphology."""
        op, params = self._op, self._params
        accent = R.section(op.section).accent
        note = ""
        try:
            img = self._op_input()
            if op.curve is not None and (img is not None or not op.handles):
                curve = op.curve(img if img is not None else np.arange(256, dtype=np.uint8).reshape(16, 16), params)
            else:
                curve = None
            if curve is not None:
                curves = curve if isinstance(curve, dict) else {"": np.asarray(curve[1])}
                handles = op.handles(img, params) if op.handles and img is not None else []
                self.plot.show_curve(curves, accent, handles)
                note = "Dashed line: identity s = r." + (" Dragging switches to Manual." if handles else "")
            elif op.kernel is not None and (k := op.kernel(params)) is not None:
                size = f"{k.shape[0]}×{k.shape[1]}"
                title = {"se": f"B {size}", "window": f"Neighbourhood {size}",
                         "pattern": f"Pattern {size}"}.get(op.kernel_kind, f"Kernel {size}")
                if op.kernel_kind == "weights":
                    title += f"   (sum = {k.sum():.3g})"
                self.plot.show_kernel(k, title, kind=op.kernel_kind)
                note = op.kernel_note
                if op.kernel_kind == "weights" and max(k.shape) > 5:
                    note = (note + " " if note else "") + "Hover a cell to read its weight."
            else:
                self.plot_box.setVisible(False)
                return
        except Exception:  # a plot must never break the dock
            self.plot_box.setVisible(False)
            return
        self.plot_note.setText(note)
        was_visible = self.plot_box.isVisible()
        self.plot_box.setVisible(True)
        if not was_visible:
            self._render_formula()

    def _handle_moved(self, index: int, r: int, s: int) -> None:
        img = self._op_input()
        if self._op is not None and self._op.drag is not None and img is not None:
            self.paramsDragged.emit(self._op.drag(img, self._params, index, r, s))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        direction = QBoxLayout.Direction.TopToBottom if self._stacked() else QBoxLayout.Direction.LeftToRight
        if self.content.direction() != direction:
            self.content.setDirection(direction)
        if abs(self._formula_room() - self._formula_width) > 8:  # avoid re-rendering on every pixel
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
