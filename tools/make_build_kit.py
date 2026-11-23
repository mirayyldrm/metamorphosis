"""Create DIP_Midterm_build_kit.zip: everything needed to build the exe on a Windows PC.

    .venv/bin/python tools/make_build_kit.py

Unzip it on the Windows PC and double-click build_windows.bat.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ["src", "tests", "tools", "requirements.txt", "requirements-dev.txt", "DIP_Midterm.spec",
           "build_windows.bat", "pytest.ini"]
SKIP_DIRS = {"__pycache__", ".pytest_cache", "artifacts", ".venv", "build", "dist"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
OUT = ROOT / "DIP_Midterm_build_kit.zip"


def files() -> list[Path]:
    found: list[Path] = []
    for name in INCLUDE:
        path = ROOT / name
        if not path.exists():
            raise SystemExit(f"Missing {name} — run this from a complete checkout.")
        if path.is_file():
            found.append(path)
            continue
        for f in sorted(path.rglob("*")):
            rel = f.relative_to(ROOT)
            if f.is_file() and not SKIP_DIRS.intersection(rel.parts) and f.suffix not in SKIP_SUFFIXES \
                    and f.name != ".DS_Store":
                found.append(f)
    return found


def main() -> int:
    items = files()
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in items:
            zf.write(f, Path("DIP_Midterm_build_kit") / f.relative_to(ROOT))
    size_kb = OUT.stat().st_size / 1024
    print(f"Wrote {OUT.name}: {len(items)} files, {size_kb:.0f} KB")
    print("On the Windows PC: unzip, open the folder, double-click build_windows.bat")
    return 0


if __name__ == "__main__":
    sys.exit(main())
