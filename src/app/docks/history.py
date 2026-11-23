"""History dock: every step of the Result timeline; click an entry to jump back (or forward) to it."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from app.theme import ThemeColors
from core.state import HistoryEntry


class HistoryPanel(QWidget):
    jumpRequested = Signal(int)

    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TheoryPanel")
        self._colors = colors
        self.list = QListWidget()
        self.list.setObjectName("HistoryList")
        self.list.itemClicked.connect(lambda item: self.jumpRequested.emit(self.list.row(item)))
        hint = QLabel("Click a step to go back to it. Steps after the current one can be redone until "
                      "you apply something new.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.addWidget(self.list, 1)
        lay.addWidget(hint)
        self._entries: list[HistoryEntry] = []
        self._index = -1

    def set_entries(self, entries: list[HistoryEntry], index: int) -> None:
        self._entries, self._index = entries, index
        self._render()

    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        self._render()

    def _render(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for i, e in enumerate(self._entries):
            ms = f"   · {e.ms:.1f} ms" if e.ms else ""
            item = QListWidgetItem(f"{i + 1:>2}.  {e.label}{ms}")
            if i > self._index:
                item.setForeground(QColor(self._colors.muted))  # the redo part
            if i == self._index:
                f = QFont(item.font())
                f.setBold(True)
                item.setFont(f)
            self.list.addItem(item)
        if 0 <= self._index < self.list.count():
            self.list.setCurrentRow(self._index)
            self.list.scrollToItem(self.list.item(self._index))
        self.list.blockSignals(False)
