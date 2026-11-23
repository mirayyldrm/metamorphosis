"""Open, save and drag & drop for the main window (kept apart to keep main_window.py small)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from core.io import OPEN_FILTER, SUPPORTED_EXTS, ImageIOError, read_image, write_image


class FileActionsMixin:
    """Mixed into MainWindow; expects `settings`, `state`, `_save_path` and `load_image`."""

    def open_dialog(self) -> None:
        start = str(self.settings.value("last_dir", str(Path.home())))
        path, _ = QFileDialog.getOpenFileName(self, "Open image", start, OPEN_FILTER)
        if path:
            self.open_path(Path(path))

    def open_path(self, path: Path) -> bool:
        try:
            img, notes = read_image(path)
        except ImageIOError as exc:
            QMessageBox.warning(self, "Can't open image", str(exc))
            return False
        self.settings.setValue("last_dir", str(path.parent))
        self.load_image(img, path.name, path, notes)
        return True

    def save(self) -> None:
        if self._save_path is None:
            self.save_as()
        else:
            self._write(self._save_path)

    def save_as(self) -> None:
        if not self.state.has_image:
            return
        stem = Path(self.state.path.stem if self.state.path else "image").name.split(" (")[0].replace(" ", "_")
        start_dir = Path(str(self.settings.value("last_dir", str(Path.home()))))
        filters = "PNG (*.png);;JPEG (*.jpg *.jpeg);;BMP (*.bmp);;TIFF (*.tif *.tiff);;WebP (*.webp)"
        path, _ = QFileDialog.getSaveFileName(self, "Save Result As", str(start_dir / f"{stem}_result.png"), filters)
        if path:
            self._write(Path(path))

    def _write(self, path: Path) -> None:
        quality = 95
        if path.suffix.lower() in (".jpg", ".jpeg", ".webp"):
            quality, ok = QInputDialog.getInt(self, "Quality", "Quality (1–100; 100 = lossless WebP):", 95, 1, 100)
            if not ok:
                return
        try:
            final = write_image(path, self.state.current, quality)
        except ImageIOError as exc:
            QMessageBox.warning(self, "Can't save image", str(exc))
            return
        self._save_path = final
        self.statusBar().showMessage(f"Saved {final.name}", 6000)


    def _dropped_path(self, event) -> Path | None:
        md = event.mimeData()
        if md.hasUrls():
            for url in md.urls():
                if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in SUPPORTED_EXTS:
                    return Path(url.toLocalFile())
        return None

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if self._dropped_path(event):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        path = self._dropped_path(event)
        if path:
            event.acceptProposedAction()
            self.open_path(path)
