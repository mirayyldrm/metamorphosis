"""Build and validate DIP_Midterm_MirayYildirim.zip (SPEC §3, §8).

    .venv/bin/python tools/make_submission.py --from-ci          # exe from the green CI build of HEAD
    .venv/bin/python tools/make_submission.py --exe path/to/DIP_Midterm.exe

Zip layout (as the assignment asks):
    dist/DIP_Midterm.exe
    README.pdf
    src/   app source (main.py, app/, core/, ops/, assets/, selftest.py) + requirements, spec,
           build_windows.bat, pytest.ini, tests/, tools/   — no caches, venv, docs or notebooks
Refuses to build if the exe or README.pdf is missing or invalid.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZIP_NAME = "DIP_Midterm_MirayYildirim.zip"
README = ROOT / "docs" / "README.pdf"
ARTIFACT = "DIP_Midterm-windows"
WORKFLOW = "Build Windows exe"
SKIP_PARTS = {"__pycache__", ".pytest_cache", "artifacts", ".venv", "build", "dist", ".git"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".ipynb"}


class SubmissionError(Exception):
    pass


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def exe_from_ci() -> tuple[Path, str]:
    """Download the exe of the successful CI run for the current commit (needs the GitHub CLI)."""
    head = run(["git", "rev-parse", "HEAD"])
    if run(["git", "status", "--porcelain", "--untracked-files=no"]):
        raise SubmissionError("There are uncommitted changes: commit and push first, so the exe matches the source.")
    runs = json.loads(run(["gh", "run", "list", "--workflow", WORKFLOW, "--limit", "20",
                           "--json", "databaseId,headSha,conclusion,status"]))
    match = next((r for r in runs if r["headSha"] == head), None)
    if match is None:
        raise SubmissionError(f"No CI run for {head[:7]} yet: push and wait for the Windows build.")
    if match["status"] != "completed" or match["conclusion"] != "success":
        raise SubmissionError(f"The CI run for {head[:7]} is {match['status']}/{match['conclusion']}, not green.")
    target = ROOT / "build" / f"ci_{head[:7]}"
    if not (target / "dist" / "DIP_Midterm.exe").exists():
        target.mkdir(parents=True, exist_ok=True)
        run(["gh", "run", "download", str(match["databaseId"]), "-n", ARTIFACT, "-D", str(target)])
    report = target / "selftest_report.txt"
    status = next((l for l in report.read_text(encoding="utf-8").splitlines() if l.startswith("result")), "?") \
        if report.exists() else "no selftest report"
    return target / "dist" / "DIP_Midterm.exe", f"CI run {match['databaseId']} for {head[:7]} · selftest {status}"


def check_exe(exe: Path) -> None:
    if not exe.is_file():
        raise SubmissionError(f"Missing executable: {exe}")
    if exe.read_bytes()[:2] != b"MZ":
        raise SubmissionError(f"{exe.name} is not a Windows executable (no 'MZ' header).")
    if exe.stat().st_size < 20 * 1024 * 1024:
        raise SubmissionError(f"{exe.name} is suspiciously small ({exe.stat().st_size // 1024} KB).")


def pdf_pages(pdf: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))


def check_readme() -> None:
    if not README.is_file():
        raise SubmissionError("Missing docs/README.pdf: run tools/build_readme.py.")
    pages = pdf_pages(README)
    if not 1 <= pages <= 2:
        raise SubmissionError(f"README.pdf has {pages} pages; at most 2 are allowed.")


def source_files() -> list[tuple[Path, str]]:
    """(file, path inside the zip) for everything that goes under src/."""
    out: list[tuple[Path, str]] = []

    def add_tree(folder: Path, prefix: str) -> None:
        for f in sorted(folder.rglob("*")):
            rel = f.relative_to(folder)
            if f.is_file() and not SKIP_PARTS.intersection(rel.parts) and f.suffix not in SKIP_SUFFIXES \
                    and f.name != ".DS_Store":
                out.append((f, f"{prefix}{rel.as_posix()}"))

    add_tree(ROOT / "src", "src/")                       # main.py, app/, core/, ops/, assets/ at src/
    for name in ("tests", "tools"):
        add_tree(ROOT / name, f"src/{name}/")
    for name in ("requirements.txt", "requirements-dev.txt", "DIP_Midterm.spec", "build_windows.bat", "pytest.ini"):
        out.append((ROOT / name, f"src/{name}"))
    return out


def build(exe: Path, origin: str, out: Path = ROOT / ZIP_NAME) -> Path:
    check_exe(exe)
    check_readme()
    files = source_files()
    if any(name.endswith(".ipynb") for _, name in files):
        raise SubmissionError("Notebook files are not allowed in the submission.")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(exe, "dist/DIP_Midterm.exe")
        zf.write(README, "README.pdf")
        for f, name in files:
            zf.write(f, name)
    validate(out)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()[:16]
    print(f"Wrote {out.name} ({out.stat().st_size / 1024 / 1024:.1f} MB, {len(files) + 2} files)")
    print(f"  exe: {exe.stat().st_size / 1024 / 1024:.1f} MB, sha256 {digest}…  ({origin})")
    print(f"  README.pdf: {pdf_pages(README)} pages")
    return out


def validate(zip_path: Path) -> None:
    """Re-open the zip and check the structure the assignment asks for."""
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        bad = zf.testzip()
    required = {"dist/DIP_Midterm.exe", "README.pdf", "src/main.py", "src/DIP_Midterm.spec", "src/requirements.txt",
                "src/build_windows.bat"}
    missing = required - names
    if missing or bad:
        raise SubmissionError(f"Invalid zip: missing {sorted(missing)}" + (f", corrupt {bad}" if bad else ""))
    top = {n.split("/")[0] for n in names}
    if top != {"dist", "src", "README.pdf"}:
        raise SubmissionError(f"Unexpected top-level entries: {sorted(top - {'dist', 'src', 'README.pdf'})}")
    if any("__pycache__" in n or n.endswith((".pyc", ".ipynb")) or n.startswith("src/docs/") for n in names):
        raise SubmissionError("The zip contains caches, notebooks or docs/.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--from-ci", action="store_true", help="use the exe of the green CI build of HEAD")
    group.add_argument("--exe", type=Path, default=ROOT / "dist" / "DIP_Midterm.exe", help="path to DIP_Midterm.exe")
    args = parser.parse_args()
    try:
        exe, origin = exe_from_ci() if args.from_ci else (args.exe, "local file")
        build(exe, origin)
    except (SubmissionError, subprocess.CalledProcessError) as exc:
        detail = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
        print(f"ERROR: {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
