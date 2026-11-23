"""Noise lab (Caravaggio Lab, Ch.3): add Gaussian or salt-and-pepper noise to test filters.

The noise uses a fixed seed, so the preview doesn't flicker while a slider
moves and the same noise can be reproduced; change the seed for new noise.
"""

from __future__ import annotations

import numpy as np

from core.registry import Operation, Param, register

KINDS = ("Gaussian", "Salt & pepper")


def add_noise(img: np.ndarray, kind: str = KINDS[0], sigma: float = 20.0, density: float = 5.0,
              seed: int = 4360) -> np.ndarray:
    rng = np.random.default_rng(seed)
    if kind == KINDS[0]:
        noisy = img.astype(np.float64) + rng.normal(0.0, sigma, img.shape)
        return np.clip(np.round(noisy), 0, 255).astype(np.uint8)
    out = img.copy()
    u = rng.random(img.shape[:2])                 # one draw per pixel: all channels get the same speck
    out[u < density / 200] = 0                    # half of the density: pepper
    out[u > 1 - density / 200] = 255              # the other half: salt
    return out


def _code(p: dict) -> str:
    code = f"rng = np.random.default_rng({p['seed']})\n"
    if p["kind"] == KINDS[0]:
        return code + (f"noisy = img.astype(np.float64) + rng.normal(0.0, {p['sigma']}, img.shape)\n"
                       "result = np.clip(np.round(noisy), 0, 255).astype(np.uint8)")
    d = p["density"] / 200
    return code + ("result = img.copy()\n"
                   "u = rng.random(img.shape[:2])\n"
                   f"result[u < {d}] = 0       # pepper\n"
                   f"result[u > 1 - {d}] = 255  # salt")


register(Operation(
    id="lab.noise", name="Add Noise", section="caravaggio", chapter="Ch.3 · Noise and smoothing",
    formula=r"$g = f + \eta,\qquad \eta \sim \mathcal{N}(0,\sigma^2)\ \ \mathrm{or\ salt\ and\ pepper}$",
    summary="Adds noise so filters can be compared. Gaussian noise disturbs every pixel a little (mean and "
            "Gaussian filters handle it); salt-and-pepper sets a few pixels to 0 or 255 (the median filter removes "
            "it best). The status bar shows PSNR against the Original. Try Tools → Filter Shoot-out.",
    params=(Param("kind", "Noise", "choice", KINDS[0], choices=KINDS, tooltip="Type of noise"),
            Param("sigma", "σ (Gaussian)", "float", 20.0, 0.0, 100.0, 1.0, widget="slider",
                  active_when=("kind", (KINDS[0],)), tooltip="Standard deviation of the Gaussian noise"),
            Param("density", "Density % (salt & pepper)", "float", 5.0, 0.0, 50.0, 0.5, widget="slider",
                  active_when=("kind", (KINDS[1],)), tooltip="Percentage of pixels turned black or white"),
            Param("seed", "Seed", "int", 4360, 0, 9999, 1, tooltip="Same seed = same noise; change it for new noise")),
    fn=add_noise, code=_code,
    tooltip="Add Gaussian or salt-and-pepper noise",
))

