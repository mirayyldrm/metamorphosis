"""GUI smoke test (offscreen): build the window, load a sample, run every operation, grab screenshots."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QLabel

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
        before = window.state.current.copy()
        if op.instant:
            window.apply_instant(op)
        else:
            window.preview(op, op.defaults())
            window.apply(op, op.defaults())
        window.runner.wait()                      # heavy ops (k-means, cartoon) finish in the worker
        for _ in range(3):
            qapp.processEvents()
        if window.state.entries()[-1].op_id != op.id:                 # e.g. γ = 1: nothing changed, no step
            assert np.array_equal(window.state.current, before), op.id
            assert "did not change" in window.sb_last.text(), op.id
            continue
        assert window.state.current.dtype == np.uint8
        if window.state.current.size > 4 * 640 * 480:                # keep chained results small
            window.reset()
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
    r.view.zoom_by(2.0)                                       # user zooms the Result...
    assert o.view.zoom() == pytest.approx(r.view.zoom())      # ...and the Original follows
    window.fit()
    window.apply_instant(R.get("basics.rot_cw"))              # Result becomes 480×640: sizes differ
    qapp.processEvents()
    assert o.view.zoom() == pytest.approx(o.view.fit_scale())  # each panel fits itself
    assert r.view.zoom() == pytest.approx(r.view.fit_scale())
    r.view.zoom_by(2.0)                                       # relative sync: same multiple of the fit
    assert o.view.zoom() / o.view.fit_scale() == pytest.approx(r.view.zoom() / r.view.fit_scale())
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


def test_undo_redo_history_through_the_window(window):
    window.load_sample("low_contrast")
    neg = R.get("intensity.negative")
    window.apply_instant(neg)
    window.apply_instant(R.get("basics.flip_h"))
    assert window.history.list.count() == 3 and window.act_undo.isEnabled()
    window.undo()
    assert window.act_redo.isEnabled() and window.state.index == 1
    window.jump_to(0)
    assert np.array_equal(window.result_panel.view._size and window.state.current, window.state.original)
    window.redo()
    assert np.array_equal(window.state.current, 255 - window.state.original)


def test_histogram_follows_the_active_panel_and_threshold(window, qapp):
    window.load_sample("low_contrast")
    window._set_active(window.original_panel)
    assert window.histogram._series()[0][0] == "Original"
    window._set_active(window.result_panel)
    assert window.histogram._series()[0][0] == "Result"
    th = R.get("morph.threshold")
    window.op_panel.select_op(th)
    window.preview(th, th.defaults())
    assert window.histogram._marker is not None and window.histogram._series()[0][0] == "Input"
    window.op_panel.select_op(R.get("histogram.equalize"))                 # compare view with CDF
    assert window.histogram._overlay is None and window.histogram.cdf.isChecked()
    assert [s[0] for s in window.histogram._series()] == ["Original", "Result"]


def test_dependent_and_image_bound_params(window):
    window.load_sample("low_contrast")                                     # 640×480
    window.op_panel.select_op(R.get("affine.translate"))
    form = window.op_panel._form
    assert form.sliders["dx"].maximum() == 640 and form.sliders["dy"].minimum() == -480
    window.op_panel.select_op(R.get("affine.shear"))
    form = window.op_panel._form
    assert not form.sliders["shy"].isEnabled() and form.sliders["shx"].isEnabled()
    form.set_values({"mode": "Both"})
    assert form.sliders["shy"].isEnabled()


def test_theory_shows_the_affine_matrix(window):
    window.load_sample("tiling")
    rot = R.get("affine.rotate")
    window.op_panel.select_op(rot)
    window.preview(rot, rot.defaults())
    assert "M (2×3)" in window.theory.info.text() and "Output size" in window.theory.info.text()


@pytest.mark.parametrize("method", ["Otsu", "Iterative (Ch.5)"])
def test_found_threshold_is_shown_everywhere(window, method):
    window.load_sample("text")
    th = R.get("morph.threshold")
    window.op_panel.select_op(th)
    window.op_panel.set_params({"method": method})
    params = window.op_panel.params()
    window.preview(th, params)
    found = window._preview[2].info["T"]
    form = window.op_panel._form
    assert form.values()["T"] == round(found)                        # the T box shows the found value
    assert "found" in form._labels["T"].text()
    text = f"{found:.2f}".rstrip("0").rstrip(".")
    assert f"T={text}" in window.sb_last.text()                      # status line
    if method.startswith("Iterative"):
        assert "iteration" in window.sb_last.text() and "iteration" in form._labels["T"].text()
    window.apply(th, params)
    assert f"T={text}" in window.state.entries()[-1].label           # History
    assert th.formula_of(params) == window.theory._formula_tex       # method-specific formula


def test_theory_formula_switches_with_the_method(window):
    th = R.get("morph.threshold")
    window.op_panel.select_op(th)
    window.op_panel.set_params({"method": "Manual (fixed T)"})
    assert window.theory._formula_tex == th.formula_of({"method": "Manual (fixed T)"})
    assert window.op_panel._form._labels["T"].text() == "T"          # active again: plain label


def test_dragging_the_curve_edits_the_stretch_points(window):
    window.load_sample("low_contrast")
    op = R.get("intensity.stretch")
    window.op_panel.select_op(op)
    assert window.theory.plot_box.isVisible() and window.theory.plot._handles   # curve with 2 points
    window.theory._handle_moved(1, 200, 240)
    values = window.op_panel.params()
    assert values["preset"] == "Manual" and (values["r2"], values["s2"]) == (200, 240)
    assert values["r1"] == window.theory.plot._handles[0][0]                     # other point kept


def test_kernel_and_se_views(window):
    window.load_sample("holes")
    window.op_panel.select_op(R.get("filters.gaussian"))
    assert window.theory.plot._last[0] == "show_kernel"
    window.op_panel.select_op(R.get("morph.open"))
    assert window.theory.plot._last[0] == "show_kernel" and "Structuring" in window.theory.plot_note.text()
    window.op_panel.select_op(R.get("basics.flip_h"))
    assert not window.theory.plot_box.isVisible()


def test_stretch_preset_shows_the_points_it_used(window):
    window.load_sample("low_contrast")
    op = R.get("intensity.stretch")
    window.op_panel.select_op(op)
    window.preview(op, window.op_panel.params())
    r1, s1, r2, s2 = next(iter(window._preview[2].info["_points"].values()))
    values = window.op_panel.params()
    assert (values["r1"], values["r2"]) == (r1, r2) and "found" in window.op_panel._form._labels["r1"].text()
    assert f"r1={r1}" in window.sb_last.text() and f"r2={r2}" in window.sb_last.text()


def test_split_and_difference_views(window, qapp):
    import cv2
    window.load_sample("low_contrast")
    window.apply_instant(R.get("intensity.negative"))
    o, r = window.state.original, window.state.current
    window.set_view_mode("Split (wipe)")
    qapp.processEvents()
    shown = window.result_panel.view._array
    x = round(o.shape[1] * window.result_panel.split_slider.value() / 100)
    assert not window.original_panel.isVisibleTo(window)
    assert np.array_equal(shown[:, :x], o[:, :x]) and np.array_equal(shown[:, x:], r[:, x:])
    window.result_panel.split_slider.setValue(20)
    assert window.result_panel.view._divider == round(o.shape[1] * 0.2)
    window.set_view_mode("Difference |O − R|")
    assert np.array_equal(window.result_panel.view._array, cv2.absdiff(o, r))
    assert window.original_panel.isVisibleTo(window) and "|ORIGINAL − RESULT|" == window.result_panel.title.text()
    window.set_view_mode("Side by side")
    assert np.array_equal(window.result_panel.view._array, r)


def test_psnr_in_the_status_bar(window):
    window.load_sample("checker")
    assert window.sb_quality.text() == "PSNR vs Original: identical"
    noise = R.get("lab.noise")
    window.apply(noise, noise.defaults())
    assert window.sb_quality.text().startswith("PSNR vs Original ") and "dB" in window.sb_quality.text()


def test_pixel_grid_and_inspector(window, qapp):
    window.load_sample("wheel")
    view = window.result_panel.view
    view.set_view(40.0)                       # values are written into the pixels from 32×
    qapp.processEvents()
    assert not window.grab().isNull()
    window.analysis_tabs.setCurrentWidget(window.inspector)
    window._hovered(215, 240)
    table, value = window.inspector.tables["Original"]
    assert table.item(2, 2).text() != "" and value.text().startswith("RGB(")


def test_pipeline_export_and_reimport_through_the_window(window, tmp_path):
    from core import pipeline as P
    window.load_sample("tiling")
    window.apply(R.get("affine.rotate"), {"angle": 15.0})
    window.apply_instant(R.get("intensity.negative"))
    path = tmp_path / "p.json"
    path.write_text(P.to_json(window.current_pipeline()), encoding="utf-8")
    expected = window.state.current.copy()
    window.load_sample("tiling")
    assert window.run_pipeline_file(path)
    assert np.array_equal(window.state.current, expected) and window.history.list.count() == 3


def _drain(window, qapp):
    window.runner.wait()
    for _ in range(5):
        qapp.processEvents()


def test_heavy_work_runs_in_a_worker_and_stale_results_are_dropped(window, qapp):
    window.load_sample("low_contrast")
    window.runner.heavy_pixels = 0                       # treat everything as heavy: use the thread pool
    gamma = R.get("intensity.gamma")
    window.preview(gamma, {"gamma": 0.3})
    window.preview(gamma, {"gamma": 2.0})                # the slider moved again before the first finished
    _drain(window, qapp)
    assert window._preview is not None and window._preview[1] == {"gamma": 2.0}
    window.apply(gamma, {"gamma": 2.0})                  # reuses the finished preview
    assert window.state.entries()[-1].op_id == "intensity.gamma"
    window.apply(R.get("filters.median"), {"k": 5})      # not previewed: computed in the worker, then committed
    _drain(window, qapp)
    assert window.state.entries()[-1].op_id == "filters.median"
    window.preview(gamma, {"gamma": 0.5})
    window.cancel_preview()                              # cancelled before it finished: must not appear
    _drain(window, qapp)
    assert window._preview is None and not window.sb_busy.isVisible()


def test_filter_shootout_median_wins_on_salt_and_pepper(window):
    window.load_sample("tiling")
    noise = R.get("lab.noise")
    window.apply(noise, {**noise.defaults(), "kind": "Salt & pepper", "density": 10.0})
    dialog = window.shootout_dialog()
    scores = {name.split()[0]: p for name, _, p in dialog.results()}
    assert scores["Median"] > scores["Mean"] + 5 and scores["Median"] > scores["Gaussian"] + 5 > scores["Input"]
    dialog.close()



def test_caravaggio_lab_order_is_stable():
    names = [op.name for op in R.by_section("caravaggio")]
    assert names[0] == "Log Transform" and names[-1] == "Add Noise"



def test_big_kernels_are_heat_maps_with_hover_and_median_is_a_neighbourhood(window):
    from types import SimpleNamespace
    window.load_sample("discs")
    unsharp = R.get("lab.unsharp")
    window.op_panel.select_op(unsharp)
    window.op_panel.set_params({"k": 9})
    plot = window.theory.plot
    ax = plot.figure.axes[0]
    assert len(ax.texts) == 0 and "Hover" in window.theory.plot_note.text()       # no numbers in a 9×9 grid
    plot._motion(SimpleNamespace(inaxes=ax, xdata=4.0, ydata=4.0))
    assert "[4, 4] =" in plot._title.get_text()                                  # value on hover
    window.op_panel.select_op(R.get("filters.median"))
    assert plot._title.get_text().startswith("Neighbourhood 5×5") and len(plot.figure.axes[0].texts) == 0
    window.op_panel.select_op(R.get("filters.mean"))
    assert plot._title.get_text().startswith("Kernel 5×5") and len(plot.figure.axes[0].texts) == 25


def test_clicking_the_image_sets_the_region_growing_seed(window):
    window.load_sample("low_contrast")
    op = R.get("mondrian.region")
    window.op_panel.select_op(op)
    window.original_panel.view.clicked.emit(123, 45)
    values = window.op_panel.params()
    assert (values["seed_x"], values["seed_y"]) == (123, 45)
    assert window.op_panel._form.sliders["seed_x"].maximum() == 639   # x ∈ [0, W − 1]



class FakeCamera:
    """Stands in for cv2.VideoCapture: returns sample frames, no real camera needed."""

    def __init__(self):
        from core.samples import load_sample
        self.frame = load_sample("wheel")
        self.released = False

    def read(self):
        return True, self.frame.copy()

    def release(self):
        self.released = True


def test_webcam_live_mode_with_a_fake_camera(window, qapp):
    cam = FakeCamera()
    window.op_panel.select_op(R.get("intensity.negative"))
    dialog = window.open_webcam(cam)
    dialog.tick()
    assert not dialog.result_view.pixmap().isNull() and "Negative" in dialog.status.text()
    window.op_panel.select_op(R.get("matisse.kmeans"))               # heavy: not run live
    dialog.tick()
    assert "too slow" in dialog.status.text()
    dialog._snapshot()                                               # frame becomes the Original
    assert window.state.name == "Webcam snapshot" and window.state.original.shape == cam.frame.shape
    dialog.close()
    assert cam.released


def test_webcam_is_disabled_without_a_camera(window, monkeypatch):
    import app.main_window as mw
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(mw, "open_camera", lambda: None)
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    assert window.open_webcam() is None and not window.act_webcam.isEnabled()
    from app.dialogs.webcam import camera_help
    assert camera_help() in shown[0]                                 # tells the user where to look
    assert "Settings → Privacy & security → Camera" in camera_help("win32")
    assert "System Settings → Privacy & Security → Camera" in camera_help("darwin")
    assert "Windows" not in camera_help("darwin") and "macOS" not in camera_help("win32")


LONG_FORMULA_OPS = ["escher.components", "mondrian.watershed", "mondrian.region", "matisse.hue", "matisse.channels",
                    "mondrian.edges", "affine.rotate"]


@pytest.mark.parametrize("size, squeeze", [((1280, 800), False), ((1440, 900), False), ((1100, 700), True)])
def test_theory_text_always_fits_the_panel(qapp, tmp_path, size, squeeze):
    from PySide6.QtCore import Qt
    from app.main_window import MainWindow
    win = MainWindow(QSettings(str(tmp_path / "t.ini"), QSettings.Format.IniFormat))
    win.resize(*size)
    win.show()
    if squeeze:  # what happened on the Windows runner: the neighbour dock takes almost all the width
        win.resizeDocks([win.dock_analysis, win.dock_lesson], [2000, 50], Qt.Orientation.Horizontal)
    qapp.processEvents()
    assert win.dock_lesson.width() >= 380
    win.load_sample("low_contrast")
    for op_id in LONG_FORMULA_OPS:
        win.op_panel.select_op(R.get(op_id))
        for _ in range(3):
            qapp.processEvents()
        theory = win.theory
        viewport = theory.scroll.viewport().width()
        body = theory.scroll.widget()
        assert body.minimumSizeHint().width() <= viewport, (op_id, size)            # nothing forces a wider page
        pix = theory.formula.pixmap()
        assert pix.width() / pix.devicePixelRatio() <= theory.formula.width() + 1, (op_id, size)   # formula fits
    win.close()


def test_histogram_shows_bars_at_0_and_255_for_binary_results(window, qapp):
    window.load_sample("text")
    th = R.get("morph.threshold")
    window.op_panel.select_op(R.get("basics.flip_h"))        # leave the threshold's input-histogram view
    window.apply(th, th.defaults())
    window.histogram.set_overlay(None)
    window._set_active(window.result_panel)
    ax = window.histogram.ax
    lo, hi = ax.get_xlim()
    assert lo < -2 and hi > 257                              # margins on both sides
    bars = {round(p.get_x() + p.get_width() / 2): p.get_height() for p in ax.patches}
    assert set(bars) == {0, 255} and all(h > 0 for h in bars.values())
    window.op_panel.select_op(R.get("escher.skeleton"))      # ~99 % black: the bar at 0 must be there
    window.load_sample("holes")
    window.apply(R.get("escher.skeleton"), R.get("escher.skeleton").defaults())
    bars = {round(p.get_x() + p.get_width() / 2): p.get_height() for p in window.histogram.ax.patches}
    assert bars[0] > 95 and 255 in bars



def test_applying_another_op_than_the_selected_one_is_safe(window, tmp_path):
    """Importing a pipeline while some other operation is selected must not touch that op's panels."""
    from core import pipeline as P
    window.load_sample("text")
    window.op_panel.select_op(R.get("intensity.gamma"))
    path = tmp_path / "p.json"
    path.write_text(P.to_json([P.Step("morph.threshold", {"method": "Otsu", "T": 128, "invert": False})]))
    assert window.run_pipeline_file(path)
    assert window.state.entries()[-1].op_id == "morph.threshold" and window.theory._op.id == "intensity.gamma"



class BlockedCamera(FakeCamera):
    """Opens, but never delivers a frame (what a privacy block looks like)."""

    def read(self):
        return False, None


def test_webcam_that_sends_no_frames_stops_with_a_clear_message(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from app.dialogs.webcam import MAX_FAILED_READS
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    dialog = window.open_webcam(BlockedCamera())
    for _ in range(MAX_FAILED_READS):
        dialog.tick()
    from app.dialogs.webcam import camera_help
    assert not dialog.timer.isActive() and "no pictures" in shown[0] and camera_help() in shown[0]
    dialog.close()


def test_only_the_chosen_modes_parameters_are_visible(window):
    window.load_sample("discs")
    window.op_panel.select_op(R.get("mondrian.hough"))
    form = window.op_panel._form
    form.set_values({"mode": "Circles"})
    assert form.sliders["votes"].isHidden() and not form.sliders["min_r"].isHidden()
    form.set_values({"mode": "Lines"})
    assert not form.sliders["votes"].isHidden() and form.sliders["min_r"].isHidden()
    window.op_panel.select_op(R.get("lab.bitplanes"))
    form = window.op_panel._form
    assert not form.sliders["plane"].isHidden() and form.sliders["top"].isHidden()     # Single plane
    form.set_values({"mode": "All 8 planes (grid)"})
    assert form.sliders["plane"].isHidden() and form.sliders["top"].isHidden()
    window.op_panel.select_op(R.get("morph.threshold"))                               # found T stays visible
    form = window.op_panel._form
    assert not form.sliders["T"].isHidden() and not form.sliders["T"].isEnabled()


def test_status_line_puts_the_result_first(window):
    window.load_sample("discs")
    hough = R.get("mondrian.hough")
    window.apply(hough, {**hough.defaults(), "mode": "Circles"})
    text = window.sb_last.text()
    assert text.startswith("Hough Lines & Circles: 15 circles · ") and text.index("ms") < text.index("mode=")
    assert window.sb_last.toolTip() == text


def test_recent_files_menu(window, tmp_path):
    from core.io import write_image
    from PySide6.QtWidgets import QMenu
    a = write_image(tmp_path / "bir.png", np.full((6, 8), 10, np.uint8))
    b = write_image(tmp_path / "iki.png", np.full((6, 8), 20, np.uint8))
    window.open_path(a)
    window.open_path(b)
    assert window.recent_paths()[:2] == [b, a]                         # newest first
    a.unlink()                                                         # deleted files drop out
    menu = QMenu()
    window.fill_recent_menu(menu)
    names = [act.text() for act in menu.actions() if act.text()]
    assert "iki.png" in names and "bir.png" not in names and "Clear Recent" in names


def test_export_comparison(window, tmp_path):
    from app.file_actions import GAP
    from core.io import read_image
    window.load_sample("low_contrast")
    window.apply_instant(R.get("basics.rot_cw"))                       # Result is 480×640: scaled to match
    out = window.export_comparison(tmp_path / "karşılaştırma.png")
    img, _ = read_image(out)
    assert img.shape[0] == 480 and img.shape[1] == 640 + GAP + round(480 * 480 / 640)


def test_help_dialogs(window):
    from app.help_dialogs import quick_start_box, shortcuts_box
    assert "Ctrl+K" in quick_start_box(window).text() and "<b>Webcam</b> button" in quick_start_box(window).text()
    assert "Ctrl+Shift+Z" in shortcuts_box(window).text()



def test_numbers_use_a_decimal_point_whatever_the_system_language(qapp, tmp_path):
    from PySide6.QtCore import QLocale
    from PySide6.QtWidgets import QDoubleSpinBox
    from app.main_window import MainWindow
    QLocale.setDefault(QLocale(QLocale.Language.Turkish, QLocale.Country.Turkey))   # like Miray's Mac
    win = MainWindow(QSettings(str(tmp_path / "l.ini"), QSettings.Format.IniFormat))
    win.load_sample("discs")
    win.op_panel.select_op(R.get("mondrian.watershed"))
    spin = win.op_panel._form.findChild(QDoubleSpinBox)
    assert spin.text() == "0.70"
    win.close()


def test_result_header_shows_the_chain_and_start_from_original(window):
    window.load_sample("low_contrast")
    panel, ops = window.result_panel, window.op_panel
    assert not panel.start_btn.isVisibleTo(window)                       # nothing applied yet
    window.apply_instant(R.get("basics.grayscale"))
    window.apply(R.get("affine.rotate"), {"angle": 30.0})
    window.apply(R.get("affine.scale"), {"sx": 2.0})
    assert panel.chain.text() == "·  Grayscale → Rotation 30° → Scale ×2"
    assert panel.start_btn.isVisibleTo(window)
    ops.select_op(R.get("intensity.gamma"))
    assert ops.chain_notice.isVisibleTo(window) and "3 steps" in ops.chain_text.text()
    panel.start_btn.click()                                              # back to the Original
    assert np.array_equal(window.state.current, window.state.original)
    assert not panel.start_btn.isVisibleTo(window) and not ops.chain_notice.isVisibleTo(window)
    window.undo()                                                        # the chain comes back
    assert "Scale ×2" in panel.chain.text()
    window.apply_instant(R.get("intensity.negative"))
    assert panel.chain.text() == "·  4 steps" and "4. Negative" in panel.chain.toolTip()



def test_a_huge_result_does_not_shrink_the_original(window, qapp):
    window.load_sample("low_contrast")
    window.apply(R.get("affine.scale"), {"sx": 5.0})          # 3200×2400 Result
    qapp.processEvents()
    o, r = window.original_panel.view, window.result_panel.view
    assert o.zoom() == pytest.approx(o.fit_scale()) and o.zoom() > 0.3   # Original still fills its panel
    assert r.zoom() == pytest.approx(r.fit_scale())



def test_uniform_scale_reports_sy_equal_to_sx(window):
    window.load_sample("low_contrast")
    scale = R.get("affine.scale")
    window.apply(scale, {"sx": 1.03, "sy": 1.5, "uniform": True})       # a stale sy from before Uniform
    assert "sx=1.03" in window.sb_last.text() and "sy=1.03" in window.sb_last.text()
    assert window.state.entries()[-1].params["sy"] == pytest.approx(1.03)


def test_samples_button_in_the_toolbar_loads_every_sample(window):
    from core.samples import SAMPLES
    from PySide6.QtWidgets import QToolBar, QToolButton
    button = window.samples_button
    toolbar = window.findChild(QToolBar, "MainToolbar")
    first = toolbar.actions()[:2]
    assert [first[0].iconText(), toolbar.widgetForAction(first[1]).text()] == ["Open", "Samples ▾"]  # next to Open
    assert button.isEnabled() and button.popupMode() == QToolButton.ToolButtonPopupMode.InstantPopup
    file_menu = window.menuBar().actions()[0].menu()
    open_sample = next(a.menu() for a in file_menu.actions() if a.text() == "Open Sample")
    titles = [a.text().replace("&&", "&") for a in button.menu().actions()]  # && shows a literal &
    assert [a.text() for a in button.menu().actions()] == [a.text() for a in open_sample.actions()]
    assert titles == [s.title for s in SAMPLES] and len(titles) == 7
    for sample, action in zip(SAMPLES, button.menu().actions()):
        action.trigger()
        assert window.state.name == f"{sample.title} (sample)"
        assert len(window.state.entries()) == 1 and np.array_equal(window.state.current, window.state.original)
        window.apply_instant(R.get("basics.grayscale"))                       # the next sample starts fresh



# ----- Mac test (Miray, 25 Nov) ------------------------------------------------------------------
def test_status_line_is_shortened_not_cut_and_notes_stay_in_the_panel(window, qapp):
    window.load_sample("low_contrast")
    erode = R.get("morph.erode")
    window.op_panel.select_op(erode)
    window.apply(erode, erode.defaults())
    qapp.processEvents()
    line, size = window.sb_last, window.sb_size
    assert "threshold first" in line.text() and line.toolTip() == line.text()   # full text, in the tooltip too
    assert line.geometry().right() < size.geometry().left()                       # never under "Result 640×480"
    shown = QLabel.text(line)                                                     # what is painted
    assert len(shown) <= len(line.text()) and (shown == line.text() or shown.endswith("…"))
    note = window.op_panel.note
    assert note.isVisibleTo(window) and "Tip: threshold first" in note.text()
    assert "Input converted to grayscale" not in note.text() or "grayscale" in note.text()
    window.op_panel.select_op(R.get("intensity.gamma"))                           # another op: the note goes
    assert not note.isVisibleTo(window)


def test_cancel_adds_nothing_and_restores_the_controls(window, qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    window.load_sample("low_contrast")
    gamma = R.get("intensity.gamma")
    window.op_panel.select_op(gamma)
    window.op_panel.set_params({"gamma": 2.5})
    QTest.qWait(250)                                                              # live preview (debounced)
    assert window._preview is not None
    QTest.mouseClick(window.op_panel.cancel_btn, Qt.MouseButton.LeftButton)
    QTest.qWait(250)
    assert len(window.state.entries()) == 1 and window._preview is None
    assert window.op_panel.params()["gamma"] == pytest.approx(1.0)               # controls back too
    window.op_panel.apply_btn.click()                                             # γ = 1 changes nothing
    QTest.qWait(50)
    assert len(window.state.entries()) == 1 and "did not change" in window.sb_last.text()
    window.op_panel.set_params({"gamma": 0.5})
    window.op_panel.apply_btn.click()
    QTest.qWait(50)
    assert window.state.entries()[-1].op_id == "intensity.gamma"
    window.op_panel.set_params({"gamma": 3.0})
    QTest.qWait(250)
    window.op_panel.cancel_btn.click()                                            # back to the applied 0.5
    assert window.op_panel.params()["gamma"] == pytest.approx(0.5) and len(window.state.entries()) == 2


def test_slicing_shows_its_range_on_the_histogram_and_the_share_in_the_panel(window):
    window.load_sample("low_contrast")
    op = R.get("lab.slicing")
    window.op_panel.select_op(op)
    params = {**op.defaults(), "lo": 150, "hi": 180}
    window.preview(op, params)
    assert window.histogram._span == (150, 180) and window.histogram._overlay is not None
    assert "% of the pixels are in [150, 180]" in window.op_panel.note.text()
    window.preview(op, {**params, "lo": 230, "hi": 250})                         # nothing there
    assert "0.0 %" in window.op_panel.note.text() and "the input only has levels" in window.op_panel.note.text()


def test_color_slicing_picks_the_prototype_from_a_click(window):
    window.load_sample("wheel")
    op = R.get("matisse.color_slice")
    window.op_panel.select_op(op)
    form = window.op_panel._form
    assert form.swatch is not None
    img = window.state.current
    y, x = np.argwhere((img[..., 2] > 200) & (img[..., 1] < 60) & (img[..., 0] < 60))[0]   # a red pixel
    window._image_clicked(int(x), int(y))
    b, g, r = (int(v) for v in img[y, x])
    assert (form.values()["r"], form.values()["g"], form.values()["b"]) == (r, g, b)
    assert form.swatch.rgb == (r, g, b) and f"RGB ({r}, {g}, {b})" in form.swatch.text.text()


def test_hue_segmentation_draws_the_selected_hue_range(window, qapp):
    window.load_sample("wheel")
    window.op_panel.select_op(R.get("matisse.hue"))
    strip = window.op_panel._form.hue_strip
    assert strip is not None and (strip.lo, strip.hi) == (35, 85)
    window.op_panel.set_params({"h_lo": 20, "h_hi": 40})
    assert (strip.lo, strip.hi) == (20, 40)
    qapp.processEvents()
    strip.grab()                                                                  # paints without errors


def test_binary_shape_ops_threshold_a_gray_input_and_say_how(window):
    window.load_sample("discs")                                                   # gray, not 0/255
    op = R.get("escher.components")
    window.op_panel.select_op(op)
    window.apply(op, op.defaults())
    info_note = window.op_panel.note.text()
    assert "Input thresholded: Otsu, T = " in info_note and "objects" in info_note
    assert "T" in window.op_panel._form._labels["T"].text() and "found" in window.op_panel._form._labels["T"].text()
    assert window.histogram._marker is not None                                    # T on the histogram



def test_webcam_button_next_to_samples_opens_live_mode_or_explains(window, monkeypatch):
    import app.main_window as mw
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox, QToolBar, QToolButton
    from app.dialogs.webcam import WebcamDialog, camera_help
    toolbar = window.findChild(QToolBar, "MainToolbar")
    a = toolbar.actions()[:4]
    assert [a[0].iconText(), toolbar.widgetForAction(a[1]).text(), toolbar.widgetForAction(a[2]).text(),
            a[3].iconText()] == ["Open", "Samples ▾", "Webcam", "Save"]
    button = window.webcam_button
    assert isinstance(button, QToolButton) and button.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextBesideIcon
    assert not button.icon().isNull() and "camera image in real time" in button.toolTip()
    line = button.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, "Webcam").height()
    assert toolbar.iconSize().height() == min(16, line)                       # the glyph is not taller than the text
    assert button.sizeHint().height() == window.samples_button.sizeHint().height()  # the toolbar keeps its height
    assert "Tools → Webcam Live Mode" in button.toolTip()
    # No camera: the existing message on every click; the button stays enabled (the menu entry is disabled as before).
    monkeypatch.setattr(mw, "open_camera", lambda: None)
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kw: shown.append(args[2]))
    button.click()
    button.click()
    assert len(shown) == 2 and all("No camera could be opened" in m and camera_help() in m for m in shown)
    assert button.isEnabled() and not window.act_webcam.isEnabled()
    # A camera: the same live window as Tools → Webcam Live Mode.
    cam = FakeCamera()
    monkeypatch.setattr(mw, "open_camera", lambda: cam)
    button.click()
    dialogs = [d for d in window.findChildren(WebcamDialog) if d.isVisible()]
    assert len(dialogs) == 1 and dialogs[0].windowTitle() == "Webcam live mode"
    dialogs[0].close()
    assert cam.released


def test_webcam_glyph_follows_the_theme_text_color(window):
    from PySide6.QtGui import QColor
    from app import theme

    from PySide6.QtWidgets import QToolBar
    size = window.findChild(QToolBar, "MainToolbar").iconSize().width()

    def lens_color() -> str:  # the filled lens, 6.75/16 of the way down the glyph
        image = window.webcam_button.icon().pixmap(size, size).toImage()
        return image.pixelColor(size // 2, round(size * 6.75 / 16)).name()

    assert lens_color() == QColor(theme.DARK.text).name()
    window.set_theme("light")
    assert lens_color() == QColor(theme.LIGHT.text).name()
