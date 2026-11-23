"""Parameter controls generated from an operation's Params (slider + spin box, check box, combo)."""

from __future__ import annotations

import math
from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QLabel, QSlider, QSpinBox,
                               QWidget)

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


class ParamForm(QWidget):
    """Controls generated from an operation's Params. Emits `changed` with all current values."""

    changed = Signal(dict)

    def __init__(self, op: Operation, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.op = op
        self._get: dict[str, Callable[[], Any]] = {}
        self._set: dict[str, Callable[[Any], None]] = {}
        self.sliders: dict[str, QSlider] = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        for row, p in enumerate(op.params):
            label = QLabel(p.label)
            label.setToolTip(p.tooltip)
            grid.addWidget(label, row * 2, 0, 1, 2)
            self._build(p, grid, row * 2 + 1)

    def _emit(self) -> None:
        self.changed.emit(self.values())

    def _build(self, p: Param, grid: QGridLayout, row: int) -> None:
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
            widgets = (slider, spin)
        elif p.kind in ("int", "odd_int"):
            odd = p.kind == "odd_int"
            lo, hi = int(p.min if p.min is not None else 0), int(p.max if p.max is not None else 100)
            slider = QSlider(Qt.Orientation.Horizontal)
            spin = QSpinBox()
            spin.setRange(lo, hi)
            spin.setSingleStep(2 if odd else int(p.step or 1))
            to_slider = (lambda v: (v - lo) // 2) if odd else (lambda v: v)
            from_slider = (lambda i: lo + 2 * i) if odd else (lambda i: i)
            slider.setRange(to_slider(lo), to_slider(hi))
            self.sliders[p.key] = slider
            slider.valueChanged.connect(lambda i: spin.setValue(from_slider(i)))
            spin.valueChanged.connect(lambda v: (slider.blockSignals(True), slider.setValue(to_slider(v)),
                                                 slider.blockSignals(False), self._emit()))
            self._get[p.key] = lambda s=spin, q=p: q.coerce(s.value())
            self._set[p.key] = spin.setValue
            widgets = (slider, spin)
        elif p.kind == "bool":
            box = QCheckBox(p.label)
            box.toggled.connect(lambda _: self._emit())
            self._get[p.key] = box.isChecked
            self._set[p.key] = box.setChecked
            widgets = (box,)
        elif p.kind == "choice":
            combo = QComboBox()
            combo.addItems(list(p.choices))
            combo.currentTextChanged.connect(lambda _: self._emit())
            self._get[p.key] = combo.currentText
            self._set[p.key] = combo.setCurrentText
            widgets = (combo,)
        else:
            raise NotImplementedError(f"No control for parameter kind '{p.kind}' yet")
        for w in widgets:
            w.setToolTip(p.tooltip)
        if len(widgets) == 2:
            widgets[1].setFixedWidth(84)
            grid.addWidget(widgets[0], row, 0)
            grid.addWidget(widgets[1], row, 1)
        else:
            grid.addWidget(widgets[0], row, 0, 1, 2)
        self._set[p.key](p.default)

    def values(self) -> dict[str, Any]:
        return {k: get() for k, get in self._get.items()}

    def set_values(self, values: dict[str, Any]) -> None:
        for k, v in values.items():
            self._set[k](v)

    def reset(self) -> None:
        for p in self.op.params:
            self._set[p.key](p.default)
