"""Status bar whose message line shortens itself with '…' instead of being cut off.

Left: one line with the last operation ("Erode: … · 2.1 ms · shape=Rect") or a short-lived message.
Right: the permanent fields (Result size, pixel under the cursor, zoom, PSNR). The full text of the
line is always in its tooltip.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QStatusBar, QWidget

from app.elided_label import ElidedLabel


class StatusBar(QStatusBar):
    """`set_last` shows what the last preview/apply did; `showMessage` briefly replaces it on the same line."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.line = ElidedLabel()
        self.line.setObjectName("StatusLine")
        self.addWidget(self.line, 1)
        self._last = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._restore)

    def set_last(self, text: str) -> None:
        self._last = text
        self._restore()

    def showMessage(self, text: str, timeout: int = 0) -> None:  # noqa: N802
        """Show `text` on the message line (shortened if needed); after `timeout` ms the last operation returns."""
        self.line.setText(text)
        if timeout > 0:
            self._timer.start(timeout)
        else:
            self._timer.stop()

    def clearMessage(self) -> None:  # noqa: N802
        self._restore()

    def _restore(self) -> None:
        self._timer.stop()
        self.line.setText(self._last)
