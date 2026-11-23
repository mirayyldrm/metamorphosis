"""The small plot in the Theory dock: a live transfer curve s = T(r) or a kernel / structuring-element grid.

Transfer curves can carry draggable control points (contrast stretching's
(r1, s1) and (r2, s2)); dragging emits `handleMoved(index, r, s)`.
"""

from __future__ import annotations

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from app.theme import ThemeColors

CURVE_COLORS = {"B": "#5B8DEF", "G": "#5DBB63", "R": "#E5534B"}
GRID_VALUES_MAX = 5  # write the numbers into the cells up to 5×5; bigger kernels: hover a cell


class MathPlot(QWidget):
    handleMoved = Signal(int, int, int)  # handle index, r, s

    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._colors = colors
        self._accent = colors.accent
        self.figure = Figure(figsize=(2.4, 2.0), dpi=100)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.canvas.setFixedSize(240, 200)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.canvas)
        self._handles: list[tuple[float, float]] = []
        self._kernel: np.ndarray | None = None
        self._kernel_title = ""
        self._title = None
        self._dragging: int | None = None
        self._last: tuple[str, tuple] | None = None
        self.canvas.mpl_connect("button_press_event", self._press)
        self.canvas.mpl_connect("motion_notify_event", self._motion)
        self.canvas.mpl_connect("button_release_event", self._release)

    # ----- public -----------------------------------------------------------
    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        if self._last:
            getattr(self, self._last[0])(*self._last[1])

    def show_curve(self, curves: dict[str, np.ndarray], accent: str, handles: list[tuple[float, float]] = ()) -> None:
        self._last = ("show_curve", (curves, accent, handles))
        self._kernel = None
        self._accent = accent
        self._handles = list(handles)
        ax = self._axes()
        r = np.arange(256)
        ax.plot([0, 255], [0, 255], color=self._colors.border, linewidth=0.8, linestyle="--")  # identity
        for name, s in curves.items():
            ax.plot(r, s, color=CURVE_COLORS.get(name, accent), linewidth=1.6, label=name or None,
                    drawstyle="steps-post" if _is_step(s) else "default")
        if len(curves) > 1:
            ax.legend(fontsize=7, frameon=False, labelcolor=self._colors.muted, loc="lower right")
        for x, y in self._handles:
            ax.plot([x], [y], marker="o", markersize=8, color=accent, markeredgecolor=self._colors.text)
        ax.set_xlim(0, 255)
        ax.set_ylim(0, 255)
        ax.set_xticks([0, 64, 128, 192, 255])
        ax.set_yticks([0, 64, 128, 192, 255])
        ax.set_xlabel("r (input)", color=self._colors.muted, fontsize=8)
        ax.set_ylabel("s (output)", color=self._colors.muted, fontsize=8)
        ax.set_title("s = T(r)" + ("  · drag the points" if self._handles else ""), color=self._colors.muted, fontsize=8)
        self.figure.subplots_adjust(left=0.19, right=0.96, top=0.88, bottom=0.2)
        self.canvas.draw_idle()

    def show_kernel(self, kernel: np.ndarray, title: str, kind: str = "weights") -> None:
        """kind: "weights" (filter kernel), "se" (structuring element) or "window" (median: no weights).

        Values are written into the cells only up to 5×5; larger kernels are a heat map
        whose values appear when the mouse hovers a cell.
        """
        self._last = ("show_kernel", (kernel, title, kind))
        self._handles = []
        ax = self._axes()
        k = np.asarray(kernel, dtype=np.float64)
        self._kernel, self._kernel_title = (k if kind == "weights" else None), title
        if kind == "window":  # an unweighted neighbourhood: just the cells
            ax.imshow(np.zeros_like(k), cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
            ax.set_xticks(np.arange(-0.5, k.shape[1]), minor=True)
            ax.set_yticks(np.arange(-0.5, k.shape[0]), minor=True)
            ax.grid(which="minor", color=self._colors.muted, linewidth=0.8)
            ax.tick_params(which="minor", length=0)
            vmin = vmax = 0
        else:
            binary = kind == "se"
            signed = k.min() < 0
            lim = float(np.abs(k).max()) or 1.0
            cmap = "Greys" if binary else ("RdBu_r" if signed else "viridis")
            vmin, vmax = (0, 1) if binary else ((-lim, lim) if signed else (0, lim))
            ax.imshow(k, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest")
            if max(k.shape) <= GRID_VALUES_MAX:
                for (y, x), v in np.ndenumerate(k):
                    text = f"{int(v)}" if binary or float(v).is_integer() else f"{v:.3f}".rstrip("0")
                    t = (v - vmin) / ((vmax - vmin) or 1)
                    ax.text(x, y, text, ha="center", va="center", fontsize=8, color=_cell_text_color(t, binary, signed))
        ax.set_xticks([])
        ax.set_yticks([])
        self._title = ax.set_title(title, color=self._colors.muted, fontsize=8)
        self.figure.subplots_adjust(left=0.05, right=0.95, top=0.88, bottom=0.05)
        self.canvas.draw_idle()

    # ----- drawing helpers ----------------------------------------------------
    def _axes(self):
        c = self._colors
        self.figure.clear()
        self.figure.set_facecolor(c.panel)
        ax = self.figure.add_subplot(111)
        ax.set_facecolor(c.panel)
        ax.tick_params(colors=c.muted, labelsize=7, length=2)
        for spine in ax.spines.values():
            spine.set_color(c.border)
        return ax

    # ----- dragging -------------------------------------------------------------
    def _nearest(self, event) -> int | None:
        if event.inaxes is None or event.xdata is None or not self._handles:
            return None
        dists = [np.hypot(event.xdata - x, event.ydata - y) for x, y in self._handles]
        i = int(np.argmin(dists))
        return i if dists[i] < 14 else None

    def _press(self, event) -> None:
        self._dragging = self._nearest(event)

    def _motion(self, event) -> None:
        if self._dragging is None and self._kernel is not None:
            self._hover_kernel(event)
            return
        if self._dragging is None or event.inaxes is None or event.xdata is None:
            return
        r = int(np.clip(round(event.xdata), 0, 255))
        s = int(np.clip(round(event.ydata), 0, 255))
        self.handleMoved.emit(self._dragging, r, s)

    def _release(self, _event) -> None:
        self._dragging = None

    def _hover_kernel(self, event) -> None:
        """Show the weight under the mouse in the title (big kernels have no numbers in the cells)."""
        k = self._kernel
        text = self._kernel_title
        if event.inaxes is not None and event.xdata is not None:
            x, y = int(round(event.xdata)), int(round(event.ydata))
            if 0 <= y < k.shape[0] and 0 <= x < k.shape[1]:
                text = f"{self._kernel_title}   ·   [{y}, {x}] = {k[y, x]:.4g}"
        if text != self._title.get_text():
            self._title.set_text(text)
            self.canvas.draw_idle()


def _is_step(s: np.ndarray) -> bool:
    """Few distinct output levels (quantization, threshold, bit planes): draw as a staircase."""
    return len(np.unique(s)) <= 32


def _cell_text_color(t: float, binary: bool, signed: bool) -> str:
    """White text on dark cells. t is the cell value scaled to 0–1 within the color map."""
    if binary:          # Greys: 1 = black cell
        dark = t > 0.55
    elif signed:        # RdBu: both ends are dark, the middle (0) is light
        dark = abs(t - 0.5) > 0.3
    else:               # viridis: low values are dark
        dark = t < 0.5
    return "white" if dark else "black"
