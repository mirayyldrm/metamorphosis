"""File → Pipeline menu: export, import, apply to another image, batch-process a folder."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QProgressDialog

from core import pipeline as P
from core import registry as R
from core.io import OPEN_FILTER

JSON_FILTER = "Metamorphosis pipeline (*.json)"


class PipelineActionsMixin:
    """Mixed into MainWindow; uses state, settings, load/open helpers and _commit."""

    def current_pipeline(self) -> list[P.Step]:
        if not self.state.has_image:
            return []
        return P.from_history(self.state.entries(), self.state.index)

    def _need_pipeline(self) -> list[P.Step] | None:
        steps = self.current_pipeline()
        if not steps:
            QMessageBox.information(self, "No pipeline yet",
                                    "Apply some operations first: the pipeline is the list of steps in History "
                                    "after the last Reset.")
            return None
        return steps

    def export_pipeline(self) -> None:
        steps = self._need_pipeline()
        if steps is None:
            return
        start = Path(str(self.settings.value("last_dir", str(Path.home())))) / "pipeline.json"
        path, _ = QFileDialog.getSaveFileName(self, "Export Pipeline", str(start), JSON_FILTER)
        if path:
            Path(path).write_text(P.to_json(steps), encoding="utf-8")
            self.statusBar().showMessage(f"Saved a pipeline with {len(steps)} steps to {Path(path).name}", 6000)

    def import_pipeline(self) -> None:
        if not self.state.has_image:
            QMessageBox.information(self, "Open an image first", "A pipeline is applied to the current Result.")
            return
        start = str(self.settings.value("last_dir", str(Path.home())))
        path, _ = QFileDialog.getOpenFileName(self, "Import Pipeline", start, JSON_FILTER)
        if path:
            self.run_pipeline_file(Path(path))

    def run_pipeline_file(self, path: Path) -> bool:
        """Load a pipeline file and apply its steps to the current Result, one History entry per step."""
        try:
            steps = P.from_json(path.read_text(encoding="utf-8"))
        except (OSError, P.PipelineError) as exc:
            QMessageBox.warning(self, "Can't use this pipeline", str(exc))
            return False
        return self.apply_steps(steps, source=path.name)

    def apply_steps(self, steps: list[P.Step], source: str = "pipeline") -> bool:
        self.cancel_preview()
        for i, step in enumerate(steps, start=1):
            op = R.get(step.op_id)
            res = self._run(op, step.params)
            if res is None:
                self.statusBar().showMessage(f"Pipeline stopped at step {i} ({op.name}).", 10000)
                return False
            self._commit(op, res)
        self.statusBar().showMessage(f"Applied {len(steps)} steps from {source}.", 6000)
        return True

    def apply_pipeline_to_image(self) -> None:
        steps = self._need_pipeline()
        if steps is None:
            return
        start = str(self.settings.value("last_dir", str(Path.home())))
        path, _ = QFileDialog.getOpenFileName(self, "Apply Pipeline to Another Image", start, OPEN_FILTER)
        if path and self.open_path(Path(path)):
            self.apply_steps(steps, source="the previous image's pipeline")

    def batch_pipeline(self) -> None:
        steps = self._need_pipeline()
        if steps is None:
            return
        start = str(self.settings.value("last_dir", str(Path.home())))
        in_dir = QFileDialog.getExistingDirectory(self, "Batch: choose the input folder", start)
        if not in_dir:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Batch: choose an empty output folder", in_dir)
        if not out_dir:
            return
        dialog = QProgressDialog("Processing…", "Stop", 0, 100, self)
        dialog.setWindowTitle("Batch processing")
        dialog.setWindowModality(Qt.WindowModality.WindowModal)

        def progress(done: int, total: int, name: str) -> bool:
            dialog.setMaximum(max(1, total))
            dialog.setValue(done)
            dialog.setLabelText(f"{done + 1} / {total}: {name}")
            QApplication.processEvents()
            return not dialog.wasCanceled()

        try:
            done, errors = P.batch(steps, Path(in_dir), Path(out_dir), progress)
        except P.PipelineError as exc:
            QMessageBox.warning(self, "Batch processing", str(exc))
            return
        finally:
            dialog.close()
        text = f"Wrote {done} image(s) to {out_dir}."
        if errors:
            text += f"\n\n{len(errors)} failed:\n" + "\n".join(errors[:8]) + ("\n…" if len(errors) > 8 else "")
        QMessageBox.information(self, "Batch processing", text)

