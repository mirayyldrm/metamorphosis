"""Image state: the untouched Original and a timeline of Result images (undo/redo/history).

The timeline is a list of steps, each holding the Result image after an
operation, plus a pointer to the current step. Undo/redo move the pointer;
clicking a History entry jumps to it; committing a new step drops any steps
after the pointer (the "redo" part), like most editors.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

MEMORY_BUDGET = 1024 ** 3  # ~1 GB of images kept for undo; the oldest steps are dropped first


@dataclass(frozen=True)
class HistoryEntry:
    op_id: str
    label: str
    params: dict[str, Any] = field(default_factory=dict)
    ms: float = 0.0
    timestamp: float = field(default_factory=time.time)


@dataclass
class Step:
    image: np.ndarray
    entry: HistoryEntry


class ImageState:
    def __init__(self, budget: int = MEMORY_BUDGET) -> None:
        self.original: np.ndarray | None = None
        self.name = ""
        self.path: Path | None = None
        self.budget = budget
        self._steps: list[Step] = []
        self._index = -1

    # ----- queries ----------------------------------------------------------
    @property
    def has_image(self) -> bool:
        return self.original is not None

    @property
    def current(self) -> np.ndarray | None:
        """The Result image. Operations chain on this image."""
        return self._steps[self._index].image if self._steps else None

    @property
    def index(self) -> int:
        return self._index

    def entries(self) -> list[HistoryEntry]:
        return [s.entry for s in self._steps]

    def steps_since_original(self) -> list[HistoryEntry]:
        """The operations that turned the Original into the current Result (after the last open/reset)."""
        steps: list[HistoryEntry] = []
        for e in self.entries()[:self._index + 1]:
            steps = [] if e.op_id in ("open", "reset", "rebase") else steps + [e]
        return steps

    @property
    def can_undo(self) -> bool:
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        return 0 <= self._index < len(self._steps) - 1

    # ----- changes ----------------------------------------------------------
    def load(self, img: np.ndarray, name: str, path: Path | None = None) -> None:
        """Start a new session: Original and Result both become `img`."""
        self.original = img
        self.name = name
        self.path = path
        self._steps = [Step(img.copy(), HistoryEntry("open", f"Open {name}"))]
        self._index = 0

    def commit(self, img: np.ndarray, entry: HistoryEntry) -> None:
        """Add a new Result after the current step (discarding the redo part)."""
        del self._steps[self._index + 1:]
        self._steps.append(Step(img, entry))
        self._index = len(self._steps) - 1
        self._enforce_budget()

    def undo(self) -> bool:
        if not self.can_undo:
            return False
        self._index -= 1
        return True

    def redo(self) -> bool:
        if not self.can_redo:
            return False
        self._index += 1
        return True

    def jump(self, index: int) -> None:
        if not 0 <= index < len(self._steps):
            raise IndexError(index)
        self._index = index

    def reset(self) -> None:
        """Reset to Original, as an undoable step."""
        if self.original is not None:
            self.commit(self.original.copy(), HistoryEntry("reset", "Reset to Original"))

    def use_result_as_original(self) -> None:
        """Make the current Result the new Original and start a fresh history from it."""
        if self.current is None:
            return
        self.original = self.current.copy()
        self._steps = [Step(self.original.copy(), HistoryEntry("rebase", "Use Result as Original"))]
        self._index = 0

    def _enforce_budget(self) -> None:
        """Drop the oldest steps while the images use more memory than the budget."""
        while len(self._steps) > 1 and self._index > 0 and sum(s.image.nbytes for s in self._steps) > self.budget:
            self._steps.pop(0)
            self._index -= 1
