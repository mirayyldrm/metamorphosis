"""The "Gallery" theme: warm dark (default) and warm light, sharing the painter accents.

Contrast rule: accent colors are used for stripes, borders, slider fills and
selection tints, never for body text, because some accents (Mondrian yellow,
Caravaggio gold, Botticelli pink) are unreadable as text on the light theme.
Text on an accent fill picks black or white, whichever contrasts more.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from core.registry import ESCHER


@dataclass(frozen=True)
class ThemeColors:
    key: str
    bg: str       # window background
    panel: str    # panels, docks, headers
    field: str    # inputs and buttons
    hover: str
    border: str
    canvas: str   # behind the images
    text: str
    muted: str
    accent: str = ESCHER


DARK = ThemeColors("dark", bg="#1B1916", panel="#25221E", field="#2F2B26", hover="#3A352F",
                   border="#3D3832", canvas="#141210", text="#EDE6DA", muted="#A0978A")
LIGHT = ThemeColors("light", bg="#F3EEE5", panel="#FBF8F1", field="#FFFDF8", hover="#EFE8DC",
                    border="#D9D0C2", canvas="#E7E0D3", text="#2B2722", muted="#6E6559")
THEMES = {"dark": DARK, "light": LIGHT}


def _luminance(hex_color: str) -> float:
    """Relative luminance (WCAG 2) of a #RRGGBB color."""
    c = QColor(hex_color)
    def lin(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c.redF()) + 0.7152 * lin(c.greenF()) + 0.0722 * lin(c.blueF())


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def on_accent(accent: str) -> str:
    """Text color for a label sitting on an accent fill."""
    dark, white = DARK.bg, "#FFFFFF"
    return dark if contrast(accent, dark) >= contrast(accent, white) else white


def rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {int(round(alpha * 255))})"


def accent_rules(accent: str) -> str:
    """QSS for widgets that take a section's accent (slider fill, primary button)."""
    return f"""
    QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}
    QSlider::sub-page:horizontal:disabled {{ background: {rgba(accent, 0.3)}; }}
    QPushButton[primary="true"] {{ background: {accent}; color: {on_accent(accent)}; border-color: {accent}; }}
    QPushButton[primary="true"]:hover {{ border-color: {accent}; }}
    QPushButton[primary="true"]:disabled {{ background: {rgba(accent, 0.35)}; color: {on_accent(accent)}; }}
    #ResultNote {{ border-left: 3px solid {accent}; }}
    """


def stylesheet(c: ThemeColors) -> str:
    soft = rgba(c.accent, 0.22)
    return f"""
    QWidget {{ color: {c.text}; }}
    QMainWindow, QDialog {{ background: {c.bg}; }}
    QMainWindow::separator {{ background: {c.bg}; width: 6px; height: 6px; }}
    QMenuBar {{ background: {c.bg}; padding: 2px; }}
    QMenuBar::item {{ padding: 4px 10px; border-radius: 4px; }}
    QMenuBar::item:selected {{ background: {c.hover}; }}
    QMenu {{ background: {c.panel}; border: 1px solid {c.border}; padding: 4px; }}
    QMenu::item {{ padding: 5px 24px 5px 20px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {soft}; }}
    QMenu::item:disabled {{ color: {c.muted}; }}
    QMenu::separator {{ height: 1px; background: {c.border}; margin: 4px 8px; }}
    QToolBar {{ background: {c.bg}; border: none; spacing: 2px; padding: 4px 8px; }}
    QToolBar::separator {{ background: {c.border}; width: 1px; margin: 6px 6px; }}
    QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 4px 10px; }}
    QToolButton:hover {{ background: {c.hover}; border-color: {c.border}; }}
    QToolButton:pressed, QToolButton:checked {{ background: {soft}; }}
    QToolButton:disabled {{ color: {c.muted}; }}
    QToolButton#SamplesButton::menu-indicator {{ image: none; width: 0px; }}
    QStatusBar {{ background: {c.panel}; border-top: 1px solid {c.border}; color: {c.muted}; }}
    QStatusBar QLabel {{ color: {c.muted}; padding: 0 10px; }}
    QStatusBar::item {{ border: none; }}
    QDockWidget {{ color: {c.muted}; }}
    QDockWidget::title {{ background: {c.panel}; padding: 6px 10px; text-align: left; }}
    QTabWidget::pane {{ border: none; border-top: 1px solid {c.border}; background: {c.panel}; }}
    QTabWidget::tab-bar {{ left: 6px; }}
    QTabBar {{ background: {c.bg}; }}
    QTabBar::tab {{ background: {c.bg}; color: {c.muted}; padding: 6px 16px; border: none;
                    border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ color: {c.text}; border-bottom: 2px solid {c.accent}; }}
    QTabBar::tab:hover {{ color: {c.text}; }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {{
        background: {c.field}; border: 1px solid {c.border}; border-radius: 6px; padding: 4px 8px;
        selection-background-color: {c.accent}; selection-color: {on_accent(c.accent)}; }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {c.accent}; }}
    QComboBox QAbstractItemView {{ background: {c.panel}; border: 1px solid {c.border}; selection-background-color: {soft}; }}
    QPushButton {{ background: {c.field}; border: 1px solid {c.border}; border-radius: 6px; padding: 6px 14px; }}
    QPushButton:hover {{ background: {c.hover}; }}
    QPushButton:disabled {{ color: {c.muted}; background: {c.panel}; }}
    QPushButton[primary="true"] {{ font-weight: 600; }}
    QPushButton::menu-indicator {{ subcontrol-position: right center; right: 8px; }}
    QTreeWidget {{ background: {c.panel}; border: none; outline: 0; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: {c.border}; border-radius: 4px; min-height: 24px; min-width: 24px; }}
    QScrollBar::handle:hover {{ background: {c.muted}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c.border}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: {c.text}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
    QSlider::handle:horizontal:disabled {{ background: {c.border}; }}
    QLabel:disabled, QCheckBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {c.muted}; }}
    QToolTip {{ background: {c.panel}; color: {c.text}; border: 1px solid {c.border}; padding: 4px 6px; }}
    QSplitter::handle {{ background: {c.bg}; }}
    QGraphicsView {{ background: {c.canvas}; border: none; }}
    #ImagePanel {{ background: {c.panel}; border: 2px solid {c.border}; border-radius: 8px; }}
    #ImagePanel[active="true"] {{ border: 2px solid {c.accent}; }}
    #PanelTitle, #SectionLabel {{ color: {c.muted}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
    #PanelInfo, #Muted {{ color: {c.muted}; }}
    #ChainLabel {{ color: {c.text}; font-weight: 600; padding-left: 4px; }}
    #ResultNote {{ color: {c.text}; background: {c.bg}; border-left: 3px solid {c.accent}; border-radius: 3px; padding: 5px 8px; }}
    QPushButton#StartButton {{ padding: 2px 10px; border-color: {c.accent}; }}
    #OpTitle {{ font-size: 15px; font-weight: 600; }}
    #EmptyTitle {{ font-size: 16px; font-weight: 600; }}
    #SidePanel, #TheoryPanel {{ background: {c.panel}; }}
    QPushButton#MatrixCell {{ padding: 0; border-radius: 4px; font-weight: 600; }}
    QPushButton#MatrixCell[level="1"] {{ background: {c.text}; color: {c.panel}; }}
    QPushButton#MatrixCell[level="-1"] {{ background: {c.canvas}; color: {c.muted}; border-color: {c.muted}; }}
    """ + accent_rules(c.accent)


def apply_theme(app: QApplication, c: ThemeColors) -> None:
    """Fusion style + a palette (for native-drawn parts) + the stylesheet."""
    app.setStyle("Fusion")
    pal = QPalette()
    roles = {
        QPalette.ColorRole.Window: c.bg, QPalette.ColorRole.WindowText: c.text,
        QPalette.ColorRole.Base: c.field, QPalette.ColorRole.AlternateBase: c.panel,
        QPalette.ColorRole.Text: c.text, QPalette.ColorRole.Button: c.field,
        QPalette.ColorRole.ButtonText: c.text, QPalette.ColorRole.Highlight: c.accent,
        QPalette.ColorRole.HighlightedText: on_accent(c.accent), QPalette.ColorRole.ToolTipBase: c.panel,
        QPalette.ColorRole.ToolTipText: c.text, QPalette.ColorRole.PlaceholderText: c.muted,
        QPalette.ColorRole.Link: c.accent, QPalette.ColorRole.Mid: c.border,
        QPalette.ColorRole.Dark: c.canvas, QPalette.ColorRole.Light: c.hover,
    }
    for role, color in roles.items():
        pal.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(c.muted))
    app.setPalette(pal)
    font = QFont(app.font())
    font.setPixelSize(13)
    app.setFont(font)
    app.setStyleSheet(stylesheet(c))
