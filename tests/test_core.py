"""Registry, image I/O, samples and state."""

from __future__ import annotations

import numpy as np
import pytest

from conftest import EDGE_IMAGES
from core import registry as R
from core.io import ImageIOError, normalize, read_image, write_image
from core.samples import SAMPLES, load_sample, morph_outline
from core.state import HistoryEntry, ImageState


# ----- registry ---------------------------------------------------------------
def test_registry_ids_unique_and_sections_valid():
    ops = R.all_ops()
    assert len({op.id for op in ops}) == len(ops)
    section_ids = {s.id for s in R.SECTIONS}
    assert all(op.section in section_ids for op in ops)


def test_required_sections_use_rubric_names_in_order():
    required = [s.title for s in R.SECTIONS if s.group == "required"]
    assert required == ["A · Basics", "B · Affine Transforms", "C · Intensity Transformations",
                        "D · Spatial Filters", "E · Histogram Operations", "F · Morphological Operations"]


def test_labs_follow_decisions():
    labs = [s.title for s in R.SECTIONS if s.group == "labs"]
    assert labs == ["Caravaggio Lab", "Escher Lab", "Mondrian Lab", "Matisse Lab", "Botticelli Atelier"]
    assert R.section("botticelli").accent == "#E8A598"


def test_duplicate_registration_rejected():
    op = R.get("basics.grayscale")
    with pytest.raises(ValueError):
        R.register(op)


def test_every_op_has_formula_summary_and_code():
    for op in R.all_ops():
        assert op.formula.startswith("$") and op.formula.endswith("$"), op.id
        assert op.summary and op.code is not None, op.id
        assert isinstance(op.code(op.defaults()), str)


@pytest.mark.parametrize("op_id", [op.id for op in R.all_ops()])
@pytest.mark.parametrize("label", list(EDGE_IMAGES))
def test_every_op_handles_edge_images(op_id, label):
    res = R.run(R.get(op_id), EDGE_IMAGES[label])
    assert res.image.dtype == np.uint8
    assert res.image.ndim in (2, 3) and res.image.size > 0


def test_run_never_modifies_input(color):
    before = color.copy()
    for op in R.all_ops():
        R.run(op, color)
    assert np.array_equal(color, before)


def test_param_coercion():
    p = R.Param("k", "k", "odd_int", 5, 1, 31)
    assert p.coerce(4) == 5 and p.coerce(31) == 31 and p.coerce(100) == 31 and p.coerce(-3) == 1
    f = R.Param("g", "g", "float", 1.0, 0.1, 5.0)
    assert f.coerce(0) == 0.1 and f.coerce(9) == 5.0
    c = R.Param("m", "m", "choice", "a", choices=("a", "b"))
    with pytest.raises(ValueError):
        c.coerce("z")


def test_unknown_param_rejected(color):
    with pytest.raises(ValueError):
        R.run(R.get("intensity.gamma"), color, {"gama": 2.0})


# ----- I/O ----------------------------------------------------------------------
@pytest.mark.parametrize("ext", [".png", ".bmp", ".tif", ".webp"])
def test_lossless_roundtrip_with_turkish_path(tmp_path, color, ext):
    path = write_image(tmp_path / f"görüntü_şğüİ{ext}", color, jpeg_quality=100)
    back, notes = read_image(path)
    assert np.array_equal(back, color)  # quality 100 means lossless WebP
    assert notes == []


def test_jpeg_roundtrip_and_gray_stays_gray(tmp_path, gray):
    path = write_image(tmp_path / "gri.jpg", gray, jpeg_quality=95)
    back, _ = read_image(path)
    assert back.ndim == 2 and back.shape == gray.shape


def test_missing_extension_defaults_to_png(tmp_path, color):
    assert write_image(tmp_path / "result", color).suffix == ".png"


def test_alpha_is_flattened_onto_white(tmp_path):
    import cv2
    bgra = np.zeros((4, 4, 4), np.uint8)
    bgra[..., 2] = 255          # red
    bgra[:2, :, 3] = 255        # top half opaque, bottom half transparent
    path = tmp_path / "alpha.png"
    cv2.imencode(".png", bgra)[1].tofile(str(path))
    img, notes = read_image(path)
    assert img.shape == (4, 4, 3)
    assert tuple(img[0, 0]) == (0, 0, 255) and tuple(img[3, 0]) == (255, 255, 255)
    assert any("alpha" in n for n in notes)


def test_16bit_is_reduced():
    img16 = np.full((5, 5), 65535, np.uint16)
    img, notes = normalize(img16)
    assert img.dtype == np.uint8 and img.max() == 255 and notes


def test_bad_files_raise_clear_errors(tmp_path):
    bad = tmp_path / "not_image.png"
    bad.write_bytes(b"hello")
    with pytest.raises(ImageIOError, match="decode"):
        read_image(bad)
    with pytest.raises(ImageIOError):
        read_image(tmp_path / "missing.png")
    with pytest.raises(ImageIOError):
        read_image(tmp_path / "notes.txt")


# ----- samples & state ----------------------------------------------------------
def test_samples_are_deterministic_uint8():
    for s in SAMPLES:
        a, b = s.make(), load_sample(s.key)
        assert a.dtype == np.uint8 and a.shape[:2] == (480, 640)
        assert np.array_equal(a, b), s.key


def test_morph_outline_endpoints():
    sq, hexa = morph_outline(0.0), morph_outline(1.0)
    assert np.isclose(np.abs(sq).max(), 1.0)                      # square with half-side 1
    radii = np.hypot(hexa[:, 0], hexa[:, 1])
    assert np.isclose(radii.max(), np.sqrt(8 / (3 * np.sqrt(3))))  # hexagon with area 4


def test_state_load_commit_reset(color):
    st = ImageState()
    assert not st.has_image and not st.can_undo
    st.load(color, "x")
    st.commit(255 - st.current, HistoryEntry("intensity.negative", "Negative"))
    assert not np.array_equal(st.current, st.original)
    st.reset()                                    # reset is an undoable step
    assert np.array_equal(st.current, st.original) and st.current is not st.original
    assert st.undo() and not np.array_equal(st.current, st.original)


def test_history_timeline_undo_redo_jump(color):
    st = ImageState()
    st.load(color, "x")
    for i in range(3):
        st.commit(np.full_like(color, i), HistoryEntry("op", f"step {i}"))
    assert [e.label for e in st.entries()] == ["Open x", "step 0", "step 1", "step 2"]
    st.undo()
    st.undo()
    assert st.index == 1 and st.can_redo and st.current[0, 0, 0] == 0
    st.redo()
    assert st.current[0, 0, 0] == 1
    st.jump(0)
    assert np.array_equal(st.current, color)
    st.commit(np.full_like(color, 9), HistoryEntry("op", "new"))   # drops the redo part
    assert [e.label for e in st.entries()] == ["Open x", "new"] and not st.can_redo
    with pytest.raises(IndexError):
        st.jump(5)


def test_history_memory_budget_drops_oldest(color):
    st = ImageState(budget=color.nbytes * 3)
    st.load(color, "x")
    for i in range(6):
        st.commit(np.full_like(color, i), HistoryEntry("op", f"step {i}"))
    assert len(st.entries()) == 3 and st.entries()[-1].label == "step 5" and st.index == 2


def test_use_result_as_original(color):
    st = ImageState()
    st.load(color, "x")
    st.commit(255 - color, HistoryEntry("op", "neg"))
    st.use_result_as_original()
    assert np.array_equal(st.original, 255 - color) and len(st.entries()) == 1 and not st.can_undo


def test_every_formula_renders():
    import io

    from matplotlib.mathtext import math_to_image
    for op in R.all_ops():
        for tex in op.all_formulas():
            buf = io.BytesIO()
            math_to_image(tex, buf, dpi=60, format="png")
            assert buf.getbuffer().nbytes > 100, (op.id, tex)


def test_shapes_with_holes_is_strictly_binary():
    from core.utils import is_binary
    img = load_sample("holes")
    assert is_binary(img)
    assert R.run(R.get("morph.erode"), img).notes == []      # no "threshold first" tip


def test_threshold_formula_follows_the_method():
    op = R.get("morph.threshold")
    assert "arg" in op.formula_of({"method": "Otsu"})
    assert "mu_1(T_k)" in op.formula_of({"method": "Iterative (Ch.5)"})
    assert len(op.all_formulas()) == 3


# ----- pipelines ---------------------------------------------------------------
def test_pipeline_from_history_json_roundtrip_and_replay(color, tmp_path):
    from core import pipeline as P
    st = ImageState()
    st.load(color, "x")
    img = color
    for op_id, params in (("intensity.gamma", {"gamma": 0.5}), ("basics.flip_h", {}), ("filters.median", {"k": 3})):
        res = R.run(R.get(op_id), img, params)
        img = res.image
        st.commit(img, HistoryEntry(op_id, op_id, res.params))
    steps = P.from_history(st.entries(), st.index)
    assert [s.op_id for s in steps] == ["intensity.gamma", "basics.flip_h", "filters.median"]
    again = P.from_json(P.to_json(steps))
    assert again == steps and np.array_equal(P.run(again, color), st.current)
    st.reset()
    assert P.from_history(st.entries(), st.index) == []                 # a reset starts the pipeline over


@pytest.mark.parametrize("text, message", [
    ("not json", "JSON"),
    ('{"format": "something-else"}', "not a Metamorphosis pipeline"),
    ('{"format": "metamorphosis-pipeline", "steps": [{"op": "nope.op"}]}', "Step 1"),
    ('{"format": "metamorphosis-pipeline", "steps": [{"op": "intensity.gamma", "params": {"gama": 2}}]}', "Step 1"),
    ('{"format": "metamorphosis-pipeline", "steps": []}', "no steps"),
])
def test_bad_pipelines_are_rejected_clearly(text, message):
    from core import pipeline as P
    with pytest.raises(P.PipelineError, match=message):
        P.from_json(text)


def test_batch_processes_a_folder(tmp_path):
    from core import pipeline as P
    src, out = tmp_path / "in", tmp_path / "out"
    src.mkdir()
    for i in range(3):
        write_image(src / f"img_{i}.png", np.full((8, 10), 40 * i, np.uint8))
    (src / "notes.txt").write_text("skip me")
    (src / "broken.png").write_bytes(b"xx")
    steps = [P.Step("intensity.negative", {})]
    done, errors = P.batch(steps, src, out)
    assert done == 3 and len(errors) == 1 and "broken.png" in errors[0]
    assert read_image(out / "img_1.png")[0][0, 0] == 255 - 40
    with pytest.raises(P.PipelineError):
        P.batch(steps, src, src)
