"""Compare tools for the main window: side by side, split (wipe) and difference views, plus PSNR/MSE.

`_show_result()` is the one place that decides what the Result panel shows.
"""

from __future__ import annotations

import cv2
import numpy as np

from core.quality import quality_text

VIEW_MODES = ("Side by side", "Split (wipe)", "Difference |O − R|")


def aligned(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Both images with the same channels (color if either is color), or None if their sizes differ."""
    if a.shape[:2] != b.shape[:2]:
        return None
    if a.ndim == b.ndim:
        return a, b
    to_color = lambda x: x if x.ndim == 3 else cv2.cvtColor(x, cv2.COLOR_GRAY2BGR)  # noqa: E731
    return to_color(a), to_color(b)


def wipe(original: np.ndarray, result: np.ndarray, x: int) -> np.ndarray:
    """Original left of column x, Result right of it."""
    out = result.copy()
    out[:, :x] = original[:, :x]
    return out


class CompareMixin:
    view_mode = VIEW_MODES[0]

    def set_view_mode(self, mode: str) -> None:
        self.view_mode = mode
        split = mode == VIEW_MODES[1]
        self.original_panel.setVisible(not split)          # the wipe shows both images in one panel
        self.result_panel.split_slider.setVisible(split)
        if self.view_combo.currentText() != mode:
            self.view_combo.setCurrentText(mode)
        self._show_result()
        self.view_sync.fit_all()

    def _show_result(self) -> None:
        """Draw the Result panel for the current view mode and update the quality readout."""
        img = self.shown_result()
        panel = self.result_panel
        panel.view.set_divider(None)
        panel.set_title(None)
        if img is None:
            panel.set_image(None)
            self.sb_quality.setText("")
            return
        display = img
        if self.view_mode != VIEW_MODES[0]:
            pair = aligned(self.state.original, img)
            if pair is None:
                self.statusBar().showMessage(f"{self.view_mode} needs Original and Result of the same size; "
                                             "showing the Result.", 5000)
            elif self.view_mode == VIEW_MODES[1]:
                x = round(pair[0].shape[1] * panel.split_slider.value() / 100)
                display = wipe(*pair, x)
                panel.view.set_divider(x)
                panel.set_title("Original  |  Result")
            else:
                display = cv2.absdiff(*pair)
                panel.set_title("|Original − Result|")
        panel.set_image(display)
        self.sb_quality.setText(quality_text(self.state.original, img))
