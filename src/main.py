"""Metamorphosis — COMP 4360 Image Lab. Entry point.

    python src/main.py [image]            start the app (optionally opening an image)
    python src/main.py --selftest FILE    run every operation headlessly, write a report, exit 0/1
"""

from __future__ import annotations

import argparse
import os
import sys


def _persistent_matplotlib_cache() -> None:
    """Keep matplotlib's font cache between launches of the frozen exe.

    PyInstaller's runtime hook points MPLCONFIGDIR at a fresh temp folder on
    every start, so matplotlib would rebuild its font cache (several seconds)
    each time. A per-user cache folder makes that a one-time cost.
    """
    if not getattr(sys, "frozen", False):
        return
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Caches")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    path = os.path.join(base, "Metamorphosis", "matplotlib")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        return  # fall back to PyInstaller's temp folder
    os.environ["MPLCONFIGDIR"] = path


def main(argv: list[str] | None = None) -> int:
    # A windowed exe has no console: give print/argparse somewhere harmless to write.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    _persistent_matplotlib_cache()
    parser = argparse.ArgumentParser(prog="DIP_Midterm", description="Metamorphosis — COMP 4360 Image Lab")
    parser.add_argument("image", nargs="?", help="image to open on start")
    parser.add_argument("--selftest", metavar="REPORT", help="run the headless self-test and write a report")
    args, _unknown = parser.parse_known_args(argv)
    if args.selftest:
        from selftest import run_selftest
        return run_selftest(args.selftest)
    from app.application import run_gui
    return run_gui(args.image)


if __name__ == "__main__":
    sys.exit(main())
