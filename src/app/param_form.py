"""Parameter controls generated from an operation's Params (slider + spin box, check box, combo)."""

from __future__ import annotations

import math
from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QLabel, QPushButton, QSlider,
                               QSpinBox, QWidget)

from app.param_extras import ColorSwatch, HueStrip
from core.registry import Operation, Param


def float_slider_mapping(p: Param) -> tuple[Callable[[float], int], Callable[[int], float], int]:
    """(value -> slider position, slider position -> value, number of positions) for a float Param.

    Linear params get one position per `step`. Log params spread log10(value)
    evenly over 1000 positions, so e.g. γ in [0.1, 5] puts γ = 1 near the
    middle (~59 %) instead of at 18 %.
    """
    lo, hi = float(p.min), float(p.max)
    if p.scale == "log":
        ticks = 1000
        span = math.log(hi / lo)
        return (lambda v: round(math.log(max(v, lo) / lo) / span * ticks),
                lambda i: lo * math.exp(span * i / ticks), ticks)
    step = p.step or 0.01
    ticks = round((hi - lo) / step)
    return (lambda v: round((v - lo) / step)), (lambda i: lo + i * step), ticks


class MatrixEditor(QWidget):
    """n×n grid of buttons; clicking a cell cycles through the param's levels (e.g. 1 → 0 → −1)."""

    def __init__(self, p: Param, changed: Callable[[], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.p, self._changed = p, changed
        self.levels = p.levels or (0, 1)
        n = len(p.default)
        grid = QGridLayout(self)
        grid.setSpacing(2)
        grid.setContentsMargins(0, 0, 0, 0)
        self.cells: list[list[QPushButton]] = []
        for r in range(n):
            row = []
            for c in range(n):
                b = QPushButton()
                b.setFixedSize(28, 28)
                b.setObjectName("MatrixCell")
                b.clicked.connect(lambda _=False, r=r, c=c: self._cycle(r, c))
                grid.addWidget(b, r, c)
                row.append(b)
            self.cells.append(row)
        grid.setColumnStretch(n, 1)
        self._value = p.default
        self._paint()

    def _cycle(self, r: int, c: int) -> None:
        values = [list(row) for row in self._value]
        values[r][c] = self.levels[(self.levels.index(values[r][c]) + 1) % len(self.levels)]
        self._value = tuple(tuple(row) for row in values)
        self._paint()
        self._changed()

    def _paint(self) -> None:
        labels = {1: "1", 0: "·", -1: "−1"}
        for r, row in enumerate(self._value):
            for c, v in enumerate(row):
                cell = self.cells[r][c]
                cell.setText(labels.get(v, str(v)))
                cell.setProperty("level", str(v))
                cell.style().unpolish(cell)
                cell.style().polish(cell)

    def value(self) -> tuple[tuple[int, ...], ...]:
        return self._value

    def set_value(self, value) -> None:
        self._value = self.p.coerce(value)
        self._paint()
        self._changed()


class ParamForm(QWidget):
    """Controls generated from an operation's Params. Emits `changed` with all current values.

    Sliders get a label row above them; choices sit on one row with their
    label; booleans are a single check box. Params with `active_when` are
    disabled unless their condition holds, and `bound` params take their
    range from the image size.
    """

    changed = Signal(dict)

    def __init__(self, op: Operation, image_size: tuple[int, int] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.op = op
        self._get: dict[str, Callable[[], Any]] = {}
        self._set: dict[str, Callable[[Any], None]] = {}
        self._widgets: dict[str, list[QWidget]] = {}
        self._labels: dict[str, QLabel] = {}
        self._ranges: dict[str, Callable[[int, int], None]] = {}
        self.sliders: dict[str, QSlider] = {}
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(10)
        self._grid.setVerticalSpacing(6)
        self._row = 0
        self.hue_strip: HueStrip | None = None
        self.swatch: ColorSwatch | None = None
        for p in op.params:
            self._build(p)
            self._add_extras(p.key)
        if image_size:
            self.set_image_size(*image_size)
        self._update_active()
        self._update_extras()

    def _emit(self) -> None:
        self._update_active()
        self._update_extras()
        self.changed.emit(self.values())

    def _add_extras(self, key: str) -> None:
        """The hue strip under the hue range, the color swatch under the picked color (see Operation)."""
        if self.op.hue_strip and key == self.op.hue_strip[1]:
            self.hue_strip = HueStrip()
            self._grid.addWidget(self.hue_strip, self._row, 0, 1, 2)
            self._row += 1
        if self.op.pick and key == self.op.pick[2]:
            self.swatch = ColorSwatch("click the image to pick a color")
            self._grid.addWidget(self.swatch, self._row, 0, 1, 2)
            self._row += 1

    def _update_extras(self) -> None:
        if self.hue_strip is not None and all(k in self._get for k in self.op.hue_strip):
            self.hue_strip.set_range(*(self._get[k]() for k in self.op.hue_strip))
        if self.swatch is not None and all(k in self._get for k in self.op.pick):
            self.swatch.set_rgb(*(self._get[k]() for k in self.op.pick))

    def _place(self, p: Param, widgets: tuple[QWidget, ...]) -> None:
        for w in widgets:
            w.setToolTip(p.tooltip)
        label = QLabel(p.label)
        label.setToolTip(p.tooltip)
        if p.kind == "bool":
            self._grid.addWidget(widgets[0], self._row, 0, 1, 2)
            self._widgets[p.key] = list(widgets)
            self._row += 1
            return
        if p.kind == "matrix":  # label row, then the clickable grid
            self._grid.addWidget(label, self._row, 0, 1, 2)
            self._grid.addWidget(widgets[0], self._row + 1, 0, 1, 2)
            self._row += 2
            self._widgets[p.key] = [label, *widgets]
            return
        if p.kind == "choice":
            self._grid.addWidget(label, self._row, 0)
            self._grid.addWidget(widgets[0], self._row, 1)
            self._row += 1
        else:  # slider + spin box under a label row
            self._labels[p.key] = label
            widgets[1].setFixedWidth(84)
            self._grid.addWidget(label, self._row, 0, 1, 2)
            self._grid.addWidget(widgets[0], self._row + 1, 0)
            self._grid.addWidget(widgets[1], self._row + 1, 1)
            self._row += 2
        self._widgets[p.key] = [label, *widgets]

    def _build(self, p: Param) -> None:
        if p.kind == "float":
            to_slider, from_slider, ticks = float_slider_mapping(p)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, ticks)
            spin = QDoubleSpinBox()
            spin.setRange(p.min, p.max)
            spin.setSingleStep(p.step or 0.01)
            spin.setDecimals(max(0, -math.floor(math.log10(p.step or 0.01))))
            slider.valueChanged.connect(lambda i: spin.setValue(from_slider(i)))
            spin.valueChanged.connect(lambda v: (slider.blockSignals(True), slider.setValue(to_slider(v)),
                                                 slider.blockSignals(False), self._emit()))
            self._get[p.key] = spin.value
            self._set[p.key] = spin.setValue
            self.sliders[p.key] = slider
            widgets: tuple[QWidget, ...] = (slider, spin)
        elif p.kind in ("int", "odd_int"):
            odd = p.kind == "odd_int"
            lo = int(p.min if p.min is not None else 0)
            hi = int(p.max if p.max is not None else 100)
            slider = QSlider(Qt.Orientation.Horizontal)
            spin = QSpinBox()
            spin.setSingleStep(2 if odd else int(p.step or 1))
            to_slider = (lambda v: (v - lo) // 2) if odd else (lambda v: v)
            from_slider = (lambda i: lo + 2 * i) if odd else (lambda i: i)

            def set_range(a: int, b: int, spin=spin, slider=slider, to_slider=to_slider) -> None:
                spin.setRange(a, b)
                slider.setRange(to_slider(a), to_slider(b))

            set_range(lo, hi)
            if p.bound:
                self._ranges[p.key] = set_range
            slider.valueChanged.connect(lambda i: spin.setValue(from_slider(i)))
            spin.valueChanged.connect(lambda v: (slider.blockSignals(True), slider.setValue(to_slider(v)),
                                                 slider.blockSignals(False), self._emit()))
            self._get[p.key] = lambda s=spin, q=p: q.coerce(s.value())
            self._set[p.key] = spin.setValue
            self.sliders[p.key] = slider
            widgets = (slider, spin)
        elif p.kind == "bool":
            box = QCheckBox(p.label)
            box.toggled.connect(lambda _: self._emit())
            self._get[p.key] = box.isChecked
            self._set[p.key] = box.setChecked
            widgets = (box,)
        elif p.kind == "matrix":
            grid = MatrixEditor(p, self._emit)
            self._get[p.key] = grid.value
            self._set[p.key] = grid.set_value
            widgets = (grid,)
        elif p.kind == "choice":
            combo = QComboBox()
            combo.addItems(list(p.choices))
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)  # long choices are shortened, not cut off at the panel edge
            combo.currentTextChanged.connect(lambda _: self._emit())
            self._get[p.key] = combo.currentText
            self._set[p.key] = combo.setCurrentText
            widgets = (combo,)
        else:
            raise NotImplementedError(f"No control for parameter kind '{p.kind}' yet")
        self._place(p, widgets)
        self._set[p.key](p.default)

    def set_image_size(self, w: int, h: int) -> None:
        """Image-dependent ranges: translation dx ∈ [−W, W]; a seed point x ∈ [0, W − 1]."""
        for p in self.op.params:
            if p.key in self._ranges:
                if p.bound in ("x", "y"):
                    self._ranges[p.key](0, (w if p.bound == "x" else h) - 1)
                else:
                    extent = w if p.bound == "width" else h
                    self._ranges[p.key](-extent, extent)

    def _update_active(self) -> None:
        values = self.values()
        for p in self.op.params:
            if p.active_when is not None and p.key in self._widgets:  # skip params still being built
                active = p.is_active(values)
                for w in self._widgets[p.key]:
                    w.setEnabled(active)
                    # Only the chosen mode's controls are shown; "found" params stay visible (disabled)
                    # because they display the value the operation computed (e.g. Otsu's T).
                    w.setVisible(active or p.found)
                if active and p.key in self._labels:
                    self._labels[p.key].setText(p.label)  # drop a "found" note from an earlier run

    def show_found(self, found: dict[str, Any], note: str = "") -> None:
        """Show values the op computed itself (e.g. Otsu's T) in their disabled controls, without a re-run."""
        for key, value in found.items():
            if key not in self._set:
                continue
            for w in self._widgets[key]:
                w.blockSignals(True)
            self._set[key](value)
            if key in self.sliders:  # the slider follows the spin box only through signals
                self.sliders[key].setValue(round(value))
            for w in self._widgets[key]:
                w.blockSignals(False)
            label = next(p.label for p in self.op.params if p.key == key)
            text = f"{value:.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
            self._labels[key].setText(f"{label}  ·  found {text}" + (f"  ·  {note}" if note else ""))

    def values(self) -> dict[str, Any]:
        return {k: get() for k, get in self._get.items()}

    def set_values(self, values: dict[str, Any]) -> None:
        for k, v in values.items():
            self._set[k](v)

    def reset(self) -> None:
        for p in self.op.params:
            self._set[p.key](p.default)
