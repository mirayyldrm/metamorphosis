"""Webcam live mode (Tier 3): the selected operation applied to the camera stream.

Uses cv2.VideoCapture (OpenCV videoio). If no camera opens, the main window
tells the user and disables the menu entry.
"""

from __future__ import annotations

import sys
from typing import Any, Callable

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from app.image_view import to_qimage
from core import registry as R
from core.registry import Operation

MAX_WIDTH = 640  # frames are scaled down so every operation keeps up with the stream
VIEW_W, VIEW_H = 480, 360
MAX_FAILED_READS = 30  # ~1 s without a frame: the camera is blocked or busy

CAMERA_HELPS = {
    "win32": ("If a camera is connected, Windows may be blocking it:\n"
              "  1. Open Settings → Privacy & security → Camera.\n"
              "  2. Turn on \"Camera access\" and \"Let desktop apps access your camera\".\n"
              "  3. Close other apps that use the camera (Teams, Zoom, the Camera app).\n"
              "Then restart Metamorphosis and try again."),
    "darwin": ("If a camera is connected, macOS may be blocking it:\n"
               "  1. Open System Settings → Privacy & Security → Camera.\n"
               "  2. Turn on the app that started Metamorphosis (e.g. Terminal when you run it from source).\n"
               "     macOS asks only once; if nothing is listed, start Metamorphosis from Terminal and allow it.\n"
               "  3. Close other apps that use the camera (FaceTime, Zoom, Photo Booth).\n"
               "Then restart Metamorphosis and try again."),
}
OTHER_HELP = ("If a camera is connected, check that your user may access it (e.g. the 'video' group) and that no "
              "other app is using it, then restart Metamorphosis and try again.")


def camera_help(platform: str | None = None) -> str:
    """How to unblock the camera on this operating system."""
    return CAMERA_HELPS.get(platform or sys.platform, OTHER_HELP)


def open_camera(index: int = 0):
    """A cv2.VideoCapture that is open, or None. DirectShow on Windows opens much faster than the default."""
    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        cap.release()
        return None
    return cap


class WebcamDialog(QDialog):
    def __init__(self, capture, current_op: Callable[[], tuple[Operation | None, dict[str, Any]]],
                 on_snapshot: Callable[[np.ndarray], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Webcam live mode")
        self.capture, self._current_op, self._on_snapshot = capture, current_op, on_snapshot
        self.frame: np.ndarray | None = None
        self._failed_reads = 0
        self.camera_view, self.result_view = QLabel(), QLabel()
        for v in (self.camera_view, self.result_view):
            v.setFixedSize(VIEW_W, VIEW_H)
            v.setAlignment(Qt.AlignmentFlag.AlignCenter)
            v.setStyleSheet("background: black;")
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        snap = QPushButton("Snapshot → Original")
        snap.setToolTip("Use the current camera frame as the image in the main window")
        snap.clicked.connect(self._snapshot)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        views = QHBoxLayout()
        for caption, view in (("CAMERA", self.camera_view), ("RESULT (selected operation)", self.result_view)):
            col = QVBoxLayout()
            title = QLabel(caption)
            title.setObjectName("SectionLabel")
            col.addWidget(title)
            col.addWidget(view)
            views.addLayout(col)
        buttons = QHBoxLayout()
        buttons.addWidget(self.status, 1)
        buttons.addWidget(snap)
        buttons.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addLayout(views)
        lay.addLayout(buttons)
        self.timer = QTimer(self)
        self.timer.setInterval(33)  # ~30 frames per second
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def tick(self) -> None:
        ok, frame = self.capture.read()
        if not ok or frame is None:
            self._failed_reads += 1
            self.status.setText("Waiting for the camera…")
            if self._failed_reads >= MAX_FAILED_READS:  # opened, but no pictures: blocked or in use
                self.timer.stop()
                self.status.setText("The camera sends no pictures.")
                QMessageBox.warning(self, "Camera not available",
                                    "The camera opened but sends no pictures.\n\n" + camera_help())
            return
        self._failed_reads = 0
        h, w = frame.shape[:2]
        if w > MAX_WIDTH:
            frame = cv2.resize(frame, (MAX_WIDTH, round(h * MAX_WIDTH / w)), interpolation=cv2.INTER_AREA)
        self.frame = frame
        self._show(self.camera_view, frame)
        op, params = self._current_op()
        if op is None:
            self._show(self.result_view, frame)
            self.status.setText("Select an operation in the main window to apply it live.")
            return
        if op.heavy:
            self._show(self.result_view, frame)
            self.status.setText(f"{op.name} is too slow for live video; use a snapshot instead.")
            return
        try:
            res = R.run(op, frame, params)
        except Exception as exc:  # a bad frame or parameter must not stop the stream
            self.status.setText(f"{op.name} failed: {exc}")
            return
        self._show(self.result_view, res.image)
        self.status.setText(f"{op.name} · {res.ms:.1f} ms per frame")

    @staticmethod
    def _show(label: QLabel, img: np.ndarray) -> None:
        pix = QPixmap.fromImage(to_qimage(img)).scaled(VIEW_W, VIEW_H, Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation)
        label.setPixmap(pix)

    def _snapshot(self) -> None:
        if self.frame is not None:
            self._on_snapshot(self.frame.copy())

    def closeEvent(self, event) -> None:  # noqa: N802
        self.timer.stop()
        self.capture.release()
        super().closeEvent(event)
