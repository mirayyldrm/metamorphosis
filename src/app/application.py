"""Start the GUI: QApplication, logging, crash dialog, theme, main window, splash."""

from __future__ import annotations

import logging
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication, QMessageBox

from app.icon import app_icon
from app.main_window import APP_NAME, MainWindow
from ops import load_all

ORG_NAME = "COMP4360"
log = logging.getLogger(__name__)


def log_dir() -> Path:
    path = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _setup_logging() -> Path:
    log_file = log_dir() / "metamorphosis.log"
    logging.basicConfig(filename=log_file, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return log_file


def _install_excepthook(log_file: Path) -> None:
    """Show unexpected errors in a dialog and keep the app running."""
    def hook(exc_type, exc, tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log.error("Unhandled exception:\n%s", text)
        QMessageBox.critical(None, f"{APP_NAME} — unexpected error",
                             f"Something went wrong, but your images are safe.\n\n{exc}\n\n"
                             f"Details were written to:\n{log_file}")
    sys.excepthook = hook


def _close_splash() -> None:
    try:
        import pyi_splash  # only exists inside the PyInstaller exe with a splash screen
    except ImportError:
        return
    pyi_splash.close()


def run_gui(image: str | None = None) -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setWindowIcon(app_icon())
    log_file = _setup_logging()
    _install_excepthook(log_file)
    load_all()
    window = MainWindow()
    window.show()
    _close_splash()
    if image:
        window.open_path(Path(image))
    return app.exec()
