# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Metamorphosis (DIP_Midterm).

Windows: one-file, windowed dist/DIP_Midterm.exe with icon and splash screen.
macOS:   one-file console executable, only to smoke-test the packaging.

    pyinstaller DIP_Midterm.spec --noconfirm --clean

Set DIP_NO_SPLASH=1 to build without the splash screen (e.g. if Tcl/Tk is missing).
"""

import os
import sys
from pathlib import Path

ROOT = Path(SPECPATH)
# Repo layout: ROOT/src/main.py. Submission zip layout: the spec sits next to main.py inside src/.
SRC = ROOT / "src" if (ROOT / "src" / "main.py").exists() else ROOT
ASSETS = SRC / "assets"
IS_WIN = sys.platform == "win32"

EXCLUDES = [
    # Qt modules the app never uses
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.QtWebEngineCore",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDBus", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtUiTools",
    # other GUI toolkits and dev-only packages
    "PyQt5", "PyQt6", "PySide2", "IPython", "pytest", "_pytest",
]

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(SRC)],
    binaries=[],
    # The op sources are shipped as data: "Show code" prints the real implementation (inspect.getsource).
    datas=[(str(SRC / "ops" / "*.py"), "ops")],
    hiddenimports=[],
    hookspath=[],
    # Only bundle the matplotlib backends we use (mathtext renders through Agg).
    hooksconfig={"matplotlib": {"backends": ["QtAgg", "Agg"]}},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)

splash_parts = []
if IS_WIN and not os.environ.get("DIP_NO_SPLASH"):
    try:
        splash = Splash(
            str(ASSETS / "splash.png"),
            binaries=a.binaries,
            datas=a.datas,
            text_pos=None,
            minify_script=True,
            always_on_top=False,
        )
        splash_parts = [splash, splash.binaries]
    except Exception as exc:  # the splash is optional; never let it break the build
        print(f"NOTE: building without a splash screen ({exc})")

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    *splash_parts,
    [],
    name="DIP_Midterm",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=not IS_WIN,
    disable_windowed_traceback=False,
    argv_emulation=False,
    icon=[str(ASSETS / "app.ico")] if IS_WIN else None,
)
