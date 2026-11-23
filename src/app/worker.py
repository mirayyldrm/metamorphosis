"""Run operations off the UI thread when they could take a while (SPEC §4.3).

Small images run synchronously, which keeps the code path simple and the UI
instant. Heavy operations, or images over ~4 MP, run in a QThreadPool worker;
a generation counter drops results that arrive after something newer was
requested (e.g. the slider moved again), so a stale preview never shows.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from core import registry as R
from core.registry import Operation, OpResult

HEAVY_PIXELS = 4_000_000

Callback = Callable[[OpResult | None, Exception | None], None]


class _Signals(QObject):
    done = Signal(int, object, object)  # generation, OpResult | None, Exception | None


class _Task(QRunnable):
    def __init__(self, generation: int, op: Operation, img: np.ndarray, params: dict[str, Any]) -> None:
        super().__init__()
        self.generation, self.op, self.img, self.params = generation, op, img, params
        self.signals = _Signals()

    def run(self) -> None:
        try:
            res = R.run(self.op, self.img, self.params)
        except Exception as exc:  # reported back to the UI thread, never raised in the worker
            self.signals.done.emit(self.generation, None, exc)
            return
        self.signals.done.emit(self.generation, res, None)


class OpRunner(QObject):
    busyChanged = Signal(bool)

    def __init__(self, parent: QObject | None = None, heavy_pixels: int = HEAVY_PIXELS) -> None:
        super().__init__(parent)
        self.pool = QThreadPool.globalInstance()
        self.heavy_pixels = heavy_pixels
        self.generation = 0
        self._pending = 0
        self._callbacks: dict[int, Callback] = {}
        self._tasks: dict[int, _Task] = {}

    def is_heavy(self, op: Operation, img: np.ndarray) -> bool:
        return op.heavy or img.shape[0] * img.shape[1] > self.heavy_pixels

    def cancel(self) -> None:
        """Forget every request in flight (a new image, undo, ...): their results will be ignored."""
        self.generation += 1
        self._callbacks.clear()

    def submit(self, op: Operation, img: np.ndarray, params: dict[str, Any], callback: Callback) -> None:
        self.generation += 1
        gen = self.generation
        if not self.is_heavy(op, img):
            try:
                res = R.run(op, img, params)
            except Exception as exc:  # the callback decides how to report it
                callback(None, exc)
                return
            callback(res, None)
            return
        self._callbacks = {gen: callback}  # only the newest request matters
        task = _Task(gen, op, img, params)
        task.signals.done.connect(self._done)
        self._tasks[gen] = task  # keep the Python object alive until its signal arrives
        self._set_pending(+1)
        self.pool.start(task)

    def _done(self, gen: int, res: OpResult | None, exc: Exception | None) -> None:
        self._set_pending(-1)
        self._tasks.pop(gen, None)
        callback = self._callbacks.pop(gen, None)
        if callback is not None and gen == self.generation:
            callback(res, exc)

    def _set_pending(self, delta: int) -> None:
        was = self._pending > 0
        self._pending += delta
        if was != (self._pending > 0):
            self.busyChanged.emit(self._pending > 0)

    def wait(self) -> None:
        """Block until all workers finished (tests and shutdown)."""
        self.pool.waitForDone()
