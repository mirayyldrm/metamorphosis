"""Loading, previewing, applying, undo/redo and history for the main window.

Kept apart from main_window.py (which builds the widgets) so each file stays small.
The mixin expects the widgets MainWindow creates: state, panels, op_panel,
theory, history, histogram, the status-bar labels and the undo/redo actions.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

from core import registry as R
from core.registry import Operation, OpResult
from core.samples import SAMPLES, load_sample
from core.state import HistoryEntry
from core.utils import describe, pixel_text

log = logging.getLogger(__name__)


def _fmt(v) -> str:
    if isinstance(v, tuple) and v and isinstance(v[0], tuple):
        return f"{len(v)}×{len(v[0])} grid"
    if isinstance(v, float):
        return f"{v:.0f}" if v.is_integer() else f"{v:.2f}"
    return str(v)


def describe_run(op: Operation, res: OpResult, with_ms: bool = True, with_notes: bool = True) -> str:
    """'Hough Lines & Circles: 15 circles · 3.1 ms · mode=Circles, votes=80' — the result first.

    Values the op found itself (Otsu's T), its note (a count, iterations) and tips come right after the
    name, then the time, then the remaining parameters, so a shortened status line loses only parameters.
    """
    found = op.found_values(res.params, res.info)
    result = [f"{k}={_fmt(v)}" for k, v in found.items()]
    if res.info.get("_note"):
        result.append(res.info["_note"])
    if with_notes:
        result += res.notes
    params = ", ".join(f"{k}={_fmt(v)}" for k, v in res.params.items() if k not in found)
    parts = [op.name + (": " + " · ".join(result) if result else "")]
    if with_ms:
        parts.append(f"{res.ms:.1f} ms")
    if params:
        parts.append(params)
    return " · ".join(parts)


def run_note(op: Operation, res: OpResult) -> str:
    """The note under the parameters: what the op found ('T = 141 · 12 objects') and tips, one per line."""
    found = {} if res.info.get("_threshold") else op.found_values(res.params, res.info)  # T is in that line
    facts = [f"{k} = {_fmt(v)}" for k, v in found.items()]
    if res.info.get("_note"):
        facts.append(res.info["_note"])
    lines = [" · ".join(facts)] if facts else []
    if res.info.get("_threshold"):  # how a shape algorithm made its input black and white
        lines.append(res.info["_threshold"])
    return "\n".join(lines + [n[:1].upper() + n[1:] for n in res.notes])


class OperationFlowMixin:
    _preview: tuple[Operation, dict, OpResult] | None

    # ----- loading ----------------------------------------------------------
    def load_sample(self, key: str) -> None:
        sample = next(s for s in SAMPLES if s.key == key)
        self.load_image(load_sample(key), f"{sample.title} (sample)", None, [])

    def load_image(self, img: np.ndarray, name: str, path: Path | None, notes: list[str]) -> None:
        self.runner.cancel()
        self._preview = None
        self._save_path = None
        self.state.load(img, name, path)
        self.original_panel.set_image(self.state.original)
        self.op_panel.set_image_loaded(True)
        self.histogram.set_overlay(None)
        self._result_changed()
        self._set_active(self.result_panel)
        self._set_last("")
        self.statusBar().showMessage(f"Opened {name}" + (f" — {'; '.join(notes)}" if notes else ""), 8000)

    # ----- running operations -------------------------------------------------
    def _op_selected(self, op: Operation) -> None:
        self.theory.show_op(op, self.op_panel.params())
        self.histogram.set_overlay(None)
        if op.hist_compare:
            self.histogram.set_compare(True)
            self.analysis_tabs.setCurrentWidget(self.histogram)

    def _run(self, op: Operation, params: dict) -> OpResult | None:
        """Run synchronously on the current Result (pipelines); report errors without crashing."""
        if not self.state.has_image:
            self.statusBar().showMessage("Open an image first (Ctrl+O).", 5000)
            return None
        try:
            return R.run(op, self.state.current, params)
        except Exception as exc:  # any failure must leave the app usable
            self._report_failure(op, exc)
            return None

    def _report_failure(self, op: Operation, exc: Exception) -> None:
        log.error("Operation %s failed: %s", op.id, exc, exc_info=exc)
        self.statusBar().showMessage(f"⚠ {op.name} failed: {exc}", 10000)

    def _submit(self, op: Operation, params: dict, on_result) -> None:
        """Run on the current Result — in a worker thread for heavy work — then call on_result(res)."""
        if not self.state.has_image:
            self.statusBar().showMessage("Open an image first (Ctrl+O).", 5000)
            return

        def done(res: OpResult | None, exc: Exception | None) -> None:
            if exc is not None:
                self._report_failure(op, exc)
            elif res is not None:
                on_result(res)

        self.runner.submit(op, self.state.current, params, done)

    def _show_run(self, op: Operation, res: OpResult) -> None:
        """Theory info/code and the threshold view on the histogram for a preview or apply."""
        if self.op_panel._op is op:  # pipelines apply ops that aren't the selected one
            self.theory.update_run(res.params, res.info)
            # The note next to a found value: its own (_found_note: "Otsu") or the run's (_note: "3 iterations").
            note = res.info.get("_found_note", res.info.get("_note", ""))
            self.op_panel.show_found(op.found_values(res.params, res.info), note)
            self.op_panel.set_note(run_note(op, res))
        if "_input" in res.info:  # the gray image that was thresholded or sliced, with T or the range [A, B]
            self.histogram.set_overlay(res.info["_input"], res.info.get("T"), res.info.get("_range"))

    def apply_instant(self, op: Operation) -> None:
        self.cancel_preview()
        self._submit(op, {}, lambda res: self._commit_if_changed(op, res))

    def preview(self, op: Operation, params: dict) -> None:
        self._submit(op, params, lambda res: self._preview_ready(op, params, res))

    def _preview_ready(self, op: Operation, params: dict, res: OpResult) -> None:
        self._preview = (op, params, res)
        self._show_result()
        self.histogram.set_images(self.state.original, res.image)
        self._show_run(op, res)
        self._set_last(f"Preview: {describe_run(op, res)}")

    def apply(self, op: Operation, params: dict) -> None:
        if self._preview and self._preview[0] is op and self._preview[1] == params:
            res = self._preview[2]
            self._preview = None
            self._commit_if_changed(op, res)
            return
        self._preview = None
        self._submit(op, params, lambda res: self._commit_if_changed(op, res))

    def cancel_preview(self) -> None:
        self.runner.cancel()  # a preview still being computed must not appear later
        self.op_panel.set_note("")
        if self._preview is not None:
            self._preview = None
            self._result_changed()
            self._set_last("Preview cancelled")

    def _commit_if_changed(self, op: Operation, res: OpResult) -> None:
        """Apply from the panel: a run that leaves the Result exactly as it was (γ = 1) adds no History step."""
        current = self.state.current
        if current is not None and res.image.shape == current.shape and np.array_equal(res.image, current):
            self._preview = None
            self._show_run(op, res)
            self._result_changed()
            self._set_last(f"{op.name}: the Result did not change — nothing added to History")
            return
        self._commit(op, res)

    def _commit(self, op: Operation, res: OpResult) -> None:
        entry = HistoryEntry(op.id, describe_run(op, res, with_ms=False, with_notes=False), dict(res.params), res.ms)
        self.state.commit(res.image, entry)
        self._show_run(op, res)
        self._result_changed()
        self._set_active(self.result_panel)
        self._set_last(describe_run(op, res))

    # ----- history ----------------------------------------------------------
    def _history_step(self, change) -> None:
        if not self.state.has_image:
            return
        self.runner.cancel()
        self._preview = None
        self.op_panel.set_image_loaded(True)  # drops a pending preview in the panel
        if change():
            self._result_changed()
            self._set_last(f"Now at step {self.state.index + 1}: {self.state.entries()[self.state.index].label}")

    def undo(self) -> None:
        self._history_step(self.state.undo)

    def redo(self) -> None:
        self._history_step(self.state.redo)

    def jump_to(self, index: int) -> None:
        self._history_step(lambda: (self.state.jump(index), True)[1])

    def reset(self) -> None:
        self._history_step(lambda: (self.state.reset(), True)[1])

    def use_result_as_original(self) -> None:
        if not self.state.has_image:
            return
        self._preview = None
        self.state.use_result_as_original()
        self.original_panel.set_image(self.state.original)
        self._result_changed()
        self.statusBar().showMessage("The Result is now the Original; history starts again from here.", 6000)

    # ----- keeping the UI in step -------------------------------------------
    def _set_last(self, text: str) -> None:
        self.statusBar().set_last(text)

    def shown_result(self) -> np.ndarray | None:
        """The image in the Result panel: the preview if there is one, else the committed Result."""
        return self._preview[2].image if self._preview else self.state.current

    def _result_changed(self) -> None:
        current = self.state.current
        self._show_result()
        self.history.set_entries(self.state.entries(), self.state.index)
        self.histogram.set_images(self.state.original, current)
        self.theory.set_input(current)
        self._show_chain()
        if current is not None:
            h, w = current.shape[:2]
            self.op_panel.set_image_size((w, h))
            self.sb_size.setText(f"Result {describe(current)}")
        self._update_enabled()

    def chain_text(self) -> tuple[str, str]:
        """('Grayscale → Rotation 30° → Scale ×2' or '5 steps', full list for the tooltip)."""
        steps = self.state.steps_since_original()
        labels = [R.get(e.op_id).step_label(e.params) if e.op_id in R.ids() else e.label for e in steps]
        full = " → ".join(labels)
        if not labels:
            return "", ""
        short = full if len(labels) <= 3 and len(full) <= 48 else f"{len(labels)} steps"
        return short, "Steps since the Original:\n" + "\n".join(f"{i}. {l}" for i, l in enumerate(labels, 1))

    def _show_chain(self) -> None:
        short, full = self.chain_text()
        self.result_panel.set_chain(short, full)
        self.op_panel.set_chain(len(self.state.steps_since_original()))

    def start_from_original(self) -> None:
        """One click back to the Original (a Reset step, so Ctrl+Z brings the chain back)."""
        self.reset()
        self.statusBar().showMessage("Back to the Original — Ctrl+Z brings the previous Result back.", 6000)

    def _update_enabled(self) -> None:
        has = self.state.has_image
        for a in (self.act_save, self.act_save_as, self.act_reset, self.act_fit, self.act_100, self.act_rebase):
            a.setEnabled(has)
        self.act_undo.setEnabled(self.state.can_undo)
        self.act_redo.setEnabled(self.state.can_redo)

    def _hovered(self, x: int, y: int) -> None:
        if x < 0 or not self.state.has_image:
            self.sb_cursor.setText("")
            return
        result = self.shown_result()
        self.sb_cursor.setText(f"x={x}, y={y}   Original {pixel_text(self.state.original, x, y)}"
                               f"   Result {pixel_text(result, x, y)}")
        if self.analysis_tabs.currentWidget() is self.inspector:
            self.inspector.show_pixel(x, y, self.state.original, result)
