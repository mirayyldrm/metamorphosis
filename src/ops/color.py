"""HSI color space written by hand from the Ch.6 slide formulas (OpenCV has no HSI conversion).

Pure helpers, no operations are registered here. H is returned in [0, 1)
(fraction of 360°), S and I in [0, 1].
"""

from __future__ import annotations

import numpy as np


def bgr_to_hsi(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """θ = arccos(½[(R−G)+(R−B)] / √((R−G)² + (R−B)(G−B))); H = θ if B ≤ G else 360° − θ;
    S = 1 − 3·min(R,G,B)/(R+G+B); I = (R+G+B)/3."""
    b, g, r = (img[..., i].astype(np.float64) / 255.0 for i in range(3))
    num = 0.5 * ((r - g) + (r - b))
    den = np.sqrt((r - g) ** 2 + (r - b) * (g - b)) + 1e-12
    theta = np.arccos(np.clip(num / den, -1.0, 1.0))
    h = np.where(b <= g, theta, 2 * np.pi - theta) / (2 * np.pi)
    total = r + g + b
    s = np.where(total > 0, 1 - 3 * np.minimum(np.minimum(r, g), b) / np.maximum(total, 1e-12), 0.0)
    i = total / 3
    return h, s, i


def hsi_to_bgr(h: np.ndarray, s: np.ndarray, i: np.ndarray) -> np.ndarray:
    """Inverse by 120° sectors (RG, GB, BR), as on the slide."""
    hd = (h * 360.0) % 360.0
    r, g, b = np.zeros_like(hd), np.zeros_like(hd), np.zeros_like(hd)

    def sector(hh):  # I·[1 + S·cos H / cos(60° − H)] for the sector's leading color
        return i * (1 + s * np.cos(np.radians(hh)) / np.cos(np.radians(60.0 - hh)))

    rg = hd < 120
    b[rg] = (i * (1 - s))[rg]
    r[rg] = sector(hd)[rg]
    g[rg] = 3 * i[rg] - (r[rg] + b[rg])
    gb = (hd >= 120) & (hd < 240)
    h2 = hd - 120
    r[gb] = (i * (1 - s))[gb]
    g[gb] = sector(h2)[gb]
    b[gb] = 3 * i[gb] - (r[gb] + g[gb])
    br = hd >= 240
    h3 = hd - 240
    g[br] = (i * (1 - s))[br]
    b[br] = sector(h3)[br]
    r[br] = 3 * i[br] - (g[br] + b[br])
    out = np.stack([b, g, r], axis=-1) * 255.0
    return np.clip(np.round(out), 0, 255).astype(np.uint8)
