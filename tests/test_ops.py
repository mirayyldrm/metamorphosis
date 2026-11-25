"""Known-value tests for the A–F operations (SPEC §12)."""

from __future__ import annotations

import numpy as np
import pytest

from core import registry as R
from ops import affine, basics, filters, histogram, intensity, morphology


def test_grayscale_weights():
    px = np.array([[[10, 20, 30]]], np.uint8)  # B, G, R
    expected = round(0.299 * 30 + 0.587 * 20 + 0.114 * 10)
    assert abs(int(basics.grayscale(px)[0, 0]) - expected) <= 1


def test_grayscale_of_gray_is_copy(gray):
    out = basics.grayscale(gray)
    assert np.array_equal(out, gray) and out is not gray


@pytest.mark.parametrize("fn", [basics.flip_h, basics.flip_v, basics.flip_both])
def test_flip_twice_is_identity(fn, color):
    assert np.array_equal(fn(fn(color)), color)


def test_flip_conventions_follow_slides():
    img = np.arange(6, dtype=np.uint8).reshape(2, 3)   # [[0,1,2],[3,4,5]]
    assert basics.flip_h(img).tolist() == [[3, 4, 5], [0, 1, 2]]  # upside-down
    assert basics.flip_v(img).tolist() == [[2, 1, 0], [5, 4, 3]]  # mirror


def test_four_quarter_turns_are_identity(color):
    out = color
    for _ in range(4):
        out = basics.rotate_cw(out)
    assert np.array_equal(out, color)


def test_rotations_match_formulas():
    img = np.arange(6, dtype=np.uint8).reshape(2, 3)   # H=2, W=3
    h, w = img.shape
    cw, ccw = basics.rotate_cw(img), basics.rotate_ccw(img)
    assert cw.shape == ccw.shape == (3, 2)
    for r in range(3):
        for c in range(2):
            assert cw[r, c] == img[h - 1 - c, r]       # g(r,c) = f(H-1-c, r)
            assert ccw[r, c] == img[c, w - 1 - r]      # g(r,c) = f(c, W-1-r)
    assert np.array_equal(basics.rotate_180(img), basics.flip_both(img))


def test_gamma_one_is_identity(color):
    assert np.array_equal(intensity.gamma_correct(color, 1.0), color)


def test_gamma_direction():
    lut_bright, lut_dark = intensity.gamma_lut(0.5), intensity.gamma_lut(2.0)
    assert lut_bright[0] == 0 and lut_bright[255] == 255
    assert lut_bright[64] > 64 > lut_dark[64]          # γ<1 brightens, γ>1 darkens
    assert np.all(np.diff(lut_dark.astype(int)) >= 0)  # monotonic


def test_gamma_lut_value():
    assert intensity.gamma_lut(0.5)[64] == round(255 * (64 / 255) ** 0.5)


# ----- C · intensity --------------------------------------------------------------
def test_negative_known_values(gray):
    assert intensity.negative(np.array([[0, 255, 100]], np.uint8)).tolist() == [[255, 0, 155]]
    assert np.array_equal(intensity.negative(intensity.negative(gray)), gray)


def test_contrast_stretch_identity_and_known_points(gray):
    assert np.array_equal(intensity.contrast_stretch(gray, 0, 0, 255, 255), gray)
    lut = intensity.contrast_stretch(np.arange(256, dtype=np.uint8).reshape(16, 16), 50, 0, 150, 255).ravel()
    assert lut[0] == 0 and lut[50] == 0 and lut[150] == 255 and lut[255] == 255
    assert lut[100] == round((255 - 0) / (150 - 50) * (100 - 50) + 0)  # middle piece: (s2-s1)/(r2-r1)·(r-r1)+s1


def test_contrast_stretch_threshold_special_case_is_binary():
    ramp = np.arange(256, dtype=np.uint8).reshape(16, 16)
    out = intensity.contrast_stretch(ramp, 128, 0, 128, 255).ravel()
    assert set(np.unique(out)) == {0, 255} and out[128] == 0 and out[129] == 255


def test_contrast_stretch_swaps_crossed_points():
    ramp = np.arange(256, dtype=np.uint8).reshape(16, 16)
    a = intensity.contrast_stretch(ramp, 200, 255, 50, 0)
    b = intensity.contrast_stretch(ramp, 50, 0, 200, 255)
    assert np.array_equal(a, b)


def test_auto_stretch_uses_full_range():
    img = np.linspace(70, 160, 64 * 64).reshape(64, 64).astype(np.uint8)
    out = intensity.contrast_stretching(img)
    assert out.min() == 0 and out.max() == 255


def test_luminance_stretch_keeps_hue_better_than_per_channel():
    import cv2
    img = np.zeros((10, 10, 3), np.uint8)
    img[:, :5] = (60, 80, 120)
    img[:, 5:] = (90, 100, 110)
    hue = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2HSV)[..., 0].astype(int)  # noqa: E731
    lum = intensity.contrast_stretching(img, color_mode="Luminance (Lab L)")
    per = intensity.contrast_stretching(img, color_mode="Per channel")
    assert np.abs(hue(lum) - hue(img)).mean() < np.abs(hue(per) - hue(img)).mean()


# ----- B · affine ------------------------------------------------------------------
def test_rotation_zero_is_identity_and_90_expands(color):
    assert np.array_equal(affine.rotate(color, 0.0, expand=True, interpolation="Nearest"), color)
    h, w = color.shape[:2]
    assert affine.rotate(color, 90.0, expand=True).shape[:2] == (w, h)
    assert affine.rotate(color, 45.0, expand=False).shape == color.shape   # slide behavior: same canvas


def test_fit_matrix_bounding_box():
    M, size = affine.fit_matrix(np.array([[1, 0.5, 0], [0, 1, 0]], float), 100, 40)
    assert size == (120, 40) and M[0, 2] == 0                              # 100 + 0.5·40 wide
    M, size = affine.fit_matrix(np.array([[1, -0.5, 0], [0, 1, 0]], float), 100, 40)
    assert size == (120, 40) and M[0, 2] == 20                             # negative shear shifted right


def test_translate_moves_pixels_and_keeps_size():
    img = np.zeros((20, 30), np.uint8)
    img[5, 7] = 255
    out = affine.translate(img, dx=3, dy=4, interpolation="Nearest")
    assert out.shape == img.shape and out[9, 10] == 255 and out[5, 7] == 0


def test_scale_output_size_and_white_border():
    img = np.zeros((20, 30, 3), np.uint8)
    assert affine.scale(img, 2.0, 0.5, uniform=False).shape[:2] == (10, 60)
    assert affine.scale(img, 2.0, 0.5, uniform=True).shape[:2] == (40, 60)
    sheared = affine.shear(img, "X", 0.5, 0.0, border="White")
    assert sheared.shape[:2] == (20, 40) and tuple(sheared[0, -1]) == (255, 255, 255)


def test_huge_scale_is_refused():
    with pytest.raises(ValueError, match="reduce the scale"):
        affine.scale(np.zeros((4000, 4000), np.uint8), 5.0, 5.0)


# ----- D · filters -----------------------------------------------------------------
def test_mean_of_constant_is_constant():
    img = np.full((20, 20), 77, np.uint8)
    for out in (filters.mean_filter(img, 5), filters.gaussian_filter(img, 7, 2.0), filters.median_filter(img, 5)):
        assert np.all(out == 77)


def test_median_removes_isolated_speck_but_mean_does_not():
    img = np.full((21, 21), 100, np.uint8)
    img[10, 10] = 255
    assert filters.median_filter(img, 3)[10, 10] == 100
    assert filters.mean_filter(img, 3)[10, 10] > 100


def test_laplacian_is_zero_on_flat_and_kernel_matches_slide():
    import cv2
    flat = np.full((15, 15), 90, np.uint8)
    assert np.all(filters.laplacian(flat, smooth=False) == 0)
    dot = np.zeros((5, 5), np.float64)
    dot[2, 2] = 1
    lap = cv2.Laplacian(dot, cv2.CV_64F, ksize=1)
    assert lap[1:4, 1:4].tolist() == [[0, 1, 0], [1, -4, 1], [0, 1, 0]]


def test_sobel_x_sees_vertical_edges_only():
    img = np.zeros((20, 20), np.uint8)
    img[:, 10:] = 200
    gx = filters.sobel(img, mode=filters.SOBEL_MODES[0], smooth=False)
    gy = filters.sobel(img, mode=filters.SOBEL_MODES[1], smooth=False)
    assert gx[10, 9:11].max() > 0 and gy.max() == 0
    assert filters.sobel(img, mode=filters.SOBEL_MODES[3]).ndim == 3        # direction is shown in color


# ----- E · histogram ---------------------------------------------------------------
def test_histogram_percentages_and_stats():
    img = np.full((10, 10), 42, np.uint8)
    (name, h), = histogram.histogram(img)
    assert name == "gray" and h[42] == pytest.approx(100.0) and h.sum() == pytest.approx(100.0)
    s = histogram.stats(img)
    assert s["mean"] == 42 and s["std"] == 0 and s["entropy"] == 0
    two = np.array([[0, 255]], np.uint8)
    assert histogram.stats(two)["entropy"] == pytest.approx(1.0)


def test_manual_equalization_matches_opencv_closely():
    import cv2
    from core.samples import load_sample
    gray = cv2.cvtColor(load_sample("low_contrast"), cv2.COLOR_BGR2GRAY)
    manual = histogram.equalize_hist_manual(gray).astype(int)
    opencv = cv2.equalizeHist(gray).astype(int)
    assert np.abs(manual - opencv).mean() < 3
    lut_in, lut_out = np.unique(gray), np.unique(manual)
    assert len(lut_out) <= len(lut_in)                                     # a mapping never invents levels


def test_manual_equalization_spreads_a_narrow_histogram():
    img = np.linspace(100, 140, 64 * 64).reshape(64, 64).astype(np.uint8)
    out = histogram.equalize_hist_manual(img)
    assert out.max() == 255 and out.min() < 20


def test_color_equalization_changes_only_brightness():
    import cv2
    from core.samples import load_sample
    img = load_sample("low_contrast")
    out = histogram.equalize(img)
    a = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb).astype(int)
    b = cv2.cvtColor(out, cv2.COLOR_BGR2YCrCb).astype(int)
    assert np.abs(a[..., 1:] - b[..., 1:]).mean() < 2 < np.abs(a[..., 0] - b[..., 0]).mean()


# ----- F · threshold & morphology --------------------------------------------------
def _bimodal() -> np.ndarray:
    rng = np.random.default_rng(0)
    img = np.where(rng.random((80, 80)) < 0.5, 60, 190) + rng.normal(0, 8, (80, 80))
    return np.clip(img, 0, 255).astype(np.uint8)


def test_otsu_and_iterative_thresholds_fall_between_the_modes():
    img = _bimodal()
    t_iter, n, binary = morphology.iterative_global_threshold(img)
    _, info = morphology._threshold(img, "Otsu", 128, False)
    assert 60 < t_iter < 190 and 60 < info["T"] < 190 and 1 <= n < 100
    assert set(np.unique(binary)) == {0, 255}


def test_iterative_threshold_known_value():
    img = np.array([[50] * 4 + [200] * 4], np.uint8)
    T, n, binary = morphology.iterative_global_threshold(img)
    assert T == 125 and n == 1 and binary.tolist() == [[0] * 4 + [255] * 4]


def test_threshold_invert_and_manual():
    img = np.array([[10, 200]], np.uint8)
    assert morphology.threshold(img, "Manual (fixed T)", 100).tolist() == [[0, 255]]
    assert morphology.threshold(img, "Manual (fixed T)", 100, invert=True).tolist() == [[255, 0]]


def test_opening_and_closing_are_idempotent():
    from core.samples import load_sample
    img = load_sample("holes")
    se = dict(shape="Ellipse (disk)", size=7)
    open_op, close_op = R.get("morph.open").fn, R.get("morph.close").fn
    once = open_op(img, **se)
    assert np.array_equal(open_op(once, **se), once)
    once = close_op(img, **se)
    assert np.array_equal(close_op(once, **se), once)


def test_erode_shrinks_dilate_grows_close_fills_hole():
    img = np.zeros((30, 30), np.uint8)
    img[5:25, 5:25] = 255
    img[14:16, 14:16] = 0                                                  # 2×2 hole
    area = np.count_nonzero(img)
    assert np.count_nonzero(R.get("morph.erode").fn(img, "Rect", 3)) < area
    assert np.count_nonzero(R.get("morph.dilate").fn(img, "Rect", 3)) > area
    assert R.get("morph.close").fn(img, "Rect", 5)[14, 14] == 255


def test_structuring_elements():
    assert morphology.structuring_element("Line (horizontal)", 5).shape == (1, 5)
    assert morphology.structuring_element("Line (vertical)", 5).shape == (5, 1)
    cross = morphology.structuring_element("Cross", 3)
    assert cross.tolist() == [[0, 1, 0], [1, 1, 1], [0, 1, 0]]



def test_kernels_match_the_slides():
    assert filters.laplacian_kernel(1).tolist() == [[0, 1, 0], [1, -4, 1], [0, 1, 0]]
    assert filters.laplacian_kernel(3).tolist() == [[2, 0, 2], [0, -8, 0], [2, 0, 2]]
    assert filters.sobel_kernel(3).tolist() == [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
    assert filters.sobel_kernel(3, y=True).tolist() == [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]
    assert filters.sobel_kernel(1).tolist() == [[-1, 0, 1]]
    assert R.get("filters.mean").kernel({"k": 3}).sum() == pytest.approx(1.0)
    assert R.get("filters.gaussian").kernel({"k": 5, "sigma": 1.0}).sum() == pytest.approx(1.0)


def test_kernels_reproduce_their_filters():
    """Filtering with the displayed kernel gives the filter's own result."""
    import cv2
    img = np.random.default_rng(3).integers(0, 256, (40, 50)).astype(np.float64)
    lap = cv2.filter2D(img, cv2.CV_64F, filters.laplacian_kernel(3), borderType=cv2.BORDER_REFLECT_101)
    assert np.allclose(lap, cv2.Laplacian(img, cv2.CV_64F, ksize=3))
    sob = cv2.filter2D(img, cv2.CV_64F, filters.sobel_kernel(5), borderType=cv2.BORDER_REFLECT_101)
    assert np.allclose(sob, cv2.Sobel(img, cv2.CV_64F, 1, 0, ksize=5))
    u8 = img.astype(np.uint8)
    unsharp_k = R.get("lab.unsharp").kernel({"amount": 1.5, "k": 5, "sigma": 0.0})
    via_kernel = np.clip(cv2.filter2D(u8.astype(np.float64), -1, unsharp_k), 0, 255)
    # The app rounds the blurred copy to 8 bits and truncates the result; the single kernel is exact float.
    assert np.abs(via_kernel - R.get("lab.unsharp").fn(u8, 1.5, 5, 0.0)).max() <= 2


def test_transfer_curves_match_the_operation():
    """For point operations, mapping a ramp through the curve equals running the op on the ramp."""
    ramp = np.arange(256, dtype=np.uint8).reshape(16, 16)
    for op in R.all_ops():
        if op.curve is None or op.id in ("histogram.equalize",):
            continue
        params = op.defaults()
        curve = op.curve(ramp, params)
        if curve is None:
            continue
        if isinstance(curve, dict) and set(curve) == {"B", "G", "R"}:   # gray -> color (pseudo-color)
            expected = np.stack([np.asarray(curve[c]).astype(np.uint8)[ramp] for c in "BGR"], axis=-1)
        else:
            s = next(iter(curve.values())) if isinstance(curve, dict) else curve[1]
            expected = np.asarray(s).astype(np.uint8)[ramp]
        assert np.array_equal(expected, R.run(op, ramp, params).image), op.id


def test_dragging_a_stretch_point_switches_to_manual():
    op = R.get("intensity.stretch")
    img = np.linspace(70, 160, 64 * 64).reshape(64, 64).astype(np.uint8)
    change = op.drag(img, op.defaults(), 1, 200, 240)
    assert change == {"preset": "Manual", "r1": 70, "s1": 0, "r2": 200, "s2": 240}


# ----- Escher Lab ---------------------------------------------------------------------
from ops import escher  # noqa: E402


def test_fill_holes_fills_a_ring_and_works_at_the_corner():
    import cv2
    ring = np.zeros((40, 40), np.uint8)
    cv2.circle(ring, (20, 20), 12, 255, -1)
    cv2.circle(ring, (20, 20), 6, 0, -1)
    filled = escher.fill_holes(ring)
    assert filled[20, 20] == 255 and filled[0, 0] == 0
    corner = np.zeros((20, 20), np.uint8)
    corner[:10, :10] = 255                                   # object touches pixel (0, 0)
    corner[3:6, 3:6] = 0                                     # hole inside it
    assert escher.fill_holes(corner)[4, 4] == 255 and escher.fill_holes(corner)[15, 15] == 0


def test_skeleton_is_thin_inside_the_object_and_terminates_on_full_images():
    img = np.zeros((40, 60), np.uint8)
    img[10:30, 5:55] = 255
    skel = escher.morph_skeleton(img, escher.make_se("Cross", 3))
    assert 0 < np.count_nonzero(skel) < np.count_nonzero(img) / 5
    assert np.all(img[skel > 0] == 255)                      # the skeleton lies inside A
    full = np.full((10, 10), 255, np.uint8)                  # erosion never shrinks it: must still stop
    escher.morph_skeleton(full, escher.make_se("Rect", 3))


def test_component_count_ignores_specks_below_the_minimum_area():
    from core.samples import load_sample
    img = load_sample("holes")                               # 6 shapes, one split by a thin line, + specks
    assert escher.count_objects(img, 8, 50)[1] == 7
    assert escher.count_objects(img, 8, 0)[1] > 7            # without the filter the specks count too
    op = R.get("escher.components")
    info = op.info(img, op.coerce({"connectivity": "8", "min_area": 50}))
    assert info["Objects"] == 7 and "7 objects" in info["_note"]
    assert "already binary" in info["_threshold"] and "T" not in info        # 0/255 input: no threshold


def test_hit_or_miss_finds_the_top_left_corner():
    import cv2
    img = np.zeros((20, 20), np.uint8)
    img[5:15, 5:15] = 255
    hits = cv2.morphologyEx(img, cv2.MORPH_HITMISS, np.array(escher.CORNER, dtype=np.int32))
    assert list(zip(*np.nonzero(hits))) == [(5, 5)]


# ----- Mondrian Lab ---------------------------------------------------------------------
from ops import mondrian  # noqa: E402


def test_adaptive_threshold_handles_uneven_light_where_otsu_fails():
    import cv2
    from core.samples import load_sample
    text = load_sample("text")
    _, otsu = cv2.threshold(text, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = mondrian.adaptive_threshold(text, "Gaussian", 31, 10.0, False)
    corner = (slice(400, None), slice(520, None))             # the dark bottom-right paper
    assert otsu[corner].mean() < 20 and adaptive[corner].mean() > 230


def test_two_level_otsu_separates_three_modes():
    rng = np.random.default_rng(0)
    img = np.clip(rng.choice([50, 128, 200], (80, 80)) + rng.normal(0, 6, (80, 80)), 0, 255).astype(np.uint8)
    t1, t2 = mondrian.two_thresholds(img)
    assert 50 < t1 < 128 < t2 < 200
    assert set(np.unique(mondrian.three_classes(img, t1, t2))) == {0, 128, 255}


def test_watershed_and_hough_count_the_touching_discs():
    from core.samples import load_sample
    discs = load_sample("discs")                              # 5 × 3 discs that touch or overlap
    assert mondrian.watershed_split(discs, 0.7, False)[1] == 15
    assert mondrian.hough_circles(discs, 60, 30, 20, 90)[1] == 15


def test_region_growing_respects_tolerance_and_connectivity():
    img = np.zeros((30, 30), np.uint8)
    img[5:10, 5:10] = 100
    img[10:15, 10:15] = 100                                   # touches the first square only at a corner
    four = mondrian.region_grow(img, (6, 6), 10, 4)
    eight = mondrian.region_grow(img, (6, 6), 10, 8)
    assert np.count_nonzero(four) == 25 and np.count_nonzero(eight) == 50
    assert np.count_nonzero(mondrian.region_grow(img, (6, 6), 100, 4)) == 30 * 30   # τ covers everything


def test_canny_is_binary_and_gradient_kernels_are_right():
    from core.samples import load_sample
    edges = mondrian.detect_edges(load_sample("discs"), "Canny", 50, 150, 2.0)
    assert set(np.unique(edges)) <= {0, 255}
    assert mondrian.edge_kernels("Prewitt")[0].tolist() == [[-1, 0, 1]] * 3
    assert mondrian.edge_kernels("Roberts")[0].shape == (2, 2)


# ----- Matisse Lab ----------------------------------------------------------------------
from ops import color as hsi, matisse  # noqa: E402


def test_hsi_roundtrip_and_known_hues():
    from core.samples import load_sample
    img = load_sample("wheel")
    assert np.array_equal(hsi.hsi_to_bgr(*hsi.bgr_to_hsi(img)), img)
    px = np.array([[[0, 0, 255], [0, 255, 0], [255, 0, 0], [128, 128, 128]]], np.uint8)   # red, green, blue, gray
    h, s, i = hsi.bgr_to_hsi(px)
    assert np.allclose(h[0, :3] * 360, [0, 120, 240], atol=1e-3) and np.allclose(s[0], [1, 1, 1, 0])
    assert i[0, 3] == pytest.approx(128 / 255)


def test_hsi_equalization_keeps_hue():
    import cv2
    from core.samples import load_sample
    img = load_sample("low_contrast")
    out = histogram.equalize(img, channel="I of HSI")
    h0, _, i0 = hsi.bgr_to_hsi(img)
    h1, _, i1 = hsi.bgr_to_hsi(out)
    colorful = hsi.bgr_to_hsi(img)[1] > 0.15
    dh = np.abs(h0 - h1)[colorful]
    assert np.minimum(dh, 1 - dh).mean() < 0.02 and i1.std() > 2 * i0.std()
    assert cv2.cvtColor(out, cv2.COLOR_BGR2GRAY).std() > cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).std()


def test_hue_segmentation_and_red_wraparound():
    img = np.zeros((1, 3, 3), np.uint8)
    img[0] = [(0, 0, 255), (0, 255, 0), (255, 0, 0)]          # red (H=0), green (H=60), blue (H=120)
    green = matisse.hue_segment(img, 35, 85, 60, 40, "Mask")
    assert green.tolist() == [[0, 255, 0]]
    red = matisse.hue_segment(img, 170, 10, 60, 40, "Mask")   # lo > hi wraps around 179 → 0
    assert red.tolist() == [[255, 0, 0]]


def test_color_slicing_keeps_only_colors_near_the_prototype():
    img = np.zeros((1, 2, 3), np.uint8)
    img[0] = [(40, 40, 210), (200, 120, 40)]                  # reddish, bluish (BGR)
    out = matisse.color_slice(img, 200, 60, 60, 80, "Sphere")
    assert tuple(out[0, 0]) == (40, 40, 210) and tuple(out[0, 1]) == (128, 128, 128)


def test_kmeans_gives_k_colors_and_is_repeatable():
    from core.samples import load_sample
    img = load_sample("wheel")
    a, _ = matisse.kmeans_colors(img, 5)
    b, _ = matisse.kmeans_colors(img, 5)
    assert len(np.unique(a.reshape(-1, 3), axis=0)) <= 5 and np.array_equal(a, b)


def test_gray_world_equalizes_channel_means():
    rng = np.random.default_rng(1)
    img = np.clip(rng.normal((60, 110, 180), 20, (40, 40, 3)), 0, 255).astype(np.uint8)   # strong warm cast
    means = matisse.gray_world(img).reshape(-1, 3).mean(0)
    assert means.max() - means.min() < 2


def test_skin_detection_finds_the_skin_swatch():
    from core.samples import load_sample
    wheel = load_sample("wheel")                              # patch (120, 160, 225) BGR: Cr 164, Cb 97
    mask = matisse.skin_mask(wheel, 133, 173, 77, 127, "Mask")
    assert mask[252:316, 446:488].mean() > 200 and mask[66:134, 446:488].mean() < 10   # skin yes, red no



# ----- Botticelli Atelier ---------------------------------------------------------------
from ops import botticelli  # noqa: E402


def test_pencil_sketch_steps_and_division():
    from core.samples import load_sample
    img = load_sample("tiling")
    sketch = botticelli.pencil_sketch(img, 21, False)
    assert sketch.ndim == 2 and sketch.mean() > 200                   # mostly white paper
    steps = botticelli.pencil_sketch(img, 21, True)
    assert steps.shape[:2] == (480, 640) and steps.ndim == 3          # 2×2 half-size tiles


def test_emboss_kernels_turn_with_the_light():
    assert botticelli.emboss_kernel("Top-left").tolist() == [[-2, -1, 0], [-1, 0, 1], [0, 1, 2]]
    assert botticelli.emboss_kernel("Top").tolist() == [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]
    assert botticelli.emboss_kernel("Right").tolist() == np.rot90(botticelli.emboss_kernel("Top"), -1).tolist()
    flat = np.full((10, 10), 90, np.uint8)
    assert np.all(botticelli.emboss(flat, "Top", 1.0) == 128)         # no edges: mid-gray


def test_pop_art_and_cartoon_shapes():
    from core.samples import load_sample
    img = load_sample("low_contrast")
    assert botticelli.pop_art(img, 2).shape == (480, 640, 3)
    toon = botticelli.cartoon(img, 4, 9, 2.0)
    assert toon.shape == img.shape and len(np.unique(toon.reshape(-1, 3), axis=0)) <= 5   # 4 colors + black



def test_saturation_brightness_known_values():
    import cv2
    from core.samples import load_sample
    img = load_sample("low_contrast")
    assert np.array_equal(matisse.adjust_sv(img, 1.0, 1.0), img)                 # a = b = 1: unchanged
    hsv0 = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2HSV)
    darker = matisse.adjust_sv(img, 1.0, 0.6)
    assert np.all(darker.astype(int) <= img.astype(int)) and darker.mean() < 0.65 * img.mean()   # b < 1 darkens
    vivid = matisse.adjust_sv(img, 1.8, 1.0)
    hsv1 = cv2.cvtColor(vivid.astype(np.float32) / 255, cv2.COLOR_BGR2HSV)
    assert hsv1[..., 1].mean() > 1.5 * hsv0[..., 1].mean()                     # a > 1: more saturated
    colorful = hsv0[..., 1] > 0.15
    dh = np.abs(hsv1[..., 0] - hsv0[..., 0])[colorful]
    assert np.minimum(dh, 360 - dh).mean() < 2                                 # hue (degrees) unchanged



# ----- Mac test (Miray, 25 Nov) ------------------------------------------------------------------
def test_hough_finds_the_tiling_lines_with_the_defaults():
    from core.samples import load_sample
    import cv2
    op = R.get("mondrian.hough")
    gray = cv2.cvtColor(load_sample("tiling"), cv2.COLOR_BGR2GRAY)
    res = R.run(op, gray, op.defaults())
    n = res.info["Lines found"]
    assert n >= 10 and res.info["_note"] == f"{n} lines"
    assert not np.array_equal(res.image, cv2.cvtColor(gray // 2, cv2.COLOR_GRAY2BGR))   # lines were drawn
    none = R.run(op, np.full((60, 60), 128, np.uint8), op.defaults())
    assert "0 lines — try lower line votes" in none.info["_note"]


def test_slicing_binary_mode_uses_the_slide_background_of_50():
    op = R.get("lab.slicing")
    ramp = np.tile(np.arange(256, dtype=np.uint8), (4, 1))
    out = R.run(op, ramp, op.defaults()).image                     # A = 100, B = 180
    assert out[0, 99] == 50 and out[0, 100] == 255 and out[0, 180] == 255 and out[0, 181] == 50
    kept = R.run(op, ramp, {**op.defaults(), "mode": "Retain background"}).image
    assert kept[0, 99] == 99 and kept[0, 140] == 255
    info = op.info(ramp, op.coerce(None))
    assert info["_range"] == (100, 180) and info["In range"] == f"{100 * 81 / 256:.1f} %"


def test_region_growing_uses_the_lab_color_difference_on_color_images():
    from core.samples import load_sample
    import cv2
    img = load_sample("low_contrast")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    seed = (500, 300)                                              # inside the red triangle
    color_share = np.count_nonzero(mondrian.region_grow(img, seed, 12, 8)) / gray.size
    gray_share = np.count_nonzero(mondrian.region_grow(gray, seed, 20, 8)) / gray.size
    assert 0.05 < color_share < 0.10                               # the triangle only
    assert gray_share > 0.5                                        # by gray level it leaks into the background
    info = R.get("mondrian.region").info(img, {**R.get("mondrian.region").defaults(), "seed_x": 500, "seed_y": 300})
    assert "ΔE" in info["Similarity"] and "(B, G, R)" in info["Seed"]


def test_top_hat_default_is_visible_and_raw_mode_says_how_to_see_it():
    from core.samples import load_sample
    import cv2
    op = R.get("escher.gradient")
    gray = cv2.cvtColor(load_sample("low_contrast"), cv2.COLOR_BGR2GRAY)
    params = op.defaults()
    assert params["kind"] == "Top-hat" and params["hat_size"] == 41 and params["shape"] == "Rect"
    out = R.run(op, gray, params).image
    assert out.max() == 255                                        # stretched for display
    raw = R.run(op, gray, {**params, "display": "Raw values"})
    assert raw.image.max() < 64 and "try 'Stretch min–max'" in raw.info["_note"]
    eq = R.run(op, gray, {**params, "display": "Equalize histogram"}).image
    assert eq.max() > 200


def test_binarize_thresholds_gray_input_with_the_chosen_method():
    from core.samples import load_sample
    import cv2
    from core.utils import ensure_gray
    gray = ensure_gray(load_sample("discs"))[0]
    otsu, t = escher.binarize(gray, "Otsu", 128, False)
    assert set(np.unique(otsu)) <= {0, 255} and t == cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU)[0]
    manual, t2 = escher.binarize(gray, "Manual (fixed T)", 200, True)
    assert t2 == 200 and np.array_equal(manual, np.where(gray > 200, 0, 255))
    binary = np.where(gray > 100, 255, 0).astype(np.uint8)
    passed, t3 = escher.binarize(binary, "Otsu", 128, False)
    assert t3 is None and np.array_equal(passed, binary)                     # 0/255 input: no threshold
    op = R.get("escher.components")
    res = R.run(op, gray, op.defaults())
    assert res.info["Objects"] > 1 and res.info["T"] == pytest.approx(t, abs=0.1)
