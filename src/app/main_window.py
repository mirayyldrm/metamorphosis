"""Main window: menus, toolbar, the two image panels, the operations column and the docks."""

from __future__ import annotations

import logging
import platform
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QLocale, QSettings, Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QDockWidget, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox, QSizePolicy,
                               QTabWidget, QVBoxLayout, QWidget)

from app import theme
from app.docks.theory import TheoryPanel, placeholder
from app.empty_state import empty_state, result_placeholder
from app.file_actions import FileActionsMixin
from app.icon import app_icon, draw_strip
from app.image_view import ImagePanel, ViewSync
from app.op_panel import OperationPanel
from core import registry as R
from core.registry import Operation, OpResult
from core.samples import SAMPLES, load_sample
from core.state import ImageState
from core.utils import channel_name, pixel_text

APP_NAME = "Metamorphosis"
APP_TITLE = "Metamorphosis — COMP 4360 Image Lab"
log = logging.getLogger(__name__)


class MainWindow(FileActionsMixin, QMainWindow):
    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        locale = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
        QLocale.setDefault(locale)  # "0.50", not the system's "0,50"
        self.settings = settings or QSettings()
        self.state = ImageState()
        self._preview: tuple[Operation, dict, OpResult] | None = None
        self._save_path: Path | None = None
        self.colors = theme.THEMES.get(str(self.settings.value("theme", "dark")), theme.DARK)
        theme.apply_theme(QApplication.instance(), self.colors)  # before building widgets

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)
        self.setAcceptDrops(True)
        self.setDockNestingEnabled(True)

        self._build_actions()
        self._build_panels()
        self._build_docks()
        self._build_menus()
        self._build_toolbar()
        self._build_statusbar()
        self._set_active(self.result_panel)
        self._update_enabled()

    # ----- construction -----------------------------------------------------
    def _action(self, text: str, slot, shortcut=None, tip: str = "") -> QAction:
        a = QAction(text, self)
        if shortcut is not None:
            a.setShortcuts(shortcut if isinstance(shortcut, list) else [QKeySequence(shortcut)])
        a.setToolTip(tip or text)
        a.setStatusTip(tip)
        a.triggered.connect(slot)
        return a

    def _build_actions(self) -> None:
        self.act_open = self._action("Open…", self.open_dialog, QKeySequence.StandardKey.Open, "Open an image (Ctrl+O)")
        self.act_save = self._action("Save Result", self.save, QKeySequence.StandardKey.Save, "Save the Result (Ctrl+S)")
        self.act_save_as = self._action("Save Result As…", self.save_as, "Ctrl+Shift+S", "Save the Result under a new name")
        self.act_exit = self._action("Exit", self.close, QKeySequence.StandardKey.Quit)
        self.act_undo = self._action("Undo", lambda: None, QKeySequence.StandardKey.Undo, "Undo (Ctrl+Z) — arrives in Phase 1")
        self.act_redo = self._action("Redo", lambda: None, [QKeySequence("Ctrl+Shift+Z"), QKeySequence("Ctrl+Y")],
                                     "Redo (Ctrl+Shift+Z / Ctrl+Y) — arrives in Phase 1")
        self.act_undo.setEnabled(False)
        self.act_redo.setEnabled(False)
        self.act_reset = self._action("Reset to Original", self.reset, "Ctrl+R", "Reset the Result to the Original (Ctrl+R)")
        self.act_fit = self._action("Fit to Window", self.fit, "F", "Fit both images to their panels (F)")
        self.act_100 = self._action("Actual Size (100 %)", self.actual_size, "1", "Show pixels 1:1 (1)")
        self.act_about = self._action(f"About {APP_NAME}", self.about)
        self.act_sync = self._action("Sync Zoom && Pan", self._toggle_sync,
                                     tip="Keep Original and Result at the same zoom and position")
        self.act_sync.setCheckable(True)
        self.act_sync.setChecked(str(self.settings.value("sync_views", "true")) == "true")
        self.act_sync.setIconText("Sync")
        for act, short in ((self.act_open, "Open"), (self.act_save, "Save"), (self.act_reset, "Reset"),
                           (self.act_fit, "Fit"), (self.act_100, "100 %")):
            act.setIconText(short)  # toolbar label; menus keep the full text
        self.theme_group = QActionGroup(self)
        self.act_dark = self._action("Dark (Gallery)", lambda: self.set_theme("dark"))
        self.act_light = self._action("Light (Gallery)", lambda: self.set_theme("light"))
        for a in (self.act_dark, self.act_light):
            a.setCheckable(True)
            self.theme_group.addAction(a)
        (self.act_dark if self.colors.key == "dark" else self.act_light).setChecked(True)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: self.op_panel.focus_search())

    def _samples_menu(self) -> QMenu:
        menu = QMenu("Open Sample", self)
        for s in SAMPLES:
            a = menu.addAction(s.title)
            a.setToolTip(s.description)
            a.triggered.connect(lambda _=False, k=s.key: self.load_sample(k))
        menu.setToolTipsVisible(True)
        return menu

    def _build_panels(self) -> None:
        self.original_panel = ImagePanel("Original", empty_state(self.open_dialog, self._samples_menu()))
        self.result_panel = ImagePanel("Result", result_placeholder())
        for panel in (self.original_panel, self.result_panel):
            panel.activated.connect(lambda p=panel: self._set_active(p))
            panel.view.hovered.connect(self._hovered)
            panel.view.zoomChanged.connect(self._zoom_changed)
        self.view_sync = ViewSync((self.original_panel.view, self.result_panel.view), self)
        self.view_sync.set_enabled(self.act_sync.isChecked())
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(6, 6, 6, 0)
        row.setSpacing(6)
        row.addWidget(self.original_panel, 1)  # equal stretch: always 50/50
        row.addWidget(self.result_panel, 1)
        self.setCentralWidget(host)

    def _dock(self, title: str, name: str, widget: QWidget) -> QDockWidget:
        d = QDockWidget(title, self)
        d.setObjectName(name)
        d.setWidget(widget)
        return d

    def _build_docks(self) -> None:
        self.op_panel = OperationPanel(self.colors)
        self.op_panel.opSelected.connect(self._op_selected)
        self.op_panel.instantTriggered.connect(self.apply_instant)
        self.op_panel.previewRequested.connect(self.preview)
        self.op_panel.applyRequested.connect(self.apply)
        self.op_panel.cancelRequested.connect(self.cancel_preview)
        ops = self._dock("Operations", "OperationsDock", self.op_panel)
        ops.setTitleBarWidget(QWidget())
        ops.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        ops.setMinimumWidth(290)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, ops)
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)

        self.theory = TheoryPanel(self.colors)
        # Our own QTabWidgets instead of QMainWindow.tabifyDockWidget: Qt 6.12 leaves a stale
        # tab bar painted over the content when two tabified groups share the bottom area.
        self.analysis_tabs = QTabWidget()
        self.analysis_tabs.setDocumentMode(True)
        self.analysis_tabs.addTab(placeholder("The histogram of the active panel appears here."), "Histogram")
        self.analysis_tabs.addTab(placeholder("Pixel values of both panels under the cursor appear here."),
                                  "Pixel Inspector")
        self.lesson_tabs = QTabWidget()
        self.lesson_tabs.setDocumentMode(True)
        self.lesson_tabs.addTab(self.theory, "Theory")
        self.lesson_tabs.addTab(placeholder("Applied operations are listed here."), "History")
        self.dock_analysis = self._dock("Histogram && Pixel Inspector", "AnalysisDock", self.analysis_tabs)
        self.dock_lesson = self._dock("Theory && History", "LessonDock", self.lesson_tabs)
        for d in (self.dock_analysis, self.dock_lesson):
            d.setTitleBarWidget(QWidget())  # the tabs are the header; no duplicate title
            d.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.dock_analysis)
        self.splitDockWidget(self.dock_analysis, self.dock_lesson, Qt.Orientation.Horizontal)
        self.resizeDocks([ops], [310], Qt.Orientation.Horizontal)
        self.resizeDocks([self.dock_analysis, self.dock_lesson], [430, 640], Qt.Orientation.Horizontal)
        self.resizeDocks([self.dock_analysis], [250], Qt.Orientation.Vertical)

    def _build_menus(self) -> None:
        mb = self.menuBar()
        m = mb.addMenu("&File")
        m.addAction(self.act_open)
        m.addMenu(self._samples_menu())
        m.addSeparator()
        m.addActions([self.act_save, self.act_save_as])
        m.addSeparator()
        m.addAction(self.act_exit)
        m = mb.addMenu("&Edit")
        m.addActions([self.act_undo, self.act_redo])
        m.addSeparator()
        m.addAction(self.act_reset)
        m = mb.addMenu("&View")
        m.addActions([self.act_fit, self.act_100, self.act_sync])
        m.addSeparator()
        tm = m.addMenu("Theme")
        tm.addActions([self.act_dark, self.act_light])
        dm = m.addMenu("Docks")
        for d in (self.dock_analysis, self.dock_lesson):
            dm.addAction(d.toggleViewAction())
        m = mb.addMenu("&Help")
        m.addAction(self.act_about)

    def _build_toolbar(self) -> None:
        tb = self.addToolBar("Main")
        tb.setObjectName("MainToolbar")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        tb.addActions([self.act_open, self.act_save])
        tb.addSeparator()
        tb.addActions([self.act_undo, self.act_redo, self.act_reset])
        tb.addSeparator()
        tb.addActions([self.act_fit, self.act_100, self.act_sync])
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        tb.addWidget(spacer)
        self.act_toggle_theme = self._action("", self.toggle_theme, tip="Switch between the dark and light Gallery theme")
        tb.addAction(self.act_toggle_theme)
        self._update_theme_button()

    def _build_statusbar(self) -> None:
        sb = self.statusBar()
        self.sb_size = QLabel("No image")
        self.sb_cursor = QLabel("")
        self.sb_zoom = QLabel("")
        self.sb_last = QLabel("")
        for w in (self.sb_size, self.sb_cursor, self.sb_zoom, self.sb_last):
            sb.addPermanentWidget(w)
        sb.showMessage("Ready — open an image (Ctrl+O), drop one here, or load a sample.")

    def load_sample(self, key: str) -> None:
        sample = next(s for s in SAMPLES if s.key == key)
        self.load_image(load_sample(key), f"{sample.title} (sample)", None, [])

    def load_image(self, img: np.ndarray, name: str, path: Path | None, notes: list[str]) -> None:
        self._preview = None
        self._save_path = None
        self.state.load(img, name, path)
        self.original_panel.set_image(self.state.original)
        self.result_panel.set_image(self.state.current)
        self.op_panel.set_image_loaded(True)
        self._set_active(self.result_panel)
        self._update_enabled()
        h, w = img.shape[:2]
        self.sb_size.setText(f"{w}×{h} · {channel_name(img)}")
        self.sb_last.setText("")
        msg = f"Opened {name}"
        self.statusBar().showMessage(msg + (f" — {'; '.join(notes)}" if notes else ""), 8000)

    # ----- operations -------------------------------------------------------
    def _op_selected(self, op: Operation) -> None:
        self.theory.show_op(op, self.op_panel.params())

    def _run(self, op: Operation, params: dict) -> OpResult | None:
        """Run an operation on the current Result; report errors without crashing."""
        if not self.state.has_image:
            self.statusBar().showMessage("Open an image first (Ctrl+O).", 5000)
            return None
        try:
            return R.run(op, self.state.current, params)
        except Exception as exc:  # any failure must leave the app usable
            log.exception("Operation %s failed", op.id)
            self.statusBar().showMessage(f"⚠ {op.name} failed: {exc}", 10000)
            return None

    def apply_instant(self, op: Operation) -> None:
        self.cancel_preview()
        res = self._run(op, {})
        if res is not None:
            self._commit(op, res)

    def preview(self, op: Operation, params: dict) -> None:
        res = self._run(op, params)
        if res is None:
            return
        self._preview = (op, params, res)
        self.result_panel.set_image(res.image)
        self.theory.update_params(res.params)
        self.sb_last.setText(f"Preview: {self._describe(op, res)}")

    def apply(self, op: Operation, params: dict) -> None:
        if self._preview and self._preview[0] is op and self._preview[1] == params:
            res = self._preview[2]
        else:
            res = self._run(op, params)
        self._preview = None
        if res is not None:
            self._commit(op, res)

    def cancel_preview(self) -> None:
        if self._preview is not None:
            self._preview = None
            self.result_panel.set_image(self.state.current)
            self.sb_last.setText("Preview cancelled")

    def _commit(self, op: Operation, res: OpResult) -> None:
        self.state.commit(res.image)
        self.result_panel.set_image(res.image)
        self._set_active(self.result_panel)
        self.sb_last.setText(self._describe(op, res))
        if res.notes:
            self.statusBar().showMessage(f"{op.name}: {'; '.join(res.notes)}", 6000)

    @staticmethod
    def _describe(op: Operation, res: OpResult) -> str:
        params = ", ".join(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in res.params.items())
        return f"{op.name}{f' ({params})' if params else ''} · {res.ms:.1f} ms"

    def reset(self) -> None:
        if not self.state.has_image:
            return
        self._preview = None
        self.state.reset()
        self.result_panel.set_image(self.state.current)
        self.sb_last.setText("Reset to Original")

    # ----- view -------------------------------------------------------------
    def fit(self) -> None:
        self.view_sync.fit_all()

    def actual_size(self) -> None:
        self.view_sync.actual_size_all()

    def _toggle_sync(self, on: bool) -> None:
        self.view_sync.set_enabled(on)
        self.settings.setValue("sync_views", "true" if on else "false")
        self.statusBar().showMessage("Zoom & pan synced" if on else "Zoom & pan independent", 3000)

    def _set_active(self, panel: ImagePanel) -> None:
        self.active_panel = panel
        for p in (self.original_panel, self.result_panel):
            p.set_active(p is panel)
        if self.state.has_image:
            self.sb_zoom.setText(f"{panel.view.zoom() * 100:.0f} %")

    def _zoom_changed(self, z: float) -> None:
        if self.sender() is self.active_panel.view:
            self.sb_zoom.setText(f"{z * 100:.0f} %")

    def _hovered(self, x: int, y: int) -> None:
        if x < 0 or not self.state.has_image:
            self.sb_cursor.setText("")
            return
        shown = self._preview[2].image if self._preview else self.state.current
        self.sb_cursor.setText(f"x={x}, y={y}   Original {pixel_text(self.state.original, x, y)}"
                               f"   Result {pixel_text(shown, x, y)}")

    def set_theme(self, key: str) -> None:
        self.colors = theme.THEMES[key]
        theme.apply_theme(QApplication.instance(), self.colors)
        self.op_panel.set_colors(self.colors)
        self.theory.set_colors(self.colors)
        (self.act_dark if key == "dark" else self.act_light).setChecked(True)
        self._update_theme_button()
        self.settings.setValue("theme", key)

    def toggle_theme(self) -> None:
        self.set_theme("light" if self.colors.key == "dark" else "dark")

    def _update_theme_button(self) -> None:
        if hasattr(self, "act_toggle_theme"):
            self.act_toggle_theme.setText("☀  Light" if self.colors.key == "dark" else "☾  Dark")

    def _update_enabled(self) -> None:
        has = self.state.has_image
        for a in (self.act_save, self.act_save_as, self.act_reset, self.act_fit, self.act_100):
            a.setEnabled(has)

    def about_box(self) -> QMessageBox:
        """The About dialog (built separately so tests and screenshots can show it non-modally)."""
        box = QMessageBox(self)
        box.setWindowTitle(f"About {APP_NAME}")
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(
            f"<h3>{APP_NAME}</h3>"
            "<p>COMP 4360 Image Lab — a desktop image processing application.</p>"
            "<p>Miray Yıldırım<br>COMP 4360 Image Processing · Fall 2026</p>"
            f"<p>Python {platform.python_version()} · OpenCV {cv2.__version__} · PySide6 · NumPy · Matplotlib</p>")
        pix = QPixmap.fromImage(draw_strip(192))
        pix.setDevicePixelRatio(2.0)
        box.setIconPixmap(pix)
        box.setStyleSheet("QLabel#qt_msgbox_label { min-width: 380px; }")  # keep each line unwrapped
        return box

    def about(self) -> None:
        self.about_box().exec()
