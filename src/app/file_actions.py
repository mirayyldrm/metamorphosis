"""Open, save, recent files, export comparison and drag & drop for the main window."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu, QMessageBox

from core.io import OPEN_FILTER, SUPPORTED_EXTS, ImageIOError, read_image, write_image

MAX_RECENT = 8
GAP = 16  # pixels between the two images of a comparison


def comparison_image(original: np.ndarray, result: np.ndarray) -> np.ndarray:
    """Original | Result side by side on a dark strip, the Result scaled to the Original's height, labeled."""
    to_bgr = lambda x: x if x.ndim == 3 else cv2.cvtColor(x, cv2.COLOR_GRAY2BGR)  # noqa: E731
    left, right = to_bgr(original), to_bgr(result)
    h = left.shape[0]
    if right.shape[0] != h:
        w = max(1, round(right.shape[1] * h / right.shape[0]))
        right = cv2.resize(right, (w, h), interpolation=cv2.INTER_AREA)
    gap = np.full((h, GAP, 3), (22, 25, 27), np.uint8)
    out = np.hstack([left, gap, right])
    for x, label in ((0, "Original"), (left.shape[1] + GAP, "Result")):
        cv2.rectangle(out, (x, 0), (x + 92, 24), (0, 0, 0), -1)
        cv2.putText(out, label, (x + 6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return out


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
        self._remember(path)
        self.load_image(img, path.name, path, notes)
        return True

    # ----- recent files ------------------------------------------------------
    def recent_paths(self) -> list[Path]:
        value = self.settings.value("recent", [])
        items = [value] if isinstance(value, str) else list(value or [])
        return [Path(p) for p in items if p]

    def _remember(self, path: Path) -> None:
        paths = [str(path)] + [str(p) for p in self.recent_paths() if p != path]
        self.settings.setValue("recent", paths[:MAX_RECENT])

    def fill_recent_menu(self, menu: QMenu) -> None:
        """Rebuilt each time the menu opens; files that no longer exist are dropped."""
        menu.clear()
        existing = [p for p in self.recent_paths() if p.is_file()]
        self.settings.setValue("recent", [str(p) for p in existing])
        for p in existing:
            menu.addAction(p.name, lambda p=p: self.open_path(p)).setToolTip(str(p))
        if not existing:
            menu.addAction("No recent images").setEnabled(False)
            return
        menu.addSeparator()
        menu.addAction("Clear Recent", lambda: self.settings.setValue("recent", []))

    # ----- export comparison -------------------------------------------------
    def export_comparison(self, path: Path | None = None) -> Path | None:
        """Save Original | Result side by side as one image."""
        if not self.state.has_image:
            QMessageBox.information(self, "Open an image first", "There is nothing to compare yet.")
            return None
        if path is None:
            stem = (self.state.path.stem if self.state.path else "image").split(" (")[0].replace(" ", "_")
            start = Path(str(self.settings.value("last_dir", str(Path.home())))) / f"{stem}_comparison.png"
            chosen, _ = QFileDialog.getSaveFileName(self, "Export Comparison", str(start),
                                                    "PNG (*.png);;JPEG (*.jpg *.jpeg)")
            if not chosen:
                return None
            path = Path(chosen)
        try:
            final = write_image(path, comparison_image(self.state.original, self.shown_result()))
        except ImageIOError as exc:
            QMessageBox.warning(self, "Can't save image", str(exc))
            return None
        self.statusBar().showMessage(f"Saved the comparison to {final.name}", 6000)
        return final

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

    # ----- drag & drop -----------------------------------------------------------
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
