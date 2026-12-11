"""Player side (outside the blue pipe) in the game's dark UI slate, as in the shop / run-info screens.

  python rail.py           -> rail/<variant>.png previews (from seats 1-2-3), rail/compare.png, rail/closeups.png
  python rail.py panels    -> one variant

Colours are sampled from the game's shop screen: a near-black slate ground, lighter raised boxes with a
darker lip underneath, darker inset wells (like the Hands / Discards counters), the red frame line and
dark price-tag tabs.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import mat3 as M

OUT = Path(__file__).resolve().parent.parent / "out" / "rail"
W, H, G = M.W, M.H, M.G

GROUND = (30, 41, 44)       # the screen's dark slate behind every panel
BOX = (54, 70, 74)          # raised box
LIP = (19, 26, 28)          # darker lip under each box (the game's bevel)
WELL = (24, 33, 36)         # inset well, like the Hands / Discards counters
RED = (228, 74, 83)         # the shop's frame line
TAG = (40, 50, 53)          # price-tag tab

SWIRL = {                   # background green -> slate (bold swirl, variant 17), darkest to lightest
    (50, 101, 80): (40, 52, 57),
    (57, 121, 94): (48, 62, 68),
    (64, 140, 109): (57, 74, 81),
    (72, 160, 124): (67, 88, 96),
    (79, 179, 138): (80, 104, 114),
    (86, 199, 153): (95, 124, 136),
}
DIVIDER = (88, 106, 110)    # seat divider line: a lighter slate, with a dark groove beside it

DARK_BLUE = M.M2.rgba(M.CONFIG["pipe"]["color"])[:3]   # the pipe's own blue
NAVY = {                    # the same six steps, tinted toward navy
    (50, 101, 80): (30, 44, 66), (57, 121, 94): (34, 50, 74), (64, 140, 109): (38, 56, 82),
    (72, 160, 124): (43, 62, 90), (79, 179, 138): (48, 68, 98), (86, 199, 153): (53, 75, 106),
}

VARIANTS = {
    "slit":   {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
               "div_long": 1450, "crease": True, "slit_border": True, "border_w": 3},
    # blue border back, on the slit rail (round 2)
    "b1 pipe":      {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
                     "div_long": 1450, "crease": True},
    "b2 thin pipe": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
                     "div_long": 1450, "crease": True, "pipe": {"thick": 8}},
    "b3 inlay":     {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
                     "div_long": 1450, "crease": True, "slit_border": True, "border_w": 6, "inlay": (0, 156, 253)},
    "b4 inlay thin": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
                     "div_long": 1450, "crease": True, "slit_border": True, "border_w": 4, "inlay": (0, 156, 253)},
    "b5 deep pipe": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
                     "div_long": 1450, "crease": True, "pipe": {"color": (0, 112, 196)}},
    "b6 pipe+groove": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
                     "div_long": 1450, "crease": True, "pipe": {"thick": 10}, "groove": True},
    "c1 flush":     {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 0}},
    "c2 even gap":  {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 2}},
    "c3 fine":      {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 2}, "grid": 3},
    "c4 fine flush": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 0}, "grid": 3},
    "c5 slim fine": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 4, "gap": 1.5}, "grid": 3},
    "c6 pipe only": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "groove": False}, "grid": 3},
    "d1 groove+blue": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 0, "outline": False}, "grid": 3},
    "d2 chunky":    {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 0, "outline": False}},
    "d3 smooth":    {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 6, "gap": 0, "outline": False}, "grid": 1},
    "d4 slim":      {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "post_pipe": {"w": 4, "gap": 0, "outline": False}, "grid": 3},
    "e1 deep shadow": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06)}},
    "e2 trench":    {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "trench": [(1, (27, 36, 39)), (1, (13, 18, 20))]}},
    "e3 tube":      {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "highlight": True, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06)}},
    "e4 trench+tube": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "trench": [(1, (27, 36, 39)), (1, (13, 18, 20))], "highlight": True, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06)}},
    "f1 5 tones":   {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06),
                     "trench": [(0.5, (36, 47, 51)), (0.5, (25, 33, 36)), (1, (14, 19, 21))],
                     "tones": [(0.5, 1.45), (1, 1.18), (2, 1.0), (1.5, 0.82), (1, 0.65)]}},
    "f2 6 tones":   {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06),
                     "trench": [(0.5, (40, 52, 56)), (0.5, (31, 41, 44)), (0.75, (22, 29, 32)), (0.75, (12, 16, 18))],
                     "tones": [(0.5, 1.55), (0.75, 1.28), (1.25, 1.08), (1.5, 0.95), (1, 0.8), (1, 0.62)]}},
    "f3 6 tones+lip": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 1, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06),
                     "trench": [(0.5, (40, 52, 56)), (0.5, (31, 41, 44)), (0.75, (22, 29, 32)), (0.75, (12, 16, 18))],
                     "tones": [(0.5, 1.55), (0.75, 1.28), (1.25, 1.08), (1.5, 0.95), (1, 0.8), (1, 0.62)],
                     "under": [(0.5, (14, 30, 26)), (0.5, (24, 52, 43))]}},
    "g1 grid3":     {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 3, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (40, 52, 56)), (0.5, (31, 41, 44)), (0.75, (22, 29, 32)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.55), (0.75, 1.28), (1.25, 1.08), (1.5, 0.95), (1, 0.8), (1, 0.62)]}},
    "g2 grid3 dither": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 3, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (40, 52, 56)), (0.5, (31, 41, 44)), (0.75, (22, 29, 32)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.55), (0.75, 1.28), (1.25, 1.08), (1.5, 0.95), (1, 0.8), (1, 0.62)], "dither": True}},
    "g3 grid2 dither": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 2, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (50, 64, 69)), (0.5, (36, 47, 51)), (0.75, (24, 32, 35)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.65), (0.75, 1.35), (1.25, 1.08), (1.5, 0.92), (1, 0.74), (1, 0.55)], "dither": True}},
    "g4 grid3 rough": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 3, "post_pipe": {"w": 6, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (50, 64, 69)), (0.5, (36, 47, 51)), (0.75, (24, 32, 35)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.65), (0.75, 1.35), (1.25, 1.08), (1.5, 0.92), (1, 0.74), (1, 0.55)], "dither": True}},
    "g5 thicker": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 3, "post_pipe": {"w": 7, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (50, 64, 69)), (0.5, (36, 47, 51)), (0.75, (24, 32, 35)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.65), (0.75, 1.35), (1.75, 1.08), (2, 0.92), (1, 0.74), (1, 0.55)], "dither": True}},
    "g6 6px dither": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 6, "post_pipe": {"w": 7, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (50, 64, 69)), (0.5, (36, 47, 51)), (0.75, (24, 32, 35)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.65), (0.75, 1.35), (1.75, 1.08), (2, 0.92), (1, 0.74), (1, 0.55)], "dither": True}},
    "g7 6px plain": {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True, "div_long": 1450, "crease": True, "grid": 6, "post_pipe": {"w": 7, "gap": 0, "outline": False, "inset": (0.62, 0.5, 0.4, 0.3, 0.21, 0.13, 0.06), "trench": [(0.5, (50, 64, 69)), (0.5, (36, 47, 51)), (0.75, (24, 32, 35)), (0.75, (12, 16, 18))], "tones": [(0.5, 1.65), (0.75, 1.35), (1.75, 1.08), (2, 0.92), (1, 0.74), (1, 0.55)]}},
    "seam":   {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
               "div_long": 1450, "crease": True},
    "blue":   {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
               "divider": DARK_BLUE, "long_spread": 2900},
    "navy":   {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True,
               "divider": DARK_BLUE, "tones": NAVY},
    "swirl":  {"panels": False, "frame": False, "tags": False, "well": False, "swirl": True, "dividers": True},
    "rail":   {"panels": False, "frame": False, "tags": False, "well": False},
    "panels": {"panels": True,  "frame": False, "tags": False, "well": True},
    "shop":   {"panels": True,  "frame": True,  "tags": True,  "well": True},
    "frame":  {"panels": False, "frame": True,  "tags": False, "well": False},
}
# deeper end rails: the play area's short ends pulled in by n cm each, so seats 4-5 / 9-10 get more room
for _n in (2, 4, 8, 12):
    VARIANTS[f"ends+{_n}"] = dict(VARIANTS["g5 thicker"], end_extra_cm=_n)
# ends+2 with every seat's card pair + chip centred in its zone (trim to pipe, crease to crease), canvas px
VARIANTS["ends+2 centred"] = dict(VARIANTS["ends+2"], seat_nudge={
    1: (-78, 24), 2: (48, 24), 3: (192, 30), 4: (-78, -48), 5: (-108, 156),
    6: (78, -36), 7: (-54, -30), 8: (-180, -30), 9: (72, 36), 10: (102, -144)})
# as "ends+2 centred" but only the vertical (y) shifts kept: seats keep their original left-right positions
# (re-measured for the 71 x 99 poker-ratio cards at seat_joker_px 5.4)
VARIANTS["ends+2 vcentred"] = dict(VARIANTS["ends+2"], seat_nudge={
    1: (0, 18), 2: (0, 24), 3: (0, 24), 4: (0, -78), 5: (0, 204),
    6: (0, -30), 7: (0, -24), 8: (0, -24), 9: (0, 66), 10: (0, -192)})


def _deeper(slate, trench, w):
    """ends+2 vcentred with a darker slate rail (x slate), a deeper trench (widths x trench, shades darker in
    step) and a wider blue pipe (w units on the 3 px grid; the extra width goes to the flat body tones)."""
    base = VARIANTS["ends+2 vcentred"]
    pp = dict(base["post_pipe"])
    dk = 1 - (trench - 1) * 0.3
    pp["trench"] = [(t * trench, tuple(round(c * dk) for c in col)) for t, col in pp["trench"]]
    extra = w - pp["w"]
    pp["tones"] = [(t + (extra * 0.5 if i in (2, 3) else 0), k) for i, (t, k) in enumerate(pp["tones"])]
    pp["w"] = w
    tones = {src: tuple(round(c * slate) for c in dst) for src, dst in SWIRL.items()}
    return dict(base, post_pipe=pp, tones=tones)


VARIANTS["deep1"] = _deeper(0.95, 1.33, 8)
VARIANTS["deep2"] = _deeper(0.92, 1.67, 9)
VARIANTS["deep3"] = _deeper(0.88, 2.0, 10)
# deep1 with a lit rim on the trench's outer (player) edge, three strengths
# (the groove crease outside the trench is the trench's rim: brighten only that line, not the seat dividers)
# groove_lip = (lit side, valley): brighter lit side, darker valley
for _k, _gl in {"lip1": ((108, 128, 133), (14, 19, 21)), "lip2": ((130, 151, 156), (10, 14, 15)),
                "lip3": ((158, 178, 183), (6, 9, 10))}.items():
    VARIANTS[f"deep1 {_k}"] = dict(VARIANTS["deep1"], post_pipe=dict(VARIANTS["deep1"]["post_pipe"], groove_lip=_gl))
# lip2 with a thicker groove crease, so it reads as a pressed edge
for _gk in (1.5, 2, 3):
    for _l in ("lip1", "lip2"):
        VARIANTS[f"{_l} x{_gk}"] = dict(VARIANTS[f"deep1 {_l}"],
                                        post_pipe=dict(VARIANTS[f"deep1 {_l}"]["post_pipe"], groove_w=_gk))
# deep1 lip1 with thicker seat dividers / corner lines, shaded like the trench crease (lip1 colours)
for _dk in (1.2, 1.5, 2, 3):
    VARIANTS[f"div x{_dk}"] = dict(VARIANTS["deep1 lip1"], div_w=_dk,
                                   div_lip=VARIANTS["deep1 lip1"]["post_pipe"]["groove_lip"])

# the chosen design (2026-12-02, evening): "g5 thicker" + ends pulled in 2 cm, seats centred vertically, deeper
# trench + 8-unit pipe (deep1), lit trench crease (lip1), dividers x1.2, and the slate rail lifted 10% from deep1
# (x1.045 of SWIRL) so the swirl survives rubber's darkening
VARIANTS["final"] = dict(VARIANTS["div x1.2"],
                         tones={src: tuple(round(c * 1.045) for c in dst) for src, dst in SWIRL.items()})
OPT = dict(VARIANTS["panels"])


# ---------------------------------------------------------------- the rail: everything outside the pipe
def pipe_box():
    """the pipe's centre line in drawn px (as layer_pipe) and its corner radius."""
    gx0, gy0, gx1, gy1 = M.M2.grid_box()
    inset = M.M2.BAND["depth"] * M.M2.BAND["scale"] / 2
    return (gx0 + inset, gy0 + inset, gx1 - inset, gy1 - inset), M.CONFIG["pipe"]["corner"]


_orig_bg = M.layer_background


def layer_background():
    bg = _orig_bg()
    w, h = math.ceil(W / G), math.ceil(H / G)
    (x0, y0, x1, y1), rc = pipe_box()
    m = Image.new("L", (w, h), 255)
    ImageDraw.Draw(m).rounded_rectangle([x0, y0, x1, y1], rc, fill=0)       # the pipe covers the seam
    if OPT.get("swirl"):                                # same swirl, its 6 greens swapped for slate tones
        a = np.array(bg.convert("RGB"))
        out = np.empty_like(a)
        out[:] = GROUND
        for src, dst in OPT.get("tones", SWIRL).items():
            out[(a == src).all(-1)] = dst
        if OPT.get("rail_alpha", 1) < 1:                # see-through: the green swirl shows under the tint
            al = OPT["rail_alpha"]
            out = (a.astype(np.float32) * (1 - al) + out.astype(np.float32) * al).astype(np.uint8)
        if OPT.get("fade"):                             # felt green fading out into the dark rail
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
            cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - rc, (y1 - y0) / 2 - rc
            qx, qy = np.maximum(np.abs(xx - cx) - hx, 0), np.maximum(np.abs(yy - cy) - hy, 0)
            dist = np.hypot(qx, qy) - rc                    # drawn px outside the border
            t = np.clip(dist / OPT.get("fade_len", 150), 0, 1) ** OPT.get("fade_pow", 0.6)
            steps = OPT.get("fade_steps", 12)               # banded, like the game's flat shading
            t = np.ceil(t * steps) / steps
            t = np.asarray(Image.fromarray((t * 255).astype(np.uint8)).resize((w * G, h * G), Image.NEAREST)
                           .crop((0, 0, W, H)), np.float32)[..., None] / 255
            dark = out.astype(np.float32) * OPT.get("fade_dark", 0.6)
            out = (a.astype(np.float32) * (1 - t) + dark * t).astype(np.uint8)
        full = Image.fromarray(out).convert("RGBA")
        mk = m.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H))
        bg.paste(full, (0, 0), mk)
        return bg
    rail = Image.new("RGBA", (w, h), GROUND + (255,))
    rail.putalpha(m)
    bg.alpha_composite(rail.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H)))
    return bg


# ---------------------------------------------------------------- seat boxes
def seat_boxes():
    """each seat's footprint (joker card + chip), found by drawing the seats once on scratch layers."""
    scratch = {s: Image.new("RGBA", (W, H), (0, 0, 0, 0)) for s in ("top", "bottom", "left", "right")}
    M.layer_seats_jokers(scratch)
    out = []
    for n, sx, sy, side in M.seats_bulged():
        r = 1050
        box = (max(0, int(sx - r)), max(0, int(sy - r)), min(W, int(sx + r)), min(H, int(sy + r)))
        bb = scratch[side].crop(box).getbbox()
        out.append((n, side, (bb[0] + box[0], bb[1] + box[1], bb[2] + box[0], bb[3] + box[1])))
    return out


def panel(along, across, n, chip_at):
    """one seat's box drawn upright (reader at the bottom), on the 6 px grid."""
    gw, gh = round(along / G), round(across / G)
    lip = 3
    im = Image.new("RGBA", (gw, gh + lip), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, lip, gw - 1, gh + lip - 1], 8, fill=LIP + (255,))
    d.rounded_rectangle([0, 0, gw - 1, gh - 1], 8, fill=BOX + (255,))
    if OPT["well"]:                                    # dark inset well the chip sits in
        cx = chip_at / G
        r = 46
        d.rounded_rectangle([cx - r, gh / 2 - r, cx + r, gh / 2 + r], 8, fill=WELL + (255,))
        d.line([cx - r + 6, gh / 2 - r, cx + r - 6, gh / 2 - r], fill=LIP + (255,), width=2)   # top inner shade
    return im.resize((im.width * G, im.height * G), Image.NEAREST)


def tag(n):
    """price-tag style tab on the table side of the box: 'P1' in gold on a dark tab."""
    txt = M.text_fx(f"P{n}", "bottom", 90)
    a = np.array(txt)
    face = (a[..., :3] == M.M2.rgba("paper")[:3]).all(-1) & (a[..., 3] > 0)
    a[face, :3] = (253, 182, 54)
    txt = Image.fromarray(a)
    gw, gh = round((txt.width + 120) / G), round((txt.height + 40) / G)
    im = Image.new("RGBA", (gw, gh + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 2, gw - 1, gh + 1], 5, fill=LIP + (255,))
    d.rounded_rectangle([0, 0, gw - 1, gh - 1], 5, fill=TAG + (255,))
    im = im.resize((im.width * G, im.height * G), Image.NEAREST)
    im.alpha_composite(txt, ((im.width - txt.width) // 2, (im.height - 2 * G - txt.height) // 2))
    return im


ROT = {"bottom": None, "top": Image.Transpose.ROTATE_180,
       "left": Image.Transpose.ROTATE_270, "right": Image.Transpose.ROTATE_90}
INWARD = {"bottom": (0, -1), "top": (0, 1), "left": (1, 0), "right": (-1, 0)}


def draw_panels(cv):
    pad = 70
    for n, side, (x0, y0, x1, y1) in seat_boxes():
        x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        along, across = (x1 - x0, y1 - y0) if side in ("top", "bottom") else (y1 - y0, x1 - x0)
        # chip position along the box, in the reader's frame (left -> right as they sit)
        _, sx, sy, _ = [s for s in M.seats_bulged() if s[0] == n][0]
        tx, ty = M.M2.TANGENT[side]
        chip_c = ((sx / G + tx * M.CONFIG["seat_chip_off"]) * G - cx) * tx + ((sy / G + ty * M.CONFIG["seat_chip_off"]) * G - cy) * ty
        im = panel(along, across, n, along / 2 + chip_c)
        if ROT[side] is not None:
            im = im.transpose(ROT[side])
        M.V.put(cv, im, cx, cy)
        if OPT["tags"]:
            t = tag(n)
            if ROT[side] is not None:
                t = t.transpose(ROT[side])
            ix, iy = INWARD[side]
            off = across / 2 + (t.height if side in ("top", "bottom") else t.width) / 2 - 2 * G
            M.V.put(cv, t, cx + ix * off, cy + iy * off)


_orig_baked = M.build_baked


def frame(cv):
    """the shop's red frame line, flat (not bulged), just inside the trim."""
    w, h = math.ceil(W / G), math.ceil(H / G)
    k = (M.V.BLEED + 30) / G
    f = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(f).rounded_rectangle([k, k, w - 1 - k, h - 1 - k], 14, outline=RED + (255,), width=2)
    cv.alpha_composite(f.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H)))


def edge_out():
    """how far the dividers start outside the border's centre line (drawn px)."""
    if OPT.get("slit_border"):
        return OPT["border_w"] / 2 if OPT.get("inlay") else 0
    if OPT.get("post_pipe"):
        pp = OPT["post_pipe"]
        return pp["w"] / 2 + (1 if pp.get("outline", True) else 0) + sum(t for t, _ in pp.get("trench", [])) + \
            ((pp.get("gap", 0) + 3 * pp.get("groove_w", 1)) if pp.get("groove", True) else 0)
    if OPT.get("groove"):
        return M.CONFIG["pipe"]["thick"] / 2 + 3
    return M.CONFIG["pipe"]["thick"] / 2 + 1


def slit_border(bg):
    """the play-area edge as the same pressed crease as the dividers, instead of the blue pipe: dark
    valley on the seam between felt and rail, lit lip on the rail side, soft shade on the felt side.
    drawn into the base, so it bends with the fisheye like the pipe did."""
    w, h = math.ceil(W / G), math.ceil(H / G)
    (x0, y0, x1, y1), rc = pipe_box()
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    o = 2.5
    d.rounded_rectangle([x0 + o - 1, y0 + o - 1, x1 - o + 1, y1 - o + 1], rc - o, outline=(20, 50, 40, 150), width=2)
    d.rounded_rectangle([x0 - o - 1, y0 - o - 1, x1 + o + 1, y1 + o + 1], rc + o, outline=DIVIDER + (255,), width=2)
    d.rounded_rectangle([x0 - 1.5, y0 - 1.5, x1 + 1.5, y1 + 1.5], rc, outline=LIP + (255,), width=3)
    bg.alpha_composite(im.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H)))


def divider_positions():
    """where each divider crosses its side (canvas px, flat). fixed when OPT gives "div_long" (distance of
    the long-side dividers from the middle) / "div_end"; otherwise the middle of the gap between
    neighbouring seats' cards and chips."""
    if OPT.get("div_long"):
        d = OPT["div_long"]
        return [(s_, W / 2 + sg * d) for s_ in ("top", "bottom") for sg in (-1, 1)] + \
               [("left", H / 2), ("right", H / 2)]
    out = []
    for side in ("top", "bottom", "left", "right"):
        spans = sorted((x0, x1) if side in ("top", "bottom") else (y0, y1)
                       for n, s_, (x0, y0, x1, y1) in seat_boxes() if s_ == side)
        out += [(side, (a[1] + b[0]) / 2) for a, b in zip(spans, spans[1:])]
    return out


def draw_lines(target, segs):
    """divider lines (canvas px) on the 6 px grid, with a dark groove on one side."""
    w, h = math.ceil(W / G), math.ceil(H / G)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = OPT.get("divider_w", 2)
    segs = [((ax / G, ay / G), (bx / G, by / G)) for (ax, ay), (bx, by) in segs]
    if OPT.get("crease"):                                 # a pressed crease: dark valley, lit lip on one side
        for (ax, ay), (bx, by) in segs:
            nx, ny = by - ay, -(bx - ax)
            L = math.hypot(nx, ny)
            nx, ny = nx / L, ny / L
            d.line([(ax - nx * 2.5, ay - ny * 2.5), (bx - nx * 2.5, by - ny * 2.5)], fill=(36, 47, 50, 255), width=2)
            d.line([(ax + nx * 2.5, ay + ny * 2.5), (bx + nx * 2.5, by + ny * 2.5)], fill=DIVIDER + (255,), width=2)
            d.line([(ax, ay), (bx, by)], fill=LIP + (255,), width=3)
        target.alpha_composite(im.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H)))
        return
    for (ax, ay), (bx, by) in segs:
        nx, ny = by - ay, -(bx - ax)
        L = math.hypot(nx, ny)
        nx, ny = nx / L * lw, ny / L * lw
        d.line([(ax + nx, ay + ny), (bx + nx, by + ny)], fill=LIP + (200,), width=lw)
    col = OPT.get("divider", DIVIDER)
    for (ax, ay), (bx, by) in segs:
        d.line([(ax, ay), (bx, by)], fill=col + (255,), width=lw)
    target.alpha_composite(im.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H)))


def _k():
    import crt
    return crt, crt.CONFIG["curvature"] * (M.EFFECTS["crt"] / 0.70)


def dividers(cv):
    """straight dividers between neighbouring seats, drawn flat after the fisheye (so they stay straight),
    from just outside the bulged pipe out past the trim."""
    crt, k = _k()
    (x0, y0, x1, y1), rc = pipe_box()
    e = edge_out()                                          # just outside the border, drawn px
    segs = []
    for side, target in divider_positions():
        t = target                                          # pre-bulge position along the pipe edge
        for _ in range(20):
            if side in ("top", "bottom"):
                fx, fy = crt.forward(t, (y0 - e if side == "top" else y1 + e) * G, W, H, k)
                t += target - fx
            else:
                fx, fy = crt.forward((x0 - e if side == "left" else x1 + e) * G, t, W, H, k)
                t += target - fy
        segs.append({"top": ((target, fy), (target, -200)), "bottom": ((target, fy), (target, H + 200)),
                     "left": ((fx, target), (-200, target)), "right": ((fx, target), (W + 200, target))}[side])
    return segs


def corner_lines(cv):
    """the four corner diagonals, drawn after the fisheye (past the corners the warp mirrors the image),
    starting just outside the pipe so they don't cut into it."""
    crt, k = _k()
    (x0, y0, x1, y1), rc = pipe_box()
    segs = []
    for cx, cy, sx, sy in ((x0 + rc, y0 + rc, -1, -1), (x1 - rc, y0 + rc, 1, -1),
                           (x1 - rc, y1 - rc, 1, 1), (x0 + rc, y1 - rc, -1, 1)):
        r = (rc + edge_out()) / math.sqrt(2)
        ix, iy = crt.forward((cx + sx * r) * G, (cy + sy * r) * G, W, H, k)
        segs.append(((ix, iy), (-60 if sx < 0 else W + 60, -60 if sy < 0 else H + 60)))
    return segs


def border_poly():
    """the border's centre line (rounded rectangle) as dense points, pushed through the fisheye (canvas px)."""
    crt, k = _k()
    (x0, y0, x1, y1), rc = pipe_box()
    pts = []
    corners = ((x1 - rc, y0 + rc, -90), (x1 - rc, y1 - rc, 0), (x0 + rc, y1 - rc, 90), (x0 + rc, y0 + rc, 180))
    starts = ((x0 + rc, y0), (x1, y0 + rc), (x1 - rc, y1), (x0, y1 - rc))
    for (sx, sy), (cx, cy, a0) in zip(starts, corners):
        ex, ey = cx + rc * math.cos(math.radians(a0)), cy + rc * math.sin(math.radians(a0))
        n = max(2, int(math.hypot(ex - sx, ey - sy) / 2))
        pts += [(sx + (ex - sx) * i / n, sy + (ey - sy) * i / n) for i in range(n)]
        pts += [(cx + rc * math.cos(math.radians(a0 + 90 * i / 24)), cy + rc * math.sin(math.radians(a0 + 90 * i / 24)))
                for i in range(24)]
    pts.append(pts[0])
    return [crt.forward(x * G, y * G, W, H, k) for x, y in pts]


def _offset(pts, o):
    """the polyline moved sideways by o (left-hand normal of the direction of travel, per vertex)."""
    out = []
    for i, (x, y) in enumerate(pts):
        ax, ay = pts[max(i - 1, 0)]
        bx, by = pts[min(i + 1, len(pts) - 1)]
        nx, ny = by - ay, -(bx - ax)
        L = math.hypot(nx, ny) or 1
        out.append((x + nx / L * o, y + ny / L * o))
    return out


def creases(cv):
    """every crease (border + dividers + corner diagonals) drawn together after the fisheye, in three passes
    so they join cleanly: soft shade on one side, then the lit lip on the other, then the dark valleys on top.
    with OPT "post_pipe" the blue pipe (and its inset shadow) is drawn here too, on the same bulged path, so
    the pipe, its groove and the dividers all run exactly parallel. OPT "grid" draws on a finer pixel grid."""
    pp = OPT.get("post_pipe")
    poly = border_poly()
    if pp:                                                 # the pipe first (finer grid), creases on top of it
        pipe_layer(cv, pp, poly)
    g, r = G, 1                                            # creases always on the 6 px grid
    border = [(x / g, y / g) for x, y in poly]
    lines = []                                             # (points, shade colour or None, core width)
    if OPT.get("slit_border"):
        lines.append((border, (20, 50, 40, 150), OPT.get("border_w", 4) * r))
    if pp and pp.get("groove", True):
        half = pp["w"] / 2 + pp.get("gap", 0) + (1 if pp.get("outline", True) else 0) + sum(t for t, _ in pp.get("trench", []))
        shade = (36, 47, 50, 255) if pp.get("gap", 0) >= 1 else None
        gk = pp.get("groove_w", 1)                     # groove crease thickness (x the divider creases)
        lines.append((_offset(border, (half + 1.5 * gk) * r), shade, 3 * r * gk, pp.get("groove_lip")))
    elif OPT.get("groove"):
        lines.append((_offset(border, edge_out() * r), (36, 47, 50, 255), 3 * r))
    dk = OPT.get("div_w", 1)                           # seat dividers + corner lines: thickness, crease colours
    for a, b in dividers(cv) + corner_lines(cv):
        lines.append(([(a[0] / g, a[1] / g), (b[0] / g, b[1] / g)], (36, 47, 50, 255), 3 * r * dk, OPT.get("div_lip")))
    w, h = math.ceil(W / g), math.ceil(H / g)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bw = round(4 * r)
    lines = [ln if len(ln) == 4 else ln + (None,) for ln in lines]
    for pts, shade, cw, _ in lines:
        if shade:
            d.line(_offset(pts, -cw / 2), fill=shade, width=bw, joint="curve")     # overlaps the valley: no gaps
    for pts, _, cw, gl in lines:
        lw = round(bw * cw / (3 * r))                    # lit side scales with the crease's own width
        d.line(_offset(pts, cw / 2 + (lw - bw) / 2), fill=(gl[0] if gl else OPT.get("lip", DIVIDER)) + (255,),
               width=lw, joint="curve")
    for pts, _, cw, gl in lines:                       # gl: (side lip, centre) colours for the pipe's groove only
        d.line(pts, fill=(gl[1] if gl else LIP) + (255,), width=round(cw), joint="curve")
    cv.alpha_composite(im.resize((w * g, h * g), Image.NEAREST).crop((0, 0, W, H)))


def pipe_layer(cv, pp, poly):
    """the blue pipe, its sunken channel and its inset shadow, on OPT "grid" (finer than the creases)."""
    g = OPT.get("grid", G)
    r = G / g
    border = [(x / g, y / g) for x, y in poly]
    w, h = math.ceil(W / g), math.ceil(H / g)
    if True:
        # nested filled shapes, outermost first, each overwriting the last: clean bands, no seams or ticks
        blue = pp.get("color", DARK_BLUE)
        dark = tuple(round(c * 0.7) for c in blue)
        pw = pp["w"] * r
        sc = M.CONFIG["shadow"]["color"]
        bands = []                                         # (outer offset, fill)
        tw = sum(t for t, _ in pp.get("trench", []))       # dark channel walls between the groove and the pipe
        o = pw / 2 + tw * r
        if pp.get("trench") and pp.get("groove", True):    # tuck the outer wall under the groove's valley
            o += r
        for t, col in pp.get("trench", []):                # listed outermost (lightest) first
            bands.append((o, col + (255,)))
            o -= t * r
        if pp.get("outline", True):
            bands.append((pw / 2 + r, M.M2.rgba("panel")))
            bands.append((pw / 2, dark + (255,)))
        bands.append((pw / 2 - (r if pp.get("outline", True) else 0), blue + (255,)))
        def tint(f):
            return tuple(round(c * f) if f <= 1 else round(c + (255 - c) * (f - 1)) for c in blue)
        if pp.get("tones"):                                # stepped shading across the pipe, rail side first
            o = pw / 2
            for t, f in pp["tones"]:
                bands.append((o, tint(f) + (255,)))
                o -= t * r
        else:
            if pp.get("highlight"):                        # lit top of the tube, rail side
                bands.append((pw / 2 - r * 0.5, tint(1.45) + (255,)))
                bands.append((pw / 2 - r * 1.25, blue + (255,)))
            bands.append((-(pw / 2 - r), dark + (255,)))   # darker underside, felt side
        o = -pw / 2
        for t, col in pp.get("under", []):                 # dark lip on the felt just under the pipe
            bands.append((o, col + (255,)))
            o -= t * r
        inset = pp.get("inset", M.CONFIG["pipe"]["inset_alphas"])
        for k, al in enumerate(inset):
            bands.append((o - k * r, sc + (round(255 * al),)))
        bands.append((o - len(inset) * r, (0, 0, 0, 0)))
        def paint(shift):
            layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            dp = ImageDraw.Draw(layer)
            for o, fill in bands:
                dp.polygon(_offset(border, o + shift), fill=fill)
            return layer
        if pp.get("dither"):                               # 1 px checkerboard where one tone meets the next
            a_, b_ = np.asarray(paint(0.5)), np.asarray(paint(-0.5))
            yy, xx = np.mgrid[0:h, 0:w]
            pl = Image.fromarray(np.where(((xx + yy) % 2 == 0)[..., None], a_, b_))
        else:
            pl = paint(0)
        cv.alpha_composite(pl.resize((w * g, h * g), Image.NEAREST).crop((0, 0, W, H)))


def build_baked(cv, flat, variant, shadows=True):
    if OPT.get("dividers"):
        if OPT.get("crease"):
            creases(cv)
        else:
            draw_lines(cv, dividers(cv) + corner_lines(cv))
    if OPT["frame"]:
        frame(cv)
    if OPT["panels"]:
        draw_panels(cv)
    return _orig_baked(cv, flat, variant, shadows)


def render(name):
    OPT.clear()
    OPT.update(VARIANTS[name])
    M.EXTRAS = {"stakes"}
    M.layer_background, M.build_baked = layer_background, build_baked
    band = M.CONFIG["band_style"]
    if OPT.get("slit_border") or OPT.get("post_pipe"):
        M.CONFIG["band_style"] = "none"
    pipe = M.CONFIG["pipe"]
    if OPT.get("pipe"):
        po = dict(OPT["pipe"])
        if isinstance(po.get("color"), tuple):
            M.M2.P["_pipe"] = po["color"] + (255,)
            po["color"] = "_pipe"
        M.CONFIG["pipe"] = dict(pipe, **po)
    spread = M.CONFIG.get("long_spread")
    M.CONFIG["long_spread"] = OPT.get("long_spread", spread)
    M.CONFIG["end_extra_cm"] = OPT.get("end_extra_cm", 0)
    M.CONFIG["seat_nudge"] = OPT.get("seat_nudge", {})
    try:
        return M.build("A")
    finally:
        M.layer_background, M.build_baked = _orig_bg, _orig_baked
        M.CONFIG["long_spread"] = spread
        M.CONFIG["end_extra_cm"] = 0
        M.CONFIG["seat_nudge"] = {}
        M.CONFIG["band_style"] = band
        M.CONFIG["pipe"] = pipe


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or list(VARIANTS)
    prevs, closes = [], []
    for n in names:
        img = render(n).rotate(180)
        img.save(OUT / f"{n}_full.png")
        p = img.resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        p.save(OUT / f"{n}.png")
        prevs.append((n, p))
        closes.append((n, img.crop((0, 0, 3600, 2200)).resize((1080, 660), Image.LANCZOS)))
        print("built", n, flush=True)
    if len(names) > 1:
        M.M2.grid(prevs, OUT / "compare.png")
        M.M2.grid(closes, OUT / "closeups.png")


if __name__ == "__main__":
    main()
