"""Image state: the untouched Original and the chained Result.

Phase 0 keeps only original/current and Reset. Undo/redo and the history
list arrive in Phase 1 (SPEC §4.2).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class ImageState:
    original: np.ndarray | None = None
    current: np.ndarray | None = None
    name: str = ""
    path: Path | None = None

    @property
    def has_image(self) -> bool:
        return self.original is not None

    def load(self, img: np.ndarray, name: str, path: Path | None = None) -> None:
        """Start a new session: Original and Result both become `img`."""
        self.original = img
        self.current = img.copy()
        self.name = name
        self.path = path

    def commit(self, img: np.ndarray) -> None:
        """Make `img` the new Result. Operations chain on this image."""
        self.current = img

    def reset(self) -> None:
        """Reset to Original: Result becomes a fresh copy of the Original."""
        if self.original is not None:
            self.current = self.original.copy()
