"""Image panels: a QGraphicsView with zoom/pan inside a framed panel with a title bar."""

from __future__ import annotations

import math

import cv2
import numpy as np
from PySide6.QtCore import QObject, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QFrame, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel,
                               QPushButton, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from app.elided_label import ElidedLabel
from core.utils import describe

MIN_ZOOM, MAX_ZOOM = 0.02, 64.0
GRID_ZOOM, VALUE_ZOOM = 16.0, 32.0  # pixel borders from 16×, pixel values from 32× (Ch.1: an image is a matrix)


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
    clicked = Signal(int, int)  # a click (not a drag) on image pixel (x, y)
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
        self._array: np.ndarray | None = None
        self._divider: float | None = None
        self.divider_color = "#6C9A8B"
        self._quiet = False  # True while the view is changed programmatically
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)  # grid redraws on pan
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
        self._array = img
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

    def set_divider(self, x: float | None) -> None:
        """Vertical line at image column x (split / wipe view); None hides it."""
        self._divider = x
        self.viewport().update()

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802
        if self._size is None:
            return
        w, h = self._size
        if self._divider is not None:
            pen = QPen(QColor(self.divider_color), 2)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawLine(QPointF(self._divider, 0), QPointF(self._divider, h))
        z = self.zoom()
        if z < GRID_ZOOM or self._array is None:
            return
        x0, y0 = max(0, math.floor(rect.left())), max(0, math.floor(rect.top()))
        x1, y1 = min(w, math.ceil(rect.right())), min(h, math.ceil(rect.bottom()))
        pen = QPen(QColor(128, 128, 128, 160), 1)
        pen.setCosmetic(True)
        painter.setPen(pen)
        for x in range(x0, x1 + 1):
            painter.drawLine(QPointF(x, y0), QPointF(x, y1))
        for y in range(y0, y1 + 1):
            painter.drawLine(QPointF(x0, y), QPointF(x1, y))
        if z >= VALUE_ZOOM:
            self._draw_values(painter, x0, y0, x1, y1, z)

    def _draw_values(self, painter: QPainter, x0: int, y0: int, x1: int, y1: int, z: float) -> None:
        """Write each pixel's value inside it (gray: one number; color: R, G, B on three lines)."""
        img = self._array
        color = img.ndim == 3
        painter.save()
        painter.resetTransform()  # draw in screen pixels so the text doesn't scale with the zoom
        font = QFont()
        font.setPixelSize(max(7, int(z / (4.2 if color else 3.2))))
        painter.setFont(font)
        for y in range(y0, y1):
            for x in range(x0, x1):
                v = img[y, x]
                if color:
                    b, g, r = (int(c) for c in v[:3])
                    text, lum = f"{r}\n{g}\n{b}", 0.299 * r + 0.587 * g + 0.114 * b
                else:
                    text, lum = str(int(v)), float(v)
                painter.setPen(QColor("black" if lum > 128 else "white"))
                tl = self.mapFromScene(QPointF(x, y))
                br = self.mapFromScene(QPointF(x + 1, y + 1))
                painter.drawText(QRect(tl, br), Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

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
        self._press_pos = event.position()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        super().mouseReleaseEvent(event)
        start = getattr(self, "_press_pos", None)
        if start is None or self._size is None or event.button() != Qt.MouseButton.LeftButton:
            return
        if (event.position() - start).manhattanLength() <= 3:  # a click, not a pan
            pt = self.mapToScene(event.position().toPoint())
            x, y = math.floor(pt.x()), math.floor(pt.y())
            if 0 <= x < self._size[0] and 0 <= y < self._size[1]:
                self.clicked.emit(x, y)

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
    """Keeps the Original and Result views in step.

    Same image size: one common scale and the same pixel at the center, so the
    images compare pixel for pixel. Different sizes (after rotate, scale, …):
    each panel fits itself, and zoom and pan follow relatively — the same
    multiple of each panel's fit scale and the same relative position — so a
    huge Result never shrinks the Original to a dot.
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
        # Hidden panels (the Original during the split view) don't take part.
        return [v for v in self.views if v.has_image and v.isVisibleTo(v.window())]

    @staticmethod
    def same_size(views: list[ImageView]) -> bool:
        return len({v._size for v in views}) <= 1

    def _follow(self, src: ImageView) -> None:
        if not self.enabled:
            return
        for dst in self._shown():
            if dst is src:
                continue
            if dst._size == src._size:
                dst.set_view(src.zoom(), src.center(), fit=src.fit_mode)
            elif src.fit_mode:
                dst.fit()
            else:  # relative: same multiple of the fit scale, same relative position
                relative = src.zoom() / src.fit_scale()
                c = src.center()
                (sw, sh), (dw, dh) = src._size, dst._size
                dst.set_view(relative * dst.fit_scale(), QPointF(c.x() / sw * dw, c.y() / sh * dh))

    def _fit_requested(self, view: ImageView) -> None:
        if self.enabled:
            self.fit_all()
        else:
            view.fit()

    def fit_all(self) -> None:
        shown = self._shown()
        if not shown:
            return
        if self.enabled and self.same_size(shown):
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
    """'ORIGINAL' / 'RESULT' panel: title bar + placeholder or image view.

    The Result panel also shows the steps applied since the Original and a
    "Start from Original" button, so chaining is always visible.
    """

    activated = Signal()
    startFromOriginal = Signal()

    def __init__(self, title: str, placeholder: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ImagePanel")
        self.setProperty("active", False)
        self.title = QLabel(title.upper())
        self.title.setObjectName("PanelTitle")
        self.info = QLabel("")
        self.info.setObjectName("PanelInfo")
        self._title = title.upper()
        # Wipe position for the split view (shown only in that mode).
        self.split_slider = QSlider(Qt.Orientation.Horizontal)
        self.split_slider.setRange(0, 100)
        self.split_slider.setValue(50)
        self.split_slider.setFixedWidth(160)
        self.split_slider.setToolTip("Move the wipe: Original on the left, Result on the right")
        self.split_slider.setVisible(False)
        header = QHBoxLayout()
        header.setContentsMargins(12, 8, 12, 6)
        header.setSpacing(10)
        header.addWidget(self.title)
        self.chain = ElidedLabel("")  # shortened with '…' so it never runs into the button or the size
        self.chain.setObjectName("ChainLabel")
        self.chain.setMinimumWidth(40)
        self.start_btn = QPushButton("↺ Start from Original")
        self.start_btn.setObjectName("StartButton")
        self.start_btn.setToolTip("Go back to the Original (like Reset; Ctrl+Z undoes it)")
        self.start_btn.clicked.connect(self.startFromOriginal)
        self.start_btn.setVisible(False)
        header.addWidget(self.chain, 1)  # also the stretch that keeps the size on the right
        header.addWidget(self.start_btn)
        header.addWidget(self.split_slider)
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

    def set_chain(self, text: str, tooltip: str = "") -> None:
        """Steps applied since the Original ('' hides the label and the button)."""
        self.chain.setText(f"·  {text}" if text else "")
        self.chain.setToolTip(tooltip)
        self.start_btn.setVisible(bool(text))

    def set_title(self, text: str | None = None) -> None:
        """Panel caption; None restores the default ('ORIGINAL' / 'RESULT')."""
        self.title.setText(text.upper() if text else self._title)

    def set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.activated.emit()
        super().mousePressEvent(event)
