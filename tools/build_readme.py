"""Render docs/README_source.md to docs/README.pdf (A4) and fail if it is longer than 2 pages.

    .venv/bin/python tools/make_ui_map.py      # refresh docs/ui_map.png first
    .venv/bin/python tools/build_readme.py

Uses only Qt (QTextDocument markdown import + QPdfWriter), no extra dependencies.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SOURCE = DOCS / "README_source.md"
OUT = DOCS / "README.pdf"
MAX_PAGES = 2

from PySide6.QtCore import QMarginsF, QRectF, QSizeF, QUrl  # noqa: E402
from PySide6.QtGui import (QFont, QGuiApplication, QPageLayout, QPageSize, QPainter, QPdfWriter,  # noqa: E402
                           QTextCharFormat, QTextCursor, QTextDocument, QTextFrameFormat, QTextLength,
                           QTextTableFormat)

BODY_PT = 8.4
HEADING_PT = {1: 15.0, 2: 10.6, 3: 9.4}
ACCENT = "#6C9A8B"


def build_document(width: float) -> QTextDocument:
    doc = QTextDocument()
    doc.setBaseUrl(QUrl.fromLocalFile(str(DOCS) + "/"))  # resolves ui_map.png
    font = QFont("Arial")  # embeds with a correct text layer (the macOS UI font loses letters when copied)
    font.setPointSizeF(BODY_PT)
    doc.setDefaultFont(font)
    doc.setDocumentMargin(0)
    doc.setMarkdown(SOURCE.read_text(encoding="utf-8"))
    doc.setPageSize(QSizeF(width, 10_000))
    _style_blocks(doc, width)
    _style_tables(doc)
    return doc


def _style_blocks(doc: QTextDocument, width: float) -> None:
    """Compact headings and paragraphs; the UI map spans the text width."""
    block = doc.begin()
    while block.isValid():
        cursor = QTextCursor(block)
        fmt = block.blockFormat()
        level = fmt.headingLevel()
        if level:
            fmt.setTopMargin(7 if level > 1 else 0)
            fmt.setBottomMargin(2)
            cursor.setBlockFormat(fmt)
            cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
            char = QTextCharFormat()
            char.setFontPointSize(HEADING_PT.get(level, BODY_PT))
            char.setFontWeight(QFont.Weight.Bold)
            if level == 2:
                char.setForeground(QGuiApplication.palette().text())
            cursor.mergeCharFormat(char)
        else:
            fmt.setTopMargin(0)
            fmt.setBottomMargin(3)
            cursor.setBlockFormat(fmt)
        for rng in block.textFormats():  # character runs of this block; images are runs too
            if rng.format.isImageFormat():
                img = rng.format.toImageFormat()
                img.setWidth(width)
                img.setHeight(width * 900 / 1440)  # the UI map is a 1440×900 screenshot
                c = QTextCursor(doc)
                c.setPosition(block.position() + rng.start)
                c.setPosition(block.position() + rng.start + rng.length, QTextCursor.MoveMode.KeepAnchor)
                c.setCharFormat(img)
        block = block.next()


def _style_tables(doc: QTextDocument) -> None:
    seen = set()
    block = doc.begin()
    while block.isValid():
        table = QTextCursor(block).currentTable()
        if table is not None and id(table) not in seen:
            seen.add(id(table))
            fmt = QTextTableFormat(table.format())
            fmt.setBorder(0.5)
            fmt.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
            fmt.setCellPadding(2.5)
            fmt.setCellSpacing(0)
            fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
            fmt.setColumnWidthConstraints([QTextLength(QTextLength.Type.PercentageLength, w) for w in (15, 76, 9)])
            table.setFormat(fmt)
        block = block.next()


def main() -> int:
    _app = QGuiApplication.instance() or QGuiApplication([])
    writer = QPdfWriter(str(OUT))
    writer.setResolution(72)  # 1 device unit = 1 point
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                     QMarginsF(15, 12, 15, 12), QPageLayout.Unit.Millimeter))
    writer.setTitle("Metamorphosis — README")
    writer.setCreator("Metamorphosis tools/build_readme.py")
    w, h = float(writer.width()), float(writer.height())
    doc = build_document(w)
    doc.setPageSize(QSizeF(w, h))
    pages = doc.pageCount()
    painter = QPainter(writer)
    for page in range(pages):
        if page:
            writer.newPage()
        painter.save()
        painter.translate(0, -page * h)
        doc.drawContents(painter, QRectF(0, page * h, w, h))
        painter.restore()
    painter.end()
    print(f"Wrote {OUT} ({pages} page{'s' if pages != 1 else ''})")
    if pages > MAX_PAGES:
        print(f"ERROR: README.pdf must be at most {MAX_PAGES} pages; shorten docs/README_source.md.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
