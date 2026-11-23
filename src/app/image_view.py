"""Image panels: a QGraphicsView with zoom/pan inside a framed panel with a title bar."""

from __future__ import annotations

import math

import cv2
import numpy as np
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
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
    viewChanged = Signal()      # the user zoomed or panned (used to sync the other panel)
    fitRequested = Signal()     # in fit mode and the image or viewport size changed

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem()
        self._scene.addItem(self._item)
        self.fit_mode = True
        self._size: tuple[int, int] | None = None
        self._quiet = False  # True while the view is changed programmatically
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMouseTracking(True)
        self.horizontalScrollBar().valueChanged.connect(self._scrolled)
        self.verticalScrollBar().valueChanged.connect(self._scrolled)

    @property
    def has_image(self) -> bool:
        return self._size is not None

    def set_image(self, img: np.ndarray) -> None:
        """Show `img`. Keeps the current zoom unless in fit mode or the size changed."""
        pix = QPixmap.fromImage(to_qimage(img))
        new_size = (pix.width(), pix.height())
        self._quiet = True
        self._item.setPixmap(pix)
        self._scene.setSceneRect(QRectF(pix.rect()))
        self._quiet = False
        size_changed = new_size != self._size
        self._size = new_size
        if self.fit_mode or size_changed:
            self.fit_mode = True
            self.fitRequested.emit()

    def zoom(self) -> float:
        return self.transform().m11()

    def center(self) -> QPointF:
        """Scene (= image pixel) point at the middle of the viewport."""
        return self.mapToScene(self.viewport().rect().center())

    def fit_scale(self) -> float:
        """Zoom at which the whole image fits this viewport."""
        if self._size is None:
            return 1.0
        w, h = self._size
        vp = self.viewport().size()
        return min(MAX_ZOOM, max(MIN_ZOOM, min((vp.width() - 4) / w, (vp.height() - 4) / h)))

    def set_view(self, zoom: float, center: QPointF | None = None, fit: bool = False) -> None:
        """Set zoom and center programmatically (does not emit viewChanged)."""
        z = min(MAX_ZOOM, max(MIN_ZOOM, zoom))
        self._quiet = True
        try:
            self.resetTransform()
            self.scale(z, z)
            self.centerOn(center if center is not None else self._scene.sceneRect().center())
        finally:
            self._quiet = False
        self.fit_mode = fit
        self._update_sampling()
        self.zoomChanged.emit(z)

    def fit(self) -> None:
        self.set_view(self.fit_scale(), fit=True)

    def zoom_by(self, factor: float) -> None:
        """User zoom around the mouse position (wheel); the other panel follows if synced."""
        z = min(MAX_ZOOM, max(MIN_ZOOM, self.zoom() * factor))
        self.scale(z / self.zoom(), z / self.zoom())
        self.fit_mode = False
        self._update_sampling()
        self.zoomChanged.emit(self.zoom())
        self.viewChanged.emit()

    def _scrolled(self) -> None:
        if not self._quiet and self._size is not None:
            self.viewChanged.emit()

    def _update_sampling(self) -> None:
        # Smooth when shrinking; nearest neighbour when enlarging so pixels stay crisp squares.
        mode = Qt.TransformationMode.SmoothTransformation if self.zoom() < 1 else Qt.TransformationMode.FastTransformation
        self._item.setTransformationMode(mode)

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt override)
        steps = event.angleDelta().y() / 120.0
        if steps and self._size is not None:
            self.zoom_by(1.25 ** steps)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.fit_mode and self._size is not None:
            self.fitRequested.emit()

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


class ViewSync(QObject):
    """Keeps the Original and Result views at the same zoom and center.

    With sync on, "fit" uses one common scale (the smaller of the two fit
    scales), so the same image looks the same size in both panels.
    """

    def __init__(self, views: tuple[ImageView, ...], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.views = views
        self.enabled = True
        for v in views:
            v.viewChanged.connect(lambda v=v: self._follow(v))
            v.fitRequested.connect(lambda v=v: self._fit_requested(v))

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        if on:
            self.fit_all()

    def _shown(self) -> list[ImageView]:
        return [v for v in self.views if v.has_image]

    def _follow(self, src: ImageView) -> None:
        if not self.enabled:
            return
        for dst in self._shown():
            if dst is not src:
                dst.set_view(src.zoom(), src.center(), fit=src.fit_mode)

    def _fit_requested(self, view: ImageView) -> None:
        if self.enabled:
            self.fit_all()
        else:
            view.fit()

    def fit_all(self) -> None:
        shown = self._shown()
        if not shown:
            return
        if self.enabled:
            z = min(v.fit_scale() for v in shown)
            for v in shown:
                v.set_view(z, fit=True)
        else:
            for v in shown:
                v.fit()

    def actual_size_all(self) -> None:
        for v in self._shown():
            v.set_view(1.0)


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
        self.stack.setCurrentIndex(1)
        self.view.set_image(img)
        self.info.setText(describe(img))

    def set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.activated.emit()
        super().mousePressEvent(event)
