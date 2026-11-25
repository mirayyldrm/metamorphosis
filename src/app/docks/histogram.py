"""Histogram dock: the histogram of the active panel (or both), optional CDF, statistics and a T marker."""

from __future__ import annotations

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from app.theme import ThemeColors
from ops.histogram import histogram, stats

SOURCES = ("Active panel", "Original", "Result", "Original + Result")
X_MARGIN = 6        # gray levels of empty space left of 0 and right of 255
SPARSE_LEVELS = 16  # at most this many distinct levels: draw bars instead of a curve
CHANNEL_COLORS = {"B": "#5B8DEF", "G": "#5DBB63", "R": "#E5534B"}


def _luminance(img: np.ndarray) -> np.ndarray:
    """Y = 0.299 R + 0.587 G + 0.114 B as uint8 (OpenCV's grayscale weights)."""
    y = 0.114 * img[..., 0] + 0.587 * img[..., 1] + 0.299 * img[..., 2]
    return np.clip(np.round(y), 0, 255).astype(np.uint8)


def _cdf(img: np.ndarray) -> np.ndarray:
    """Cumulative histogram in % of the intensity (luminance for color images)."""
    gray = img if img.ndim == 2 else _luminance(img)
    counts = np.bincount(gray.ravel(), minlength=256)
    return 100.0 * np.cumsum(counts) / gray.size


class HistogramPanel(QWidget):
    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TheoryPanel")
        self._colors = colors
        self._original: np.ndarray | None = None
        self._result: np.ndarray | None = None
        self._active = "result"
        self._overlay: np.ndarray | None = None
        self._marker: float | None = None
        self._span: tuple[int, int] | None = None

        self.source = QComboBox()
        self.source.addItems(SOURCES)
        self.source.setToolTip("Which panel's histogram to show; Active panel follows the panel you click")
        self.source.currentTextChanged.connect(lambda _: self._redraw())
        self.cdf = QCheckBox("CDF")
        self.cdf.setToolTip("Overlay the cumulative distribution (right axis, %)")
        self.cdf.toggled.connect(lambda _: self._redraw())
        self.stats = QLabel("")
        self.stats.setObjectName("Muted")
        row = QHBoxLayout()
        row.addWidget(self.source)
        row.addWidget(self.cdf)
        row.addStretch(1)

        self.figure = Figure(figsize=(3, 1.6), dpi=100)  # small size hint: the dock decides the size
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.canvas.setMinimumSize(240, 120)
        self.ax = self.figure.add_subplot(111)
        self.ax2 = self.ax.twinx()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(4)
        lay.addLayout(row)
        lay.addWidget(self.canvas, 1)
        lay.addWidget(self.stats)
        self._redraw()

    # ----- inputs -----------------------------------------------------------
    def set_images(self, original: np.ndarray | None, result: np.ndarray | None) -> None:
        self._original, self._result = original, result
        self._redraw()

    def set_active(self, which: str) -> None:
        self._active = which
        if self.source.currentText() == SOURCES[0]:
            self._redraw()

    def set_overlay(self, img: np.ndarray | None, marker: float | None = None,
                    span: tuple[int, int] | None = None) -> None:
        """Show `img` (the gray input of a threshold or a slicing) with T as a line or [A, B] shaded.

        None returns to the normal view.
        """
        if img is None and self._overlay is None:
            return
        self._overlay, self._marker, self._span = img, marker, span
        self.source.setEnabled(img is None)
        self._redraw()

    def set_compare(self, on: bool) -> None:
        """Show Original + Result with the CDF (used by histogram equalization)."""
        self.source.setCurrentText(SOURCES[3] if on else SOURCES[0])
        self.cdf.setChecked(on)

    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        self._redraw()

    # ----- drawing ----------------------------------------------------------
    def _series(self) -> list[tuple[str, np.ndarray, bool]]:
        """[(label, image, is_secondary)] to plot."""
        if self._overlay is not None:
            return [("Input", self._overlay, False)]  # the gray image the op thresholded or sliced
        src = self.source.currentText()
        if src == SOURCES[3]:
            out = [("Original", self._original, True), ("Result", self._result, False)]
        elif src == SOURCES[1] or (src == SOURCES[0] and self._active == "original"):
            out = [("Original", self._original, False)]
        else:
            out = [("Result", self._result, False)]
        return [(n, img, sec) for n, img, sec in out if img is not None]

    def _redraw(self) -> None:
        c = self._colors
        fig, ax, ax2 = self.figure, self.ax, self.ax2
        fig.set_facecolor(c.panel)
        ax.clear()
        ax2.clear()
        for a in (ax, ax2):
            a.set_facecolor(c.panel)
            a.tick_params(colors=c.muted, labelsize=8, length=3)
            for spine in a.spines.values():
                spine.set_color(c.border)
        ax.set_xlim(-X_MARGIN, 255 + X_MARGIN)  # room on both sides: bars at 0 and 255 stay visible
        ax.set_ylabel("% of pixels", color=c.muted, fontsize=8)
        series = self._series()
        compare = len(series) > 1
        x = np.arange(256)
        for label, img, secondary in series:
            # Comparing two images: one luminance curve each, otherwise six color curves get unreadable.
            shown = _luminance(img) if compare and img.ndim == 3 else img
            for name, h in histogram(shown):
                color = c.text if name == "gray" else CHANNEL_COLORS[name]
                style = dict(linewidth=1.0, alpha=0.55, linestyle="--") if secondary else dict(linewidth=1.2)
                legend = label if compare or self._overlay is not None else name
                levels = np.flatnonzero(h)
                if len(levels) <= SPARSE_LEVELS:  # binary / quantized: real bars, a thin line would vanish
                    ax.bar(levels, h[levels], width=4, color=color, alpha=0.5 if secondary else 0.9, label=legend)
                    continue
                ax.plot(x, h, color=color, label=legend, **style)
                if name == "gray" and not secondary and not compare:
                    ax.fill_between(x, h, color=color, alpha=0.18, linewidth=0)
        ax.set_ylim(bottom=0)
        ax2.set_visible(self.cdf.isChecked() and bool(series))
        if self.cdf.isChecked():
            for label, img, secondary in series:
                ax2.plot(x, _cdf(img), color=c.accent, linewidth=1.2, linestyle=":" if secondary else "-")
            ax2.set_ylim(0, 100)
            ax2.yaxis.tick_right()
            ax2.yaxis.set_label_position("right")  # clear() moved it back to the left
            ax2.set_ylabel("CDF %", color=c.muted, fontsize=8)
        if self._marker is not None and series:
            ax.axvline(self._marker, color=c.accent, linewidth=1.5)
            ax.text(self._marker + 3, ax.get_ylim()[1] * 0.9, f"T = {self._marker:.1f}", color=c.accent, fontsize=8)
        if self._span is not None and series:
            a, b = self._span
            share = 100.0 * np.count_nonzero((series[0][1] >= a) & (series[0][1] <= b)) / series[0][1].size
            ax.axvspan(a - 0.5, b + 0.5, color=c.accent, alpha=0.22, linewidth=0)
            ax.text((a + b) / 2, ax.get_ylim()[1] * 0.9, f"[{a}, {b}]: {share:.1f} %", color=c.text, fontsize=8,
                    ha="center")
        if compare or (series and series[0][1].ndim == 3) or self._overlay is not None:
            ax.legend(fontsize=7, frameon=False, labelcolor=c.muted, loc="upper left" if self.cdf.isChecked() else "upper right")
        fig.subplots_adjust(left=0.1, right=0.9 if self.cdf.isChecked() else 0.97, top=0.95, bottom=0.14)
        self.canvas.draw_idle()
        self._update_stats(series)

    def _update_stats(self, series: list[tuple[str, np.ndarray, bool]]) -> None:
        if not series:
            self.stats.setText("Open an image to see its histogram.")
            return
        label, img, _ = series[-1]
        s = stats(img)
        what = "luminance" if img.ndim == 3 else "gray"
        self.stats.setText(f"{label} ({what}) · min {s['min']:.0f} · max {s['max']:.0f} · mean {s['mean']:.1f} · "
                           f"std {s['std']:.1f} · entropy {s['entropy']:.2f} bits")
