"""The app icon, drawn in code: an original square → hexagon motif (no artwork is copied).

- `draw_icon`: the app icon — a square inside a half-morphed shape inside a
  hexagon, like successive dilations (Ch.4). Chosen by Miray (23 Nov).
- `draw_strip`: three tiles on a diagonal morphing square → hexagon; artwork
  for the About dialog and the Windows splash screen.
- `draw_webcam`: the small webcam glyph of the toolbar's Webcam button, in the
  theme's text color (drawn, not an emoji, so it looks the same on Windows).
The icon and the strip use the Magritte, Caravaggio and Escher accents.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from core.registry import CARAVAGGIO, ESCHER, MAGRITTE
from core.samples import morph_outline

TILE = "#1B1916"
TILE_EDGE = "#3D3832"
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
# (morph t, size relative to the icon, color): outer hexagon → half-morph → inner square
LAYERS = ((1.0, 0.33, ESCHER), (0.5, 0.215, CARAVAGGIO), (0.0, 0.115, MAGRITTE))
# (morph t, color) along the diagonal of the strip motif: square → half-morph → hexagon
STRIP = ((0.0, MAGRITTE), (0.5, CARAVAGGIO), (1.0, ESCHER))


def _shape(cx: float, cy: float, size: float, t: float) -> QPolygonF:
    pts = morph_outline(t, n=120)
    return QPolygonF([QPointF(cx + size * x, cy - size * y) for x, y in pts])


def _tile(size: int) -> tuple[QImage, QPainter]:
    """Transparent canvas with the dark rounded tile both motifs sit on."""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    m = size * 0.04
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(m, m, size - 2 * m, size - 2 * m), size * 0.22, size * 0.22)
    p.fillPath(tile, QColor(TILE))
    if size >= 48:
        p.setPen(QPen(QColor(TILE_EDGE), max(1.0, size / 128)))
        p.drawPath(tile)
    p.setPen(Qt.PenStyle.NoPen)
    return img, p


def draw_icon(size: int) -> QImage:
    """The app icon at `size`×`size` pixels: nested hexagon ⊃ half-morph ⊃ square."""
    img, p = _tile(size)
    c = size / 2
    for t, scale, color in LAYERS:
        p.setBrush(QBrush(QColor(color)))
        p.drawPolygon(_shape(c, c, size * scale, t))
    p.end()
    return img


def draw_strip(size: int) -> QImage:
    """The strip motif at `size`×`size` pixels: square → hexagon along the diagonal."""
    img, p = _tile(size)
    for i, (t, color) in enumerate(STRIP):
        pos = size * (0.27 + 0.23 * i)
        p.setBrush(QBrush(QColor(color)))
        p.drawPolygon(_shape(pos, pos, size * 0.115, t))
    p.end()
    return img


def draw_webcam(size: int, color: str) -> QImage:
    """A webcam (round head with its lens, on a stand) at `size`×`size` pixels, designed on a 16×16 grid."""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 16
    pen = QPen(QColor(color), 1.5 * s)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawEllipse(QPointF(8 * s, 6.75 * s), 5 * s, 5 * s)                  # head
    p.drawLine(QPointF(8 * s, 11.75 * s), QPointF(8 * s, 14.25 * s))         # neck
    p.drawLine(QPointF(4.75 * s, 14.25 * s), QPointF(11.25 * s, 14.25 * s))  # base
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(color)))
    p.drawEllipse(QPointF(8 * s, 6.75 * s), 2 * s, 2 * s)                  # lens
    p.end()
    return img


def webcam_icon(color: str, size: int = 16) -> QIcon:
    """The webcam glyph at 1×, 1.5×, 2× and 3× of `size` px, so it stays sharp on high-DPI screens."""
    icon = QIcon()
    for s in (size, round(size * 1.5), size * 2, size * 3):
        icon.addPixmap(QPixmap.fromImage(draw_webcam(s, color)))
    return icon


def app_icon() -> QIcon:
    icon = QIcon()
    for s in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(draw_icon(s)))
    return icon
