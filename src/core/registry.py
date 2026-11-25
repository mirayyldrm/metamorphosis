"""Operation registry: every operation is declared exactly once.

The UI builds everything else from these declarations: the operations tree,
the parameter controls, the Theory dock, history entries and pipeline steps.
This module has no Qt imports.
"""

from __future__ import annotations

import inspect
import textwrap
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

import numpy as np

from core.utils import ensure_gray, is_binary, to_uint8

ParamKind = Literal["int", "odd_int", "float", "bool", "choice", "point", "matrix", "image"]
WidgetKind = Literal["auto", "slider", "spin", "combo", "check"]
InputKind = Literal["any", "gray", "binary"]


@dataclass(frozen=True)
class Param:
    """One user-editable parameter of an operation."""

    key: str
    label: str
    kind: ParamKind
    default: Any
    min: float | None = None
    max: float | None = None
    step: float | None = None
    choices: tuple[str, ...] = ()
    widget: WidgetKind = "auto"
    tooltip: str = ""
    scale: Literal["linear", "log"] = "linear"  # slider mapping for float params
    # Enabled only while another parameter has one of these values, e.g. ("mode", ("Manual",)).
    active_when: tuple[str, tuple[Any, ...]] | None = None
    # Range follows the image: "width" -> [-W, W], "height" -> [-H, H]; "x" -> [0, W-1], "y" -> [0, H-1]
    # (min/max stay the hard limits).
    bound: Literal["width", "height", "x", "y"] | None = None
    levels: tuple[int, ...] = ()  # allowed cell values of a "matrix" param, in click order
    # While inactive, the operation computes this value itself and reports it in `info` under the same key
    # (e.g. Otsu's T); the form, status bar and History then show the value that was found.
    found: bool = False

    def is_active(self, values: dict[str, Any]) -> bool:
        """False while `active_when` doesn't hold for the given parameter values."""
        return self.active_when is None or values.get(self.active_when[0]) in self.active_when[1]

    def coerce(self, value: Any) -> Any:
        """Return `value` converted to this parameter's type and clamped to its range."""
        if self.kind == "bool":
            return bool(value)
        if self.kind == "choice":
            if value not in self.choices:
                raise ValueError(f"{self.label}: '{value}' is not one of {', '.join(self.choices)}")
            return value
        if self.kind in ("int", "odd_int"):
            v = int(round(float(value)))
            v = self._clamp(v)
            if self.kind == "odd_int" and v % 2 == 0:
                # Kernel sizes must be odd so the kernel has a center pixel.
                v = v + 1 if self.max is None or v + 1 <= self.max else v - 1
            return int(v)
        if self.kind == "float":
            return float(self._clamp(float(value)))
        if self.kind == "matrix":
            m = tuple(tuple(int(v) for v in row) for row in value)
            n = len(self.default)
            if len(m) != n or any(len(row) != n for row in m):
                raise ValueError(f"{self.label}: expected a {n}×{n} grid")
            if self.levels and any(v not in self.levels for row in m for v in row):
                raise ValueError(f"{self.label}: cells must be one of {self.levels}")
            return m
        return value

    def _clamp(self, v: float) -> float:
        if self.min is not None:
            v = max(self.min, v)
        if self.max is not None:
            v = min(self.max, v)
        return v


@dataclass(frozen=True)
class Section:
    """A group of operations in the left panel, themed after a chapter's painter."""

    id: str
    title: str
    chapter: str
    painter: str
    accent: str  # hex color, e.g. "#7FB3D5"
    group: Literal["required", "labs"]
    tagline: str = ""


# Painter accent colors (Decisions, 23 Nov).
MAGRITTE = "#7FB3D5"
CARAVAGGIO = "#C9A227"
ESCHER = "#6C9A8B"
MONDRIAN = "#F2C14E"
MATISSE = "#C0392B"
BOTTICELLI = "#E8A598"

SECTIONS: tuple[Section, ...] = (
    Section("A", "A · Basics", "Ch.1–2 · Fundamentals", "Magritte", MAGRITTE, "required"),
    Section("B", "B · Affine Transforms", "Ch.2 · Geometric transforms", "Magritte", MAGRITTE, "required"),
    Section("C", "C · Intensity Transformations", "Ch.3 · Intensity transformations", "Caravaggio", CARAVAGGIO, "required"),
    Section("D", "D · Spatial Filters", "Ch.3 · Spatial filtering", "Caravaggio", CARAVAGGIO, "required"),
    Section("E", "E · Histogram Operations", "Ch.3 · Histogram processing", "Caravaggio", CARAVAGGIO, "required"),
    Section("F", "F · Morphological Operations", "Ch.4–5 · Thresholding & morphology", "Escher", ESCHER, "required"),
    Section("caravaggio", "Caravaggio Lab", "Ch.3 · Light & filters", "Caravaggio", CARAVAGGIO, "labs",
            tagline="Reveal what the shadows hide."),
    Section("escher", "Escher Lab", "Ch.4 · Morphology", "Escher", ESCHER, "labs",
            tagline="Where one shape ends, another begins."),
    Section("mondrian", "Mondrian Lab", "Ch.5 · Segmentation", "Mondrian", MONDRIAN, "labs",
            tagline="Divide the canvas, find the order."),
    Section("matisse", "Matisse Lab", "Ch.6 · Color", "Matisse", MATISSE, "labs",
            tagline="Let color do the drawing."),
    Section("botticelli", "Botticelli Atelier", "Art effects from course operations", "Botticelli", BOTTICELLI, "labs",
            tagline="Where operations become art."),
)
_SECTIONS_BY_ID = {s.id: s for s in SECTIONS}


@dataclass(frozen=True)
class Operation:
    """Declaration of one image operation. `fn` must be pure: fn(img, **params) -> new image."""

    id: str
    name: str
    section: str  # a Section.id
    chapter: str
    formula: str  # matplotlib mathtext (the default; see formula_for)
    summary: str
    params: tuple[Param, ...]
    fn: Callable[..., np.ndarray]
    input_kind: InputKind = "any"
    instant: bool = False
    heavy: bool = False
    # (input image, params) -> (r, s) or {label: s}: the transfer function s = T(r) of a point operation
    curve: Callable[[np.ndarray, dict], Any] | None = None
    # (input image, params) -> [(r, s), ...] control points that can be dragged on the curve
    handles: Callable[[np.ndarray, dict], list[tuple[float, float]]] | None = None
    # (input image, params, handle index, r, s) -> parameter changes for a dragged point
    drag: Callable[[np.ndarray, dict, int, int, int], dict] | None = None
    # params -> 2-D array: the filter kernel or structuring element shown in the Theory dock
    kernel: Callable[[dict], np.ndarray] | None = None
    kernel_note: str = ""  # one line under the kernel plot
    # "weights" = filter kernel, "se" = structuring element, "window" = neighbourhood without weights (median),
    # "pattern" = a template of values with no sum (hit-or-miss)
    kernel_kind: Literal["weights", "se", "window", "pattern"] = "weights"
    # (params merged with the last run's info) -> equivalent Python/OpenCV snippet that assigns `result`
    code: Callable[[dict], str] | None = None
    # (input image, params) -> values shown after a run: Otsu T, the affine matrix, used points, ...
    info: Callable[[np.ndarray, dict], dict] | None = None
    tooltip: str = ""
    hist_compare: bool = False  # selecting it switches the histogram to Original + Result with CDF
    click: tuple[str, str] | None = None  # (x key, y key): clicking the image sets these params (e.g. a seed)
    pick: tuple[str, str, str] | None = None  # (R, G, B keys): clicking the image picks that pixel's color
    hue_strip: tuple[str, str] | None = None  # (from, to) hue keys: draw the 0–179 hue scale under them
    short: Callable[[dict], str] | None = None  # compact step label, e.g. "Rotation 30°" (default: the name)
    # params -> params actually used, e.g. Scale with Uniform on: sy = sx (shown everywhere: status, History, JSON)
    effective: Callable[[dict], dict] | None = None

    def step_label(self, params: dict[str, Any]) -> str:
        """Short label for the Result's step list: 'Rotation 30°', 'Grayscale', 'Flip H ↕'."""
        if self.short is not None:
            try:
                return self.short(params)
            except (KeyError, TypeError, ValueError):
                pass
        return self.name.split("(")[0].strip()
    formula_for: Callable[[dict], str] | None = None  # params -> formula, when it depends on a choice

    def formula_of(self, params: dict[str, Any] | None) -> str:
        return self.formula_for(self.coerce(params)) if self.formula_for else self.formula

    def all_formulas(self) -> set[str]:
        """Every formula the op can show (one per value of each choice parameter)."""
        out = {self.formula}
        if self.formula_for:
            for p in self.params:
                for c in p.choices:
                    out.add(self.formula_for(self.coerce({p.key: c})))
        return out

    def found_values(self, params: dict[str, Any], info: dict[str, Any]) -> dict[str, Any]:
        """Parameters computed by the op in this run (inactive `found` params present in info)."""
        return {p.key: info[p.key] for p in self.params
                if p.found and p.key in info and not p.is_active(params)}

    def defaults(self) -> dict[str, Any]:
        return {p.key: p.default for p in self.params}

    def coerce(self, params: dict[str, Any] | None) -> dict[str, Any]:
        """Fill missing parameters with defaults and validate every value."""
        merged = self.defaults()
        if params:
            unknown = set(params) - set(merged)
            if unknown:
                raise ValueError(f"{self.name}: unknown parameter(s) {sorted(unknown)}")
            merged.update(params)
        clean = {p.key: p.coerce(merged[p.key]) for p in self.params}
        return self.effective(clean) if self.effective else clean


@dataclass
class OpResult:
    """What running an operation produced."""

    image: np.ndarray
    params: dict[str, Any]
    ms: float
    notes: list[str] = field(default_factory=list)
    info: dict[str, Any] = field(default_factory=dict)


_REGISTRY: dict[str, Operation] = {}


def register(op: Operation) -> Operation:
    """Add an operation to the registry. Ids must be unique and sections must exist."""
    if op.id in _REGISTRY:
        raise ValueError(f"Duplicate operation id: {op.id}")
    if op.section not in _SECTIONS_BY_ID:
        raise ValueError(f"{op.id}: unknown section '{op.section}'")
    keys = [p.key for p in op.params]
    if len(keys) != len(set(keys)):
        raise ValueError(f"{op.id}: duplicate parameter keys")
    for p in op.params:
        if p.scale == "log" and not (p.min is not None and p.min > 0 and p.max is not None and p.max > p.min):
            raise ValueError(f"{op.id}.{p.key}: a log slider needs 0 < min < max")
        if p.active_when is not None and p.active_when[0] not in keys:
            raise ValueError(f"{op.id}.{p.key}: active_when refers to unknown parameter {p.active_when[0]}")
    op.coerce(None)  # defaults must be valid
    _REGISTRY[op.id] = op
    return op


def get(op_id: str) -> Operation:
    try:
        return _REGISTRY[op_id]
    except KeyError:
        raise KeyError(f"Unknown operation: {op_id}") from None


def ids() -> set[str]:
    return set(_REGISTRY)


def all_ops() -> list[Operation]:
    """All operations in registration order."""
    return list(_REGISTRY.values())


def by_section(section_id: str) -> list[Operation]:
    return [op for op in _REGISTRY.values() if op.section == section_id]


def section(section_id: str) -> Section:
    return _SECTIONS_BY_ID[section_id]


def source(*fns: Callable, call: str) -> str:
    """'Show code' from the real implementation: the functions' source followed by `call`.

    The frozen exe ships the ops/*.py files as data so this also works there (see the .spec).
    """
    return "\n\n".join(textwrap.dedent(inspect.getsource(fn)).rstrip() for fn in fns) + "\n\n" + call


def run(op: Operation, img: np.ndarray, params: dict[str, Any] | None = None) -> OpResult:
    """Validate parameters, convert the input if needed, run `op.fn` and time it.

    Always returns a new uint8 image; never modifies `img`.
    """
    if img is None or img.size == 0:
        raise ValueError("No image to process.")
    clean = op.coerce(params)
    notes: list[str] = []
    src = img
    if op.input_kind in ("gray", "binary"):
        src, converted = ensure_gray(img)
        if converted:
            notes.append("auto-converted to grayscale")
        if op.input_kind == "binary" and not is_binary(src):
            notes.append("tip: threshold first for binary morphology (on gray images it acts as min/max)")
    t0 = time.perf_counter()
    out = op.fn(src, **clean)
    ms = (time.perf_counter() - t0) * 1000.0
    out = to_uint8(out)
    info = op.info(src, clean) if op.info else {}
    return OpResult(image=out, params=clean, ms=ms, notes=notes, info=info)
