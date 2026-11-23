"""Image panels: a QGraphicsView with zoom/pan inside a framed panel with a title bar."""

from __future__ import annotations

import math

import cv2
import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel,
                               QStackedWidget, QVBoxLayout, QWidget)

from core.utils import describe

MIN_ZOOM, MAX_ZOOM = 0.02, 64.0


def to_qimage(img: np.ndarray) -> QImage:
    """numpy (H×W gray or H×W×3 BGR, uint8) -> an independent QImage copy.

    Qt expects RGB order and a known row stride; `.copy()` detaches the QImage
    from the numpy buffer, which may be freed afterwards.
    """
    if img.ndim == 2:
        gray = np.ascontiguousarray(img)
        h, w = gray.shape
        return QImage(gray.data, w, h, gray.strides[0], QImage.Format.Format_Grayscale8).copy()
    rgb = np.ascontiguousarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888).copy()


class ImageView(QGraphicsView):
    """Zoom with the mouse wheel, pan by dragging. Reports the pixel under the cursor."""

    hovered = Signal(int, int)  # image (x, y); (-1, -1) when outside
    pressed = Signal()
    zoomChanged = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem()
        self._scene.addItem(self._item)
        self._fit_mode = True
        self._size: tuple[int, int] | None = None
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMouseTracking(True)

    def set_image(self, img: np.ndarray) -> None:
        pix = QPixmap.fromImage(to_qimage(img))
        new_size = (pix.width(), pix.height())
        self._item.setPixmap(pix)
        self._scene.setSceneRect(QRectF(pix.rect()))
        if self._fit_mode or new_size != self._size:
            self._size = new_size
            self.fit()
        self._size = new_size

    def zoom(self) -> float:
        return self.transform().m11()

    def set_zoom(self, z: float) -> None:
        z = min(MAX_ZOOM, max(MIN_ZOOM, z))
        factor = z / self.zoom()
        self.scale(factor, factor)
        self._fit_mode = False
        self._update_sampling()
        self.zoomChanged.emit(self.zoom())

    def fit(self) -> None:
        if self._size is None:
            return
        self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)
        self._fit_mode = True
        self._update_sampling()
        self.zoomChanged.emit(self.zoom())

    def actual_size(self) -> None:
        self.resetTransform()
        self._fit_mode = False
        self._update_sampling()
        self.zoomChanged.emit(1.0)

    def _update_sampling(self) -> None:
        # Smooth when shrinking; nearest neighbour when enlarging so pixels stay crisp squares.
        mode = Qt.TransformationMode.SmoothTransformation if self.zoom() < 1 else Qt.TransformationMode.FastTransformation
        self._item.setTransformationMode(mode)

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt override)
        steps = event.angleDelta().y() / 120.0
        if steps:
            self.set_zoom(self.zoom() * (1.25 ** steps))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._fit_mode:
            self.fit()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.pressed.emit()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        super().mouseMoveEvent(event)
        if self._size is None:
            return
        pt = self.mapToScene(event.position().toPoint())
        x, y = math.floor(pt.x()), math.floor(pt.y())
        w, h = self._size
        self.hovered.emit(*((x, y) if 0 <= x < w and 0 <= y < h else (-1, -1)))

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.hovered.emit(-1, -1)
        super().leaveEvent(event)


class ImagePanel(QFrame):
    """'ORIGINAL' / 'RESULT' panel: title bar + placeholder or image view."""

    activated = Signal()

    def __init__(self, title: str, placeholder: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ImagePanel")
        self.setProperty("active", False)
        self.title = QLabel(title.upper())
        self.title.setObjectName("PanelTitle")
        self.info = QLabel("")
        self.info.setObjectName("PanelInfo")
        header = QHBoxLayout()
        header.setContentsMargins(12, 8, 12, 6)
        header.addWidget(self.title)
        header.addStretch(1)
        header.addWidget(self.info)
        self.view = ImageView()
        self.view.pressed.connect(self.activated)
        self.stack = QStackedWidget()
        self.stack.addWidget(placeholder)
        self.stack.addWidget(self.view)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(0)
        lay.addLayout(header)
        lay.addWidget(self.stack, 1)

    def set_image(self, img: np.ndarray | None) -> None:
        if img is None:
            self.stack.setCurrentIndex(0)
            self.info.setText("")
            return
        self.view.set_image(img)
        self.stack.setCurrentIndex(1)
        self.info.setText(describe(img))

    def set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.activated.emit()
        super().mousePressEvent(event)
