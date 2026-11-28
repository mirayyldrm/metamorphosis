"""Help → Quick Start and Help → Shortcuts."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QWidget

QUICK_START = """
<h3>Quick start</h3>
<ol>
<li><b>Open an image:</b> Ctrl+O, drag a file onto the window, or one of the 7 generated samples: <b>Samples ▾</b> in the toolbar (also File → Open Sample).</li>
<li><b>Pick an operation</b> on the left. A–F are the required groups; the Labs below them extend the chapters.
    Ctrl+K searches by name.</li>
<li><b>Adjust its parameters.</b> The Result updates live; <b>Apply</b> keeps it, <b>Cancel</b> drops it.
    Operations with no parameters (flips, negative…) apply on click.</li>
<li><b>Operations chain</b> on the Result. Undo (Ctrl+Z), redo (Ctrl+Y), click a step in <b>History</b>,
    or Reset (Ctrl+R) at any time.</li>
<li><b>Read the Theory panel:</b> formula, explanation, the transfer curve or kernel, and <i>Show code</i>
    with the current values.</li>
<li><b>Compare:</b> click a panel to see its histogram; try the <i>Split</i> and <i>Difference</i> views in the
    toolbar; zoom past 32× to read pixel values.</li>
<li><b>Save</b> the Result (Ctrl+S) or <i>File → Export Comparison</i> for both images side by side.</li>
<li><b>Webcam:</b> the <b>Webcam</b> button in the toolbar (also Tools → Webcam Live Mode) applies the selected
    operation to the camera image live; <i>Snapshot → Original</i> keeps a frame.</li>
</ol>
"""

SHORTCUTS = [
    ("Ctrl+O", "Open an image"),
    ("Ctrl+S / Ctrl+Shift+S", "Save Result / Save Result As"),
    ("Ctrl+Z", "Undo"),
    ("Ctrl+Shift+Z or Ctrl+Y", "Redo"),
    ("Ctrl+R", "Reset to Original"),
    ("Ctrl+K", "Search operations"),
    ("Enter (in the list)", "Apply an operation without parameters"),
    ("F", "Fit both images"),
    ("1", "Actual size (100 %)"),
    ("Mouse wheel / drag", "Zoom / pan (both panels follow when Sync is on)"),
    ("Click on the image", "Set the seed of Region Growing / pick the color of Color Slicing"),
    ("F1", "Quick start"),
]


def _box(parent: QWidget, title: str, html: str) -> QMessageBox:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.TextFormat.RichText)
    box.setText(html)
    box.setStyleSheet("QLabel#qt_msgbox_label { min-width: 460px; }")
    return box


def quick_start_box(parent: QWidget) -> QMessageBox:
    return _box(parent, "Quick Start", QUICK_START)


def shortcuts_box(parent: QWidget) -> QMessageBox:
    rows = "".join(f"<tr><td style='padding:2px 14px 2px 0'><b>{k}</b></td><td>{v}</td></tr>" for k, v in SHORTCUTS)
    return _box(parent, "Keyboard Shortcuts", f"<h3>Keyboard shortcuts</h3><table>{rows}</table>")
