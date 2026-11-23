"""Generate src/assets/app.ico, app.png and splash.png from the code-drawn icon.

    .venv/bin/python tools/make_icon.py [variant]     # variant: nested (default) or strip

The .ico holds PNG-compressed images at 16–256 px (supported since Windows Vista),
written by hand so no extra dependency is needed.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter  # noqa: E402

from app.icon import ICON_SIZES, ICON_VARIANT, draw_icon  # noqa: E402
from app.theme import DARK  # noqa: E402

ASSETS = ROOT / "src" / "assets"


def png_bytes(img: QImage) -> bytes:
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


def write_ico(path: Path, variant: str) -> None:
    pngs = [(s, png_bytes(draw_icon(s, variant))) for s in ICON_SIZES]
    header = struct.pack("<HHH", 0, 1, len(pngs))       # reserved, type=icon, count
    offset = len(header) + 16 * len(pngs)
    entries, blobs = b"", b""
    for size, data in pngs:
        dim = 0 if size >= 256 else size                 # 0 means 256 in the ICO format
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    path.write_bytes(header + entries + blobs)


def make_splash(variant: str) -> QImage:
    w, h = 520, 300
    img = QImage(w, h, QImage.Format.Format_RGB32)
    img.fill(QColor(DARK.bg))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QColor(DARK.border))
    p.drawRect(0, 0, w - 1, h - 1)
    p.drawImage(40, (h - 128) // 2, draw_icon(128, variant))
    title = QFont()
    title.setPixelSize(34)
    title.setBold(True)
    p.setFont(title)
    p.setPen(QColor(DARK.text))
    p.drawText(QRect(196, 96, 300, 44), Qt.AlignmentFlag.AlignVCenter, "Metamorphosis")
    sub = QFont()
    sub.setPixelSize(16)
    p.setFont(sub)
    p.setPen(QColor(DARK.muted))
    p.drawText(QRect(198, 142, 300, 26), Qt.AlignmentFlag.AlignVCenter, "COMP 4360 Image Lab")
    small = QFont()
    small.setPixelSize(13)
    p.setFont(small)
    p.drawText(QRect(198, 190, 300, 22), Qt.AlignmentFlag.AlignVCenter, "Loading…")
    p.end()
    return img


def main() -> int:
    variant = sys.argv[1] if len(sys.argv) > 1 else ICON_VARIANT
    _app = QGuiApplication.instance() or QGuiApplication([])
    ASSETS.mkdir(parents=True, exist_ok=True)
    write_ico(ASSETS / "app.ico", variant)
    draw_icon(256, variant).save(str(ASSETS / "app.png"))
    make_splash(variant).save(str(ASSETS / "splash.png"))
    print(f"Wrote app.ico, app.png and splash.png ({variant}) to {ASSETS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
