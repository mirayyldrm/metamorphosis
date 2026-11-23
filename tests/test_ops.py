"""Known-value tests for the operations implemented so far."""

from __future__ import annotations

import numpy as np
import pytest

from ops import basics, intensity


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
