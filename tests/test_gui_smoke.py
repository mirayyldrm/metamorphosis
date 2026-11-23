"""GUI smoke test (offscreen): build the window, load a sample, run every operation, grab screenshots."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QSettings

from core import registry as R

ARTIFACTS = Path(__file__).parent / "artifacts"


@pytest.fixture
def window(qapp, tmp_path):
    from app.main_window import MainWindow
    settings = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings)
    win.resize(1280, 800)
    win.show()
    qapp.processEvents()
    yield win
    win.close()


def test_window_title_and_empty_state(window):
    assert window.windowTitle() == "Metamorphosis — COMP 4360 Image Lab"
    assert not window.state.has_image
    assert not window.act_save.isEnabled()


def test_every_operation_runs_through_the_window(window, qapp):
    window.load_sample("wheel")
    for op in R.all_ops():
        window.op_panel.select_op(op)
        if op.instant:
            window.apply_instant(op)
        else:
            window.preview(op, op.defaults())
            window.apply(op, op.defaults())
        qapp.processEvents()
        assert window.state.current.dtype == np.uint8
    ARTIFACTS.mkdir(exist_ok=True)
    window.grab().save(str(ARTIFACTS / "smoke_all_ops.png"))


def test_preview_then_cancel_restores_result(window):
    window.load_sample("low_contrast")
    before = window.state.current.copy()
    gamma = R.get("intensity.gamma")
    window.preview(gamma, {"gamma": 0.3})
    assert np.array_equal(window.state.current, before)   # preview doesn't commit
    window.cancel_preview()
    window.apply(gamma, {"gamma": 0.3})
    assert not np.array_equal(window.state.current, before)
    window.reset()
    assert np.array_equal(window.state.current, window.state.original)


def test_operations_chain_on_result(window):
    window.load_sample("tiling")
    flip = R.get("basics.flip_v")
    window.apply_instant(flip)
    window.apply_instant(flip)
    assert np.array_equal(window.state.current, window.state.original)


def test_open_and_save_with_turkish_path(window, tmp_path):
    from core.io import write_image
    src = write_image(tmp_path / "çiçek_görüntü.png", np.full((10, 12, 3), 90, np.uint8))
    assert window.open_path(src)
    assert window.state.name == "çiçek_görüntü.png"
    window._write(tmp_path / "sonuç.png")
    assert (tmp_path / "sonuç.png").exists()


def test_theme_toggle(window, qapp):
    window.toggle_theme()
    assert window.colors.key == "light"
    window.toggle_theme()
    assert window.colors.key == "dark"


def test_search_filters_tree(window):
    window.op_panel.search.setText("gamma")
    visible = []
    tree = window.op_panel.tree
    for i in range(tree.topLevelItemCount()):
        g = tree.topLevelItem(i)
        for j in range(g.childCount()):
            s = g.child(j)
            visible += [s.child(k).text(0) for k in range(s.childCount()) if not s.child(k).isHidden()]
    assert visible == ["Gamma Correction"]


def test_panels_are_equal_and_share_one_scale(window, qapp):
    window.load_sample("low_contrast")
    qapp.processEvents()
    o, r = window.original_panel, window.result_panel
    assert abs(o.width() - r.width()) <= 1
    assert window.act_sync.isChecked()                        # synced by default
    assert o.view.zoom() == pytest.approx(r.view.zoom())
    window.apply_instant(R.get("basics.rot_cw"))              # Result becomes 480×640
    qapp.processEvents()
    assert o.view.zoom() == pytest.approx(r.view.zoom())      # still one common scale
    r.view.zoom_by(2.0)                                       # user zooms the Result...
    assert o.view.zoom() == pytest.approx(r.view.zoom())      # ...and the Original follows
    window.act_sync.trigger()                                 # sync off: views independent
    r.view.zoom_by(2.0)
    assert o.view.zoom() != pytest.approx(r.view.zoom())


def test_gamma_slider_is_logarithmic(window):
    gamma = R.get("intensity.gamma")
    window.op_panel.select_op(gamma)
    form = window.op_panel._form
    slider = form.sliders["gamma"]
    form.set_values({"gamma": 1.0})
    assert 0.55 < slider.value() / slider.maximum() < 0.62    # γ = 1 near the middle
    slider.setValue(slider.maximum() // 2)
    assert form.values()["gamma"] == pytest.approx(0.71, abs=0.01)  # geometric mean of 0.1 and 5
    slider.setValue(0)
    assert form.values()["gamma"] == pytest.approx(0.10)
    slider.setValue(slider.maximum())
    assert form.values()["gamma"] == pytest.approx(5.00)


def test_about_dialog_shows_versions(window):
    import cv2
    box = window.about_box()
    assert "Miray Yıldırım" in box.text() and cv2.__version__ in box.text()
    assert not box.iconPixmap().isNull()
