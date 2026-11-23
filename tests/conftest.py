"""Shared fixtures. Qt runs offscreen so tests need no display."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pytest  # noqa: E402

from ops import load_all  # noqa: E402

load_all()


@pytest.fixture
def color() -> np.ndarray:
    return np.random.default_rng(1).integers(0, 256, (48, 64, 3), dtype=np.uint8)


@pytest.fixture
def gray() -> np.ndarray:
    return np.random.default_rng(2).integers(0, 256, (48, 64), dtype=np.uint8)


EDGE_IMAGES = {
    "gray 1x1": np.zeros((1, 1), np.uint8),
    "color 1x1": np.zeros((1, 1, 3), np.uint8),
    "gray 3x3": np.arange(9, dtype=np.uint8).reshape(3, 3),
    "color 3x3": np.full((3, 3, 3), 200, np.uint8),
    "uniform gray": np.full((20, 30), 128, np.uint8),
    "uniform color": np.full((20, 30, 3), 77, np.uint8),
}


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])
