"""The chosen design so far: spiral CRT background, chip-edge band (rounded, continuous corners),
opaque joker face, faded rainbow card backs.

  python mat.py          -> mat/preview.png (1600 px, safe-zone guide) + mat/corner.png + mat/centre.png (1:1 crops)
  python mat.py final    -> mat/poker-mat_162x91cm_150dpi.png (no guides)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import variants as V
import borders as B
import borders2 as B2
from betline import Layer, grid_box

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
OUT = HERE / "out" / "mat"
W, H, G = V.W, V.H, V.UI["grid"]
P = B2.P

CONFIG = {
    # pattern on the 1-drawn-px grid (scale 1) so the edge lines can be 3 drawn px (3 mm); still 2.0 cm deep
    "band": {"depth": 20, "radius": 26, "scale": 1, "period": 26, "insert": 12, "rail_w": 3,
             "base": "blue", "insert_color": "paper", "rail": "panel", "shadow": "ink", "shadow_drop": 3},
    "centre": "ghost_rainbow",
}


def rounded_band(L, depth, radius, period, pattern, k=2, shadow=None, drop=3):
    """band of `depth*k` drawn px just inside the betting box, with rounded outer corners of `radius` drawn px.
    s runs continuously along the centre line (corners included) and is stretched so a whole number of
    pattern periods fits around the loop -> no seam or collision at the corners."""
    x0, y0, x1, y1 = grid_box()
    t, R = depth * k, radius
    hh, ww = L.im.size[1], L.im.size[0]
    ys, xs = np.mgrid[0:hh, 0:ww].astype(np.float32)
    cx0, cy0, cx1, cy1 = x0 + R, y0 + R, x1 - R, y1 - R
    qx, qy = np.clip(xs + .5, cx0, cx1), np.clip(ys + .5, cy0, cy1)
    vx, vy = xs + .5 - qx, ys + .5 - qy
    straight = (vx == 0) | (vy == 0)
    # depth from the outer edge
    dist_out = np.where(straight,
                        np.minimum.reduce([xs + .5 - x0, x1 - (xs + .5), ys + .5 - y0, y1 - (ys + .5)]),
                        R - np.hypot(vx, vy))
    inb = (dist_out >= 0) & (dist_out < t)

    # pattern phase per straight edge: each edge holds a whole number of periods, centred; corners get none.
    P_ = period * k
    Lx, Ly = cx1 - cx0, cy1 - cy0
    phase = np.full(xs.shape, -1.0, np.float32)          # -1 = no pattern (curved corners)
    horiz = ((vy != 0) & (vx == 0))
    vert = ((vx != 0) & (vy == 0))
    for mask, pos, length in ((horiz, qx - cx0, Lx), (vert, qy - cy0, Ly)):
        n = max(1, round(length / P_))
        per = length / n
        phase = np.where(mask, ((pos % per) / per).astype(np.float32), phase)

    idx, pal = pattern(phase, (dist_out // k).astype(np.int64), depth)
    rgba = np.zeros((hh, ww, 4), np.uint8)
    for j, col in enumerate(pal, start=1):
        rgba[inb & (idx == j)] = col
    if shadow:
        sh = np.zeros_like(rgba)
        m = rgba[..., 3] > 0
        sh[drop:][m[:-drop]] = shadow
        L.im.alpha_composite(Image.fromarray(sh))
    L.im.alpha_composite(Image.fromarray(rgba))


def chip_edge(cfg):
    w = cfg["insert"] / cfg["period"]                    # insert width as a share of one period, centred

    def pat(ph, d, t):
        idx = np.ones(d.shape, np.int64)
        ins = (ph >= 0) & (np.abs(ph - 0.5) < w / 2)
        idx = np.where(ins & (d >= 2) & (d <= t - 3), 2, idx)
        rw = cfg.get("rail_w", 1)
        idx = np.where((d < rw) | (d >= t - rw), 3, idx)
        return idx, [P[cfg["base"]], P[cfg["insert_color"]], P[cfg["rail"]]]
    return pat


def render():
    cv = V.background("spiral")
    L = Layer()
    b = CONFIG["band"]
    rounded_band(L, b["depth"], b["radius"], b["period"], chip_edge(b), k=b["scale"],
                 shadow=P[b["shadow"]], drop=b["shadow_drop"])
    L.paste(cv)
    y = B2.face(cv)
    centre = dict((n, fn) for n, fn, _ in B.CENTRES)[CONFIG["centre"]]
    cv.alpha_composite(B.shift_cards_to(centre, y))
    return cv.convert("RGB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    img = render()
    if sys.argv[1:] == ["final"]:
        img.save(OUT / "poker-mat_162x91cm_150dpi.png", dpi=(150, 150))
        print("wrote final", img.size)
        return
    prev = img.resize((1600, round(H * 1600 / W)), Image.LANCZOS)
    dr, k = ImageDraw.Draw(prev), 1600 / W
    for inset, col in ((V.BLEED, (255, 255, 255)), (V.SAFE, (60, 255, 140))):
        dr.rectangle([inset * k, inset * k, (W - inset) * k, (H - inset) * k], outline=col, width=1)
    prev.save(OUT / "preview.png")
    x0, y0 = grid_box()[0] * G, grid_box()[1] * G
    img.crop((x0 - 200, y0 - 200, x0 + 1000, y0 + 700)).save(OUT / "corner.png")
    img.crop((W // 2 - 1400, H // 2 - 1100, W // 2 + 1400, H // 2 + 900)).resize((1400, 1000), Image.NEAREST).save(OUT / "centre.png")
    print("wrote preview, corner, centre")


if __name__ == "__main__":
    main()
