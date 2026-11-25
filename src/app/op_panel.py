"""Left panel: search, the operations tree (Required A–F, Labs) and the parameter area.

Everything here is generated from the registry: sections become tree headers
with their painter's accent stripe, and each Param becomes a control.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSplitter,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from app.op_tree import GROUPS, ROLE_ID, ROLE_KIND, OpTree, TreeDelegate
from app.param_form import ParamForm
from app.theme import ThemeColors, accent_rules
from core import registry as R
from core.registry import Operation


class OperationPanel(QWidget):
    """The whole left column."""

    opSelected = Signal(object)            # Operation
    paramsEdited = Signal(object, dict)    # Operation, values: any control changed
    instantTriggered = Signal(object)      # Operation
    previewRequested = Signal(object, dict)
    applyRequested = Signal(object, dict)
    cancelRequested = Signal()
    startFromOriginal = Signal()

    def __init__(self, colors: ThemeColors, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SidePanel")
        self._colors = colors
        self._op: Operation | None = None
        self._form: ParamForm | None = None
        self._applied: dict[str, Any] = {}  # the controls' values at selection or the last Apply (Cancel restores them)
        self._has_image = False
        self._image_size: tuple[int, int] | None = None
        self._dirty = False

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search operations   Ctrl+K")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)

        self.tree = OpTree()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(0)
        self.tree.setRootIsDecorated(False)
        self.tree.setMouseTracking(True)
        self.tree.setItemDelegate(TreeDelegate(lambda: self._colors, self.tree))
        self.tree.itemClicked.connect(self._clicked)
        self.tree.returnPressed.connect(lambda it: self._clicked(it, 0))
        self.tree.currentItemChanged.connect(self._current_changed)
        self._populate()

        caption = QLabel("PARAMETERS")
        caption.setObjectName("SectionLabel")
        self.op_title = QLabel("No operation selected")
        self.op_title.setObjectName("OpTitle")
        self.op_title.setWordWrap(True)
        self.hint = QLabel("Pick an operation from the list above.")
        self.hint.setObjectName("Muted")
        self.hint.setWordWrap(True)
        self.form_host = QVBoxLayout()
        self.form_host.setContentsMargins(0, 4, 0, 0)

        self.live = QCheckBox("Live preview")
        self.live.setChecked(True)
        self.live.setToolTip("Recompute the Result as you move a control (debounced ~100 ms)")
        self.live.toggled.connect(self._live_toggled)
        self.reset_btn = QPushButton("Reset params")
        self.reset_btn.setToolTip("Restore this operation's default parameters")
        self.reset_btn.clicked.connect(self._reset_params)
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.setToolTip("Show the effect in the Result panel without committing it")
        self.preview_btn.clicked.connect(self._request_preview)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setToolTip("Discard the preview and keep the previous Result")
        self.cancel_btn.clicked.connect(self._cancel)
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setProperty("primary", True)
        self.apply_btn.setToolTip("Commit this operation to the Result")
        self.apply_btn.clicked.connect(self._apply)

        # Parameters scroll (long forms like Contrast Stretching); the action buttons stay visible below.
        self.params_box = QWidget()
        pb = QVBoxLayout(self.params_box)
        pb.setContentsMargins(14, 10, 14, 6)
        pb.setSpacing(6)
        pb.addWidget(caption)
        pb.addWidget(self.op_title)
        pb.addWidget(self.hint)
        pb.addLayout(self.form_host)
        row1 = QHBoxLayout()
        row1.addWidget(self.live)
        row1.addStretch(1)
        row1.addWidget(self.reset_btn)
        pb.addLayout(row1)
        pb.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self.params_box)
        # Operations chain on the Result: say so above Apply, with a one-click way back to the Original.
        self.chain_notice = QWidget()
        self.chain_notice.setObjectName("ChainNotice")
        notice = QHBoxLayout(self.chain_notice)
        notice.setContentsMargins(14, 6, 14, 0)
        self.chain_text = QLabel("")
        self.chain_text.setObjectName("Muted")
        self.chain_text.setWordWrap(True)
        start = QPushButton("↺ Start from Original")
        start.setToolTip("Go back to the Original first (like Reset; Ctrl+Z undoes it)")
        start.clicked.connect(self.startFromOriginal)
        notice.addWidget(self.chain_text, 1)
        notice.addWidget(start)
        self.chain_notice.setVisible(False)
        self._chain_steps = 0
        # What the last run found (T, a count) and tips ("threshold first"): kept here, not only in the status bar.
        self.note = QLabel("")
        self.note.setObjectName("ResultNote")
        self.note.setWordWrap(True)
        self.note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.note.setVisible(False)
        note_box = QVBoxLayout()
        note_box.setContentsMargins(14, 6, 14, 0)
        note_box.addWidget(self.note)
        buttons = QWidget()
        row2 = QHBoxLayout(buttons)
        row2.setContentsMargins(14, 6, 14, 12)
        row2.addWidget(self.preview_btn)
        row2.addStretch(1)
        row2.addWidget(self.cancel_btn)
        row2.addWidget(self.apply_btn)

        top = QVBoxLayout()
        top.setContentsMargins(10, 10, 10, 4)
        top.addWidget(self.search)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addLayout(top)
        split = QSplitter(Qt.Orientation.Vertical)  # drag the divider to give the tree or the form more room
        split.setChildrenCollapsible(False)
        split.setObjectName("SideSplit")
        split.addWidget(self.tree)
        split.addWidget(scroll)
        split.setStretchFactor(0, 2)  # a bit more room for the parameters than for the list
        split.setStretchFactor(1, 3)
        lay.addWidget(split, 1)
        lay.addLayout(note_box)
        lay.addWidget(self.chain_notice)
        lay.addWidget(buttons)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(100)
        self._debounce.timeout.connect(self._request_preview)
        self.set_colors(colors)
        self._refresh_buttons()

    # ----- tree -------------------------------------------------------------
    def _populate(self) -> None:
        self.tree.clear()
        for group_id, caption in GROUPS:
            g = QTreeWidgetItem([caption])
            g.setData(0, ROLE_KIND, "group")
            g.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.tree.addTopLevelItem(g)
            for sec in (s for s in R.SECTIONS if s.group == group_id):
                s_item = QTreeWidgetItem([sec.title])
                s_item.setData(0, ROLE_KIND, "section")
                s_item.setData(0, ROLE_ID, sec.id)
                s_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                s_item.setToolTip(0, f"{sec.chapter} · {sec.painter}" + (f"\n{sec.tagline}" if sec.tagline else ""))
                g.addChild(s_item)
                for op in R.by_section(sec.id):
                    o = QTreeWidgetItem([op.name])
                    o.setData(0, ROLE_KIND, "op")
                    o.setData(0, ROLE_ID, op.id)
                    o.setToolTip(0, op.tooltip or op.summary)
                    s_item.addChild(o)
            g.setExpanded(True)
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                g.child(j).setExpanded(g.child(j).childCount() > 0)

    def _filter(self, text: str) -> None:
        q = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            any_group = False
            for j in range(g.childCount()):
                s_item = g.child(j)
                sec = R.section(s_item.data(0, ROLE_ID))
                sec_hit = q in sec.title.lower() or q in sec.painter.lower()
                any_sec = False
                for k in range(s_item.childCount()):
                    o = s_item.child(k)
                    op = R.get(o.data(0, ROLE_ID))
                    hit = not q or sec_hit or q in op.name.lower() or q in op.id.lower()
                    o.setHidden(not hit)
                    any_sec |= hit
                s_item.setHidden(bool(q) and not (any_sec or sec_hit))
                if q and any_sec:
                    s_item.setExpanded(True)
                any_group |= not s_item.isHidden()
            g.setHidden(not any_group)

    def focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    def _clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        kind = item.data(0, ROLE_KIND)
        if kind == "section":
            item.setExpanded(not item.isExpanded())
        elif kind == "op":
            op = R.get(item.data(0, ROLE_ID))
            if op.instant and self._has_image:
                self.instantTriggered.emit(op)

    def _current_changed(self, item: QTreeWidgetItem | None, _prev) -> None:
        if item is None or item.data(0, ROLE_KIND) != "op":
            return
        self.select_op(R.get(item.data(0, ROLE_ID)))

    def select_op(self, op: Operation) -> None:
        """Show `op`'s controls (also used by tests and the screenshot tool)."""
        if self._dirty:
            self._cancel()
        self._op = op
        self.set_note("")
        if self._form is not None:
            self._form.setParent(None)
            self._form.deleteLater()
            self._form = None
        self.op_title.setText(op.name)
        if op.instant:
            self.hint.setText("No parameters — applied on click. Click again (or press Apply) to apply once more.")
        else:
            self.hint.setText(op.tooltip or "Adjust the parameters; the Result updates live.")
            self._form = ParamForm(op, self._image_size)
            self._form.changed.connect(self._params_changed)
            self.form_host.addWidget(self._form)
            self._applied = self._form.values()
        self._sync_tree_selection(op)
        self._apply_local_style()
        self._refresh_buttons()
        self.opSelected.emit(op)

    def _sync_tree_selection(self, op: Operation) -> None:
        it = self.tree.currentItem()
        if it is not None and it.data(0, ROLE_ID) == op.id:
            return
        for item in self.tree.findItems(op.name, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive):
            if item.data(0, ROLE_ID) == op.id:
                self.tree.blockSignals(True)
                self.tree.setCurrentItem(item)
                self.tree.blockSignals(False)

    # ----- parameters -------------------------------------------------------
    def params(self) -> dict[str, Any]:
        return self._form.values() if self._form else {}

    def set_params(self, values: dict[str, Any]) -> None:
        if self._form:
            self._form.set_values(values)

    def show_found(self, found: dict[str, Any], note: str = "") -> None:
        if self._form is not None and found:
            self._form.show_found(found, note)

    def _params_changed(self, values: dict) -> None:
        self.paramsEdited.emit(self._op, values)
        self._dirty = True
        self._refresh_buttons()
        if self.live.isChecked() and self._has_image:
            self._debounce.start()

    def _request_preview(self) -> None:
        if self._op is not None and not self._op.instant and self._has_image:
            self._dirty = True
            self._refresh_buttons()
            self.previewRequested.emit(self._op, self.params())

    def _reset_params(self) -> None:
        if self._form:
            self._form.reset()

    def _live_toggled(self, on: bool) -> None:
        self._refresh_buttons()
        if on and self._dirty:
            self._request_preview()

    def _apply(self) -> None:
        if self._op is None or not self._has_image:
            return
        if self._op.instant:
            self.instantTriggered.emit(self._op)
        else:
            self._debounce.stop()
            self._applied = self.params()
            self.applyRequested.emit(self._op, self._applied)
            self._dirty = False
        self._refresh_buttons()

    def _cancel(self) -> None:
        """Drop the preview and put the controls back where they were (nothing is added to History)."""
        self._debounce.stop()
        self._dirty = False
        if self._form is not None and self._applied:
            self._form.blockSignals(True)  # restoring the values must not start a new preview
            self._form.set_values(self._applied)
            self._form.blockSignals(False)
            self.paramsEdited.emit(self._op, self.params())
        self.cancelRequested.emit()
        self._refresh_buttons()

    # ----- state ------------------------------------------------------------
    def set_image_loaded(self, loaded: bool) -> None:
        self._has_image = loaded
        self._dirty = False
        self.set_note("")
        self._refresh_buttons()

    def set_note(self, text: str) -> None:
        """Show what the last preview/apply found and any tips (empty hides the note)."""
        self.note.setText(text)
        self.note.setToolTip(text)
        self.note.setVisible(bool(text))

    def set_chain(self, steps: int) -> None:
        """Number of steps since the Original: the next operation applies on top of them."""
        self._chain_steps = steps
        self.chain_text.setText(f"Applies to the current Result ({steps} step{'s' if steps != 1 else ''})")
        self._refresh_buttons()

    def set_image_size(self, size: tuple[int, int] | None) -> None:
        """(width, height) of the current Result, for image-dependent ranges such as translation."""
        self._image_size = size
        if self._form is not None and size:
            self._form.set_image_size(*size)

    def _refresh_buttons(self) -> None:
        op, img = self._op, self._has_image
        parametric = op is not None and not op.instant
        if self._form:
            self._form.setEnabled(img)
        self.live.setVisible(parametric)
        self.reset_btn.setVisible(parametric)
        self.preview_btn.setVisible(parametric and not self.live.isChecked())
        self.preview_btn.setEnabled(img)
        self.reset_btn.setEnabled(img)
        self.apply_btn.setEnabled(img and op is not None)
        self.cancel_btn.setVisible(parametric)
        self.chain_notice.setVisible(img and op is not None and self._chain_steps > 0)
        self.cancel_btn.setEnabled(img and parametric and self._dirty)

    def set_colors(self, colors: ThemeColors) -> None:
        self._colors = colors
        self.tree.viewport().update()
        self._apply_local_style()

    def _apply_local_style(self) -> None:
        """Slider fill and Apply button take the selected operation's section accent."""
        accent = R.section(self._op.section).accent if self._op else self._colors.accent
        self.setStyleSheet(accent_rules(accent) + f"#SideSplit::handle {{ background: {self._colors.border}; height: 1px; }}")
