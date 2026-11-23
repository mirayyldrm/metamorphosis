"""Operations tree widgets: item roles, the painting delegate and the tree itself."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QTreeWidget, QTreeWidgetItem

from app.theme import ThemeColors
from core import registry as R

ROLE_KIND = Qt.ItemDataRole.UserRole + 1   # "group" | "section" | "op"
ROLE_ID = Qt.ItemDataRole.UserRole + 2     # section id or op id
GROUPS = (("required", "REQUIRED  (A–F)"), ("labs", "LABS"))


class TreeDelegate(QStyledItemDelegate):
    """Paints group captions, section headers with an accent stripe, and op rows."""

    def __init__(self, colors: Callable[[], ThemeColors], parent=None) -> None:
        super().__init__(parent)
        self._colors = colors

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        kind = index.data(ROLE_KIND)
        if kind == "section" and R.section(index.data(ROLE_ID)).tagline:
            return QSize(option.rect.width(), 46)  # title + tagline
        return QSize(option.rect.width(), {"group": 34, "section": 30}.get(kind, 26))

    def paint(self, p: QPainter, option, index) -> None:
        c = self._colors()
        kind, key = index.data(ROLE_KIND), index.data(ROLE_ID)
        r = option.rect
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(option.font)
        if kind == "group":
            font.setPixelSize(11)
            font.setBold(True)
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
            p.setFont(font)
            p.setPen(QColor(c.muted))
            p.drawText(r.adjusted(12, 8, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, index.data())
        elif kind == "section":
            sec = R.section(key)
            hovered = option.state & QStyle.StateFlag.State_MouseOver
            if hovered:
                p.fillRect(r.adjusted(6, 1, -6, -1), QColor(c.hover))
            p.fillRect(QRect(r.left() + 8, r.top() + 6, 4, r.height() - 12), QColor(sec.accent))
            has_children = index.model().hasChildren(index)
            expanded = option.state & QStyle.StateFlag.State_Open
            font.setBold(True)
            p.setFont(font)
            p.setPen(QColor(c.text))
            if sec.tagline:  # Lab title with Miray's tagline underneath
                p.drawText(r.adjusted(20, 5, -28, -r.height() // 2), Qt.AlignmentFlag.AlignVCenter, sec.title)
                tag = QFont(option.font)
                tag.setItalic(True)
                tag.setPixelSize(11)
                p.setFont(tag)
                p.setPen(QColor(c.muted))
                p.drawText(r.adjusted(20, r.height() // 2 - 2, -28, -4), Qt.AlignmentFlag.AlignVCenter, sec.tagline)
            else:
                p.drawText(r.adjusted(20, 0, -28, 0), Qt.AlignmentFlag.AlignVCenter, sec.title)
            if has_children:
                p.setPen(QColor(c.muted))
                p.drawText(r.adjusted(0, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                           "▾" if expanded else "▸")
        else:
            sec = R.section(R.get(key).section)
            box = r.adjusted(14, 1, -6, -1)
            if option.state & QStyle.StateFlag.State_Selected:
                p.fillRect(box, rgba_to_qcolor(sec.accent, 0.24))
                p.fillRect(QRect(box.left(), box.top(), 3, box.height()), QColor(sec.accent))
            elif option.state & QStyle.StateFlag.State_MouseOver:
                p.fillRect(box, QColor(c.hover))
            disabled = not (index.flags() & Qt.ItemFlag.ItemIsEnabled)
            p.setFont(font)
            p.setPen(QColor(c.muted if disabled else c.text))
            p.drawText(box.adjusted(16, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, index.data())
        p.restore()


def rgba_to_qcolor(hex_color: str, alpha: float) -> QColor:
    col = QColor(hex_color)
    col.setAlphaF(alpha)
    return col


class OpTree(QTreeWidget):
    """Tree that also reports Enter on an item (to apply instant operations from the keyboard)."""

    returnPressed = Signal(QTreeWidgetItem)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentItem() is not None:
            self.returnPressed.emit(self.currentItem())
            return
        super().keyPressEvent(event)
