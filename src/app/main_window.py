"""Main window: menus, toolbar, the two image panels, the operations column and the docks."""

from __future__ import annotations

import platform
from pathlib import Path

import cv2
from PySide6.QtCore import QLocale, QSettings, QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QDockWidget, QHBoxLayout, QLabel, QProgressBar, QMainWindow, QMenu, QMessageBox, QSizePolicy,
                               QTabWidget, QToolButton, QWidget)

from app import theme
from app.docks.theory import TheoryPanel
from app.empty_state import empty_state, result_placeholder
from app.docks.histogram import HistogramPanel
from app.dialogs.shootout import ShootoutDialog
from app.dialogs.webcam import WebcamDialog, camera_help, open_camera
from app.docks.history import HistoryPanel
from app.docks.inspector import InspectorPanel
from app.compare import VIEW_MODES, CompareMixin
from app.file_actions import FileActionsMixin
from app.help_dialogs import quick_start_box, shortcuts_box
from app.op_flow import OperationFlowMixin
from app.pipeline_actions import PipelineActionsMixin
from app.worker import OpRunner
from app.icon import app_icon, draw_strip, webcam_icon
from app.image_view import ImagePanel, ViewSync
from app.op_panel import OperationPanel
from app.status_bar import StatusBar
from core.registry import Operation, OpResult
from core.samples import SAMPLES
from core.state import ImageState

APP_NAME = "Metamorphosis"
APP_TITLE = "Metamorphosis — COMP 4360 Image Lab"


class MainWindow(CompareMixin, PipelineActionsMixin, OperationFlowMixin, FileActionsMixin, QMainWindow):
    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        locale = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
        QLocale.setDefault(locale)  # "0.50", not the system's "0,50" (e.g. Turkish)
        self.setLocale(locale)      # this window was created with the system locale; children inherit this one
        self.settings = settings or QSettings()
        self.state = ImageState()
        self.runner = OpRunner(self)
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
        self.act_undo = self._action("Undo", self.undo, QKeySequence.StandardKey.Undo, "Undo the last step (Ctrl+Z)")
        self.act_redo = self._action("Redo", self.redo, [QKeySequence("Ctrl+Shift+Z"), QKeySequence("Ctrl+Y")],
                                     "Redo (Ctrl+Shift+Z / Ctrl+Y)")
        self.act_reset = self._action("Reset to Original", self.reset, "Ctrl+R",
                                      "Reset the Result to the Original (Ctrl+R); undoable")
        self.act_rebase = self._action("Use Result as Original", self.use_result_as_original,
                                       tip="Make the current Result the new Original and start a fresh history")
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
            a = menu.addAction(s.title.replace("&", "&&"))  # a single & would underline the next letter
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
            panel.view.clicked.connect(self._image_clicked)
        self.view_sync = ViewSync((self.original_panel.view, self.result_panel.view), self)
        self.view_sync.set_enabled(self.act_sync.isChecked())
        self.result_panel.split_slider.valueChanged.connect(lambda _: self._show_result())
        self.result_panel.startFromOriginal.connect(self.start_from_original)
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
        self.op_panel.paramsEdited.connect(lambda op, values: self.theory.set_params(values))
        self.op_panel.startFromOriginal.connect(self.start_from_original)
        ops = self._dock("Operations", "OperationsDock", self.op_panel)
        ops.setTitleBarWidget(QWidget())
        ops.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        ops.setMinimumWidth(290)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, ops)
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)

        self.theory = TheoryPanel(self.colors)
        self.theory.paramsDragged.connect(self.op_panel.set_params)  # dragging a curve point edits the params
        # Our own QTabWidgets instead of QMainWindow.tabifyDockWidget: Qt 6.12 leaves a stale
        # tab bar painted over the content when two tabified groups share the bottom area.
        self.analysis_tabs = QTabWidget()
        self.analysis_tabs.setDocumentMode(True)
        self.histogram = HistogramPanel(self.colors)
        self.history = HistoryPanel(self.colors)
        self.history.jumpRequested.connect(self.jump_to)
        self.analysis_tabs.addTab(self.histogram, "Histogram")
        self.inspector = InspectorPanel(self.colors)
        self.analysis_tabs.addTab(self.inspector, "Pixel Inspector")
        self.lesson_tabs = QTabWidget()
        self.lesson_tabs.setDocumentMode(True)
        self.lesson_tabs.addTab(self.theory, "Theory")
        self.lesson_tabs.addTab(self.history, "History")
        self.dock_analysis = self._dock("Histogram && Pixel Inspector", "AnalysisDock", self.analysis_tabs)
        self.dock_lesson = self._dock("Theory && History", "LessonDock", self.lesson_tabs)
        for d in (self.dock_analysis, self.dock_lesson):
            d.setTitleBarWidget(QWidget())  # the tabs are the header; no duplicate title
            d.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        # Never let a neighbour squeeze these (wider Windows fonts did, down to 151 px for Theory).
        self.dock_analysis.setMinimumWidth(280)
        self.dock_lesson.setMinimumWidth(380)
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
        self.recent_menu = m.addMenu("Recent")
        self.recent_menu.aboutToShow.connect(lambda: self.fill_recent_menu(self.recent_menu))
        m.addSeparator()
        m.addActions([self.act_save, self.act_save_as])
        m.addAction("Export Comparison…", self.export_comparison).setToolTip(
            "Save Original | Result side by side as one image")
        m.addSeparator()
        pm = m.addMenu("Pipeline")
        pm.setToolTipsVisible(True)
        for text, slot, tip in (
                ("Export Pipeline…", self.export_pipeline, "Save the History steps (after the last Reset) as JSON"),
                ("Import Pipeline…", self.import_pipeline, "Apply a saved pipeline to the current Result"),
                ("Apply Pipeline to Another Image…", self.apply_pipeline_to_image,
                 "Open another image and replay the current pipeline on it"),
                ("Batch Process Folder…", self.batch_pipeline,
                 "Apply the current pipeline to every image in a folder")):
            pm.addAction(text, slot).setToolTip(tip)
        m.addSeparator()
        m.addAction(self.act_exit)
        m = mb.addMenu("&Edit")
        m.addActions([self.act_undo, self.act_redo])
        m.addSeparator()
        m.addActions([self.act_reset, self.act_rebase])
        m = mb.addMenu("&View")
        m.addActions([self.act_fit, self.act_100, self.act_sync])
        vm = m.addMenu("View Mode")
        for mode in VIEW_MODES:
            vm.addAction(mode, lambda mode=mode: self.set_view_mode(mode))
        m.addSeparator()
        tm = m.addMenu("Theme")
        tm.addActions([self.act_dark, self.act_light])
        dm = m.addMenu("Docks")
        for d in (self.dock_analysis, self.dock_lesson):
            dm.addAction(d.toggleViewAction())
        m = mb.addMenu("&Tools")
        self.act_shootout = m.addAction("Filter Shoot-out (mean vs Gaussian vs median)…", self.show_shootout)
        self.act_shootout.setToolTip("Compare the three smoothing filters on the current Result, with PSNR")
        self.act_webcam = m.addAction("Webcam Live Mode…", self.open_webcam)
        self.act_webcam.setToolTip("Apply the selected operation to the camera stream")
        m.setToolTipsVisible(True)
        m = mb.addMenu("&Help")
        m.addAction("Quick Start", lambda: quick_start_box(self).exec(), QKeySequence("F1"))
        m.addAction("Keyboard Shortcuts", lambda: shortcuts_box(self).exec())
        m.addSeparator()
        m.addAction(self.act_about)

    def _build_toolbar(self) -> None:
        tb = self.addToolBar("Main")
        tb.setObjectName("MainToolbar")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        tb.addAction(self.act_open)
        self.samples_button = QToolButton()
        self.samples_button.setObjectName("SamplesButton")
        self.samples_button.setText("Samples ▾")
        self.samples_button.setToolTip(f"Load one of the {len(SAMPLES)} built-in sample images (also File → Open Sample)")
        self.samples_button.setMenu(self._samples_menu())
        self.samples_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tb.addWidget(self.samples_button)
        # Same as Tools → Webcam Live Mode, but always clickable: without a camera it explains why (each time).
        self.webcam_button = QToolButton()
        self.webcam_button.setText("Webcam")
        self.webcam_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.webcam_button.setToolTip("Webcam live mode: apply the selected operation to the camera image in real "
                                      "time; Snapshot → Original keeps a frame (also Tools → Webcam Live Mode)")
        self.webcam_button.clicked.connect(lambda: self.open_webcam())
        tb.addWidget(self.webcam_button)
        # The glyph is one text line tall (≤ 16 px), so the button is no taller than the others; the toolbar sets it.
        self.webcam_button.ensurePolished()
        self._webcam_px = min(16, self.webcam_button.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, "Webcam").height())
        tb.setIconSize(QSize(self._webcam_px, self._webcam_px))
        self.webcam_button.setIcon(webcam_icon(self.colors.text, self._webcam_px))
        tb.addAction(self.act_save)
        tb.addSeparator()
        tb.addActions([self.act_undo, self.act_redo, self.act_reset])
        tb.addSeparator()
        tb.addActions([self.act_fit, self.act_100, self.act_sync])
        tb.addSeparator()
        self.view_combo = QComboBox()
        self.view_combo.addItems(VIEW_MODES)
        self.view_combo.setToolTip("Side by side, a wipe between Original and Result, or their difference |O − R|")
        self.view_combo.currentTextChanged.connect(self.set_view_mode)
        tb.addWidget(self.view_combo)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        tb.addWidget(spacer)
        self.act_toggle_theme = self._action("", self.toggle_theme, tip="Switch between the dark and light Gallery theme")
        tb.addAction(self.act_toggle_theme)
        self._update_theme_button()

    def _build_statusbar(self) -> None:
        sb = StatusBar(self)
        self.setStatusBar(sb)
        self.sb_last = sb.line  # left: the last operation or a short message, shortened with '…' to fit
        self.sb_size = QLabel("No image")
        self.sb_cursor = QLabel("")
        self.sb_zoom = QLabel("")
        self.sb_busy = QProgressBar()
        self.sb_busy.setRange(0, 0)  # indeterminate: "working…"
        self.sb_busy.setFixedWidth(90)
        self.sb_busy.setVisible(False)
        self.runner.busyChanged.connect(self.sb_busy.setVisible)
        sb.addPermanentWidget(self.sb_busy)
        self.sb_quality = QLabel("")
        self.sb_quality.setToolTip("Result compared with the Original (same size only)")
        for w in (self.sb_size, self.sb_cursor, self.sb_zoom, self.sb_quality):
            sb.addPermanentWidget(w)
        sb.set_last("Ready — open an image (Ctrl+O), drop one here, or load a sample.")

    # ----- view -------------------------------------------------------------
    def fit(self) -> None:
        self.view_sync.fit_all()

    def actual_size(self) -> None:
        self.view_sync.actual_size_all()

    def _image_clicked(self, x: int, y: int) -> None:
        """Ops that take a point (region growing's seed) or a color (color slicing) get it from a click."""
        op = self.op_panel._op
        if op is not None and op.click is not None:
            kx, ky = op.click
            self.op_panel.set_params({kx: x, ky: y})
            self.statusBar().showMessage(f"{op.name}: point set to ({x}, {y})", 4000)
        img = self.state.current  # the operation's input
        if op is not None and op.pick is not None and img is not None and 0 <= y < img.shape[0] and 0 <= x < img.shape[1]:
            b, g, r = (int(img[y, x]),) * 3 if img.ndim == 2 else (int(v) for v in img[y, x])
            self.op_panel.set_params(dict(zip(op.pick, (r, g, b))))
            self.statusBar().showMessage(f"{op.name}: picked RGB ({r}, {g}, {b}) at ({x}, {y})", 4000)

    def _toggle_sync(self, on: bool) -> None:
        self.view_sync.set_enabled(on)
        self.settings.setValue("sync_views", "true" if on else "false")
        self.statusBar().showMessage("Zoom & pan synced" if on else "Zoom & pan independent", 3000)

    def _set_active(self, panel: ImagePanel) -> None:
        self.active_panel = panel
        for p in (self.original_panel, self.result_panel):
            p.set_active(p is panel)
        self.histogram.set_active("original" if panel is self.original_panel else "result")
        if self.state.has_image:
            self.sb_zoom.setText(f"{panel.view.zoom() * 100:.0f} %")

    def _zoom_changed(self, z: float) -> None:
        if self.sender() is self.active_panel.view:
            self.sb_zoom.setText(f"{z * 100:.0f} %")

    def set_theme(self, key: str) -> None:
        self.colors = theme.THEMES[key]
        theme.apply_theme(QApplication.instance(), self.colors)
        for w in (self.op_panel, self.theory, self.history, self.histogram, self.inspector):
            w.set_colors(self.colors)
        (self.act_dark if key == "dark" else self.act_light).setChecked(True)
        self._update_theme_button()
        self.webcam_button.setIcon(webcam_icon(self.colors.text, self._webcam_px))  # glyph follows the text color
        self.settings.setValue("theme", key)

    def toggle_theme(self) -> None:
        self.set_theme("light" if self.colors.key == "dark" else "dark")

    def _update_theme_button(self) -> None:
        if hasattr(self, "act_toggle_theme"):
            self.act_toggle_theme.setText("☀  Light" if self.colors.key == "dark" else "☾  Dark")

    def shootout_dialog(self) -> ShootoutDialog | None:
        if not self.state.has_image:
            QMessageBox.information(self, "Open an image first", "The shoot-out filters the current Result.")
            return None
        return ShootoutDialog(self.shown_result(), self.state.original, self.colors, self)

    def show_shootout(self) -> None:
        dialog = self.shootout_dialog()
        if dialog is not None:
            dialog.exec()

    def open_webcam(self, capture=None) -> WebcamDialog | None:
        """Open the live view; without a camera, say so and disable the menu entry."""
        capture = capture or open_camera()
        if capture is None:
            self.act_webcam.setEnabled(False)
            self.act_webcam.setText("Webcam Live Mode (no camera found)")
            QMessageBox.warning(self, "Camera not available",
                                "No camera could be opened, so live mode is disabled for now.\n\n" + camera_help())
            return None
        dialog = WebcamDialog(capture, lambda: (self.op_panel._op, self.op_panel.params()),
                              lambda frame: self.load_image(frame, "Webcam snapshot", None, []), self)
        dialog.show()
        return dialog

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
