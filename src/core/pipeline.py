"""Pipelines: the list of (operation, parameters) steps from the History, saved as JSON and replayed.

A pipeline can be applied to another image or to a whole folder (batch).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from core import registry as R
from core.io import SUPPORTED_EXTS, ImageIOError, read_image, write_image
from core.state import HistoryEntry

FORMAT = "metamorphosis-pipeline"
VERSION = 1


class PipelineError(Exception):
    """A pipeline file that can't be used, with a user-facing message."""


@dataclass(frozen=True)
class Step:
    op_id: str
    params: dict[str, Any] = field(default_factory=dict)


def from_history(entries: list[HistoryEntry], index: int) -> list[Step]:
    """The steps that produced the current Result: everything after the last reset, up to `index`."""
    steps: list[Step] = []
    for e in entries[:index + 1]:
        if e.op_id in ("open", "rebase", "reset"):
            steps = []  # these restart from the Original
        else:
            steps.append(Step(e.op_id, dict(e.params)))
    return steps


def to_json(steps: list[Step]) -> str:
    return json.dumps({"format": FORMAT, "version": VERSION, "app": "Metamorphosis",
                       "steps": [{"op": s.op_id, "params": s.params} for s in steps]}, indent=2)


def from_json(text: str) -> list[Step]:
    """Parse and validate a pipeline file; every op must exist and every parameter must be valid."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PipelineError(f"Not a valid JSON file ({exc.msg}, line {exc.lineno}).") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise PipelineError("This file is not a Metamorphosis pipeline.")
    steps = []
    for i, raw in enumerate(data.get("steps", []), start=1):
        try:
            op = R.get(raw["op"])
            params = op.coerce(raw.get("params", {}))
        except (KeyError, TypeError, ValueError) as exc:
            raise PipelineError(f"Step {i}: {exc}") from exc
        steps.append(Step(op.id, params))
    if not steps:
        raise PipelineError("The pipeline has no steps.")
    return steps


def run(steps: list[Step], img: np.ndarray) -> np.ndarray:
    for s in steps:
        img = R.run(R.get(s.op_id), img, s.params).image
    return img


def batch(steps: list[Step], in_dir: Path, out_dir: Path,
          progress: Callable[[int, int, str], bool] | None = None) -> tuple[int, list[str]]:
    """Apply the pipeline to every image in `in_dir`, writing results with the same names to `out_dir`.

    `progress(done, total, name)` may return False to stop. Returns (images written, error messages).
    """
    in_dir, out_dir = Path(in_dir), Path(out_dir)
    if in_dir.resolve() == out_dir.resolve():
        raise PipelineError("Choose an output folder different from the input folder.")
    files = sorted(p for p in in_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS)
    out_dir.mkdir(parents=True, exist_ok=True)
    done, errors = 0, []
    for i, path in enumerate(files):
        if progress and progress(i, len(files), path.name) is False:
            break
        try:
            img, _ = read_image(path)
            write_image(out_dir / path.name, run(steps, img))
            done += 1
        except (ImageIOError, ValueError) as exc:
            errors.append(f"{path.name}: {exc}")
    return done, errors
