"""Round 6: layered build. Each layer is a function; the CRT effect is the last pass over everything.

  layers: background (clean pixel swirl)  ->  band (white squares + corner diamonds)
          ->  seats (A: joker cards + number chips | B: minimal small chips + card slots)
          ->  centre (opaque joker face + tilted, floating faded backs)  ->  CRT pass (crt.py)

  python mat3.py            -> mat3/A.png, mat3/B.png (1600 px, safe guide), mat3/compare.png, close-ups
  python mat3.py final A    -> mat3/poker-mat_A_162x91cm_150dpi.png
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import variants as V
import borders2 as B2
import mat as M1
import mat2 as M2
import crt
from betline import Layer

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
OUT = HERE / "out" / "mat3"
W, H, G = V.W, V.H, V.UI["grid"]
A1 = HERE / "assets" / "1x"
A1P = HERE / "assets" / "1x_poker"      # redrawn cards at poker ratio (71 x 99 incl. 1 px pad); not touched by extract.py


def card_path(sid):
    """the redrawn poker-ratio sprite when there is one, else the extracted original."""
    p = A1P / f"{sid}.png"
    return p if p.exists() else A1 / f"{sid}.png"

CONFIG = {
    "background": HERE / "assets" / "backgrounds" / "spiral_clean.png",
    # px 5.4: 69x97 visible card -> 6.31 x 8.87 cm, the same as the seat cards (real card 6.35 x 8.89)
    "centre": {"ids": ["back_r01c06"] * 5, "alpha": 0.7,   # glass cards, part see-through
                "px": 5.4, "gap": 90,     # 1.5 cm between cards
               "tilt": [-3, 2, -1, 3, -2], "lift": [-10, 8, -4, 10, -3]},
    "seat_jokers": ["joker_r03c07", "joker_r07c02", "joker_r01c07", "joker_r01c08", "joker_r10c09",
                   "joker_r11c08", "joker_r02c07", "joker_r07c05", "joker_r10c02", "joker_r03c00"],
    # small turns, applied after upscaling with smooth sampling (a card lying slightly askew, not re-pixelated)
    "seat_tilt": [-3, 3, -3.5, 2.5, -3, 3.5, -2.5, 3, -3.5, 2.5],              # strict left/right, ~3 deg
    # each card drifts a little off its spot, in drawn px (6 px each): (along the seat, toward/away from table)
    "seat_float": [(1, 2), (-2, -1), (2, 1), (-1, 3), (2, -2), (-1, 1), (1, -1), (-2, 2), (1, 3), (-2, -1)],
    "stake_number_scale": 1.7,     # numbers on the game's stake chips, scaled with the chip
    # measured from the stake sprites: inner face 15 x 12-13 px -> ~0.82 squash (~35 deg view),
    # face centre ~0.75 sprite px above the sprite centre (toward the table, once the chip faces its player)
    "stake_squash": 0.75,
    "stake_face_lift": 1.0,      # sprite px toward the table: the number's visible box is centred here
    "stake_keystone": 0.65,      # top edge of the number is this fraction of the bottom edge (leans away)
    "seat_joker_px": 5.4,        # poker-ratio redraw: 69 x 97 visible sprite px -> 6.31 x 8.87 cm
    "end_spread": 950,          # canvas px from mid-height to each end seat (4/5 and 9/10)
    "band_square": 10,           # drawn px (1.0 cm) white squares in the band
    "inner_shadow": {"dx": 4, "dy": 6, "blur": 6, "alpha": 0.55, "color": (8, 22, 18)},   # drawn px
    "seat_inset": 430,           # canvas px from the safe line to each seat's centre (independent of the band)
    "stake_px": 11,             # 27 visible px x 11 = 297 px = 5.0 cm across
    # only 10 stake chips exist and the 10th has a face in the middle, so seat 10 gets a recoloured plain chip:
    # the purple chip hue-shifted to pink (grey/white pixels untouched)
    "seat10_chip": {"from": "stake_r01c00", "hue_shift": 0.17},
    "blinds": {"ids": ["blind_r00", "blind_r01"], "px": 12, "dx": 2400, "y": 3800},
    "deck": {"pack": "booster_r00c00", "discard": "tarot_r00c00", "px": 5, "gap": 260, "tilt": (-4, 5)},
    "seat_joker_off": -4,        # drawn px along the seat from its centre
    # a pair of jokers per seat, like hole cards: the back card peeks out behind the front one
    # a pair of cards per seat, like hole cards: the joker plus a face-down card back, overlapping a little
    "seat_pair": {"on": True, "dx": -44, "dy": -3, "tilt": 7,        # drawn px along / toward the table; lean, deg
                  # deck backs matched to the seat_jokers above, in the same order: magenta maze, dark dotted, orange,
                  # lilac, nebula, pink marble, purple celestial, rainbow, green, zodiac
                  "ids": ["back_r02c01", "back_r03c02", "back_r04c00", "back_r02c05", "back_r00c03",
                          "back_r02c04", "back_r04c03", "back_r03c04", "back_r02c02", "back_r02c06"],
                  "contact": (16, 10, 0.5)},       # joker's shadow on the back card: px toward it, px down, alpha
    # which stake chip's colour each seat number gets (number -> chip), shuffled so no chip shares a colour
    # with the cards beside it
    "chip_colours": {1: 1, 2: 8, 3: 6, 4: 2, 5: 10, 6: 5, 7: 7, 8: 3, 9: 9, 10: 4},
    "seat_order": "reverse",     # 1 -> 2 -> 3 left to right along the red joker's side
    "equal_margins": True,       # play area as far from the trim at the ends as at the long sides
    "long_spread": 2650,         # canvas px from the middle to the outer seats on the long sides
    "seat_chip_off": 78,         # drawn px along the seat from its centre (~2.5 cm gap to the card)
    # centre layout: "row" = [joker] [cards] [mirrored joker]; "middle" = joker above the cards (old)
    "face": {"layout": "row", "px": 21, "gap": 900, "shadow": False, "sticker": 0, "halo": 0,   # sticker: white border; halo: dark glow (sprite px)
             "mirror": True,     # True: far joker is a mirror image (reflected); False: turned 180 deg
             "drop": None},              # flat offset drop shadow: (outward, toward the reader) in sprite px, alpha
    # centre text in the game font: bottom line reads from this side, top line is turned for the far side
    "centre_text": {"bottom": "I'M LITERALLY A FOOL", "top": "WHAT'S YOUR EXCUSE?", "cap": 240, "edge_y": 960,   # canvas px from the card line to each line's centre (near the pipe)
                   
                    "tracking": 0.0},   # extra space after each letter, x cap height
    # table furniture, offsets in canvas px from the centre row (x from mid-width, y from the cards' line)
    "spots": {"on": False, "dealer": (-2700, 650), "dealer_r": 150, "muck": (2700, 650), "muck_size": (380, 520),
              "line": 12, "alpha": 210, "label_cap": 70, "name": "THE FOOL'S TABLE", "name_cap": 95, "name_y": 1080},
    # betting line: "pipe" = thin lit tube with tight corners; "blocks" = the old blue band with white blocks
    "band_style": "pipe",
    "pipe": {"color": "blue", "thick": 12, "chunk": 2, "corner": 12, "light": (0.45, 0.65, 0.75),
             "tones": [0.7, 0.7, 1.0, 1.0], "steps": [0.25, 0.55, 0.9],   # 2-tone: dark edge, flat body
             "outline": 1, "outline_color": "panel",
             "shadow_offset": (-1, -2), "shadow_alpha": 0.5,
             "shadow_mode": "inset", "inset_alphas": (0.44, 0.34, 0.25, 0.16, 0.08)},   # inset shadow: strength per step inward (1 drawn px = 6 px each)
    # game-style shout over the 5th community card (offset from the card's centre, canvas px; tilt in degrees)
    # the game's "Again!" call-out, sitting just above the reader's last community card
    "again": {"text": "Again!", "cap": 120, "gap": 40, "dx": 0,
              "boil": {"tilt": 0, "bounce": 0.07, "seed": 3},
              "square": 0.95, "square_tilt": 28, "square_color": "gold", "square_at": (0.66, 0.38)},
    # shadow fixes: one light direction everywhere, text at the cards' angle in felt green,
    # faded card backs cast faded shadows. False = the current look.
    "shadow_fix": False,
    # lighting: "overhead" = straight down, every side shaded the same; "angled" = one lamp, offset shadows
    "light": "baked",      # "baked": each element's shadow falls straight toward its own reader (sprite-style)
    "overhead": {"rings": [(1, 1.0), (2, 0.5)],         # element shadow rings: drawn px out, x shadow alpha
                 "text_ring": 0.05, "text_alpha": 0.55},  # text: even outline shadow (x cap height)
    # Glass community cards drawn as glass: clear body, bright glints, light edge (alphas 0..1)
    "glass": {"on": True, "ids": ["back_r01c06"],
              # by sprite brightness: base (221) / wide band (230) / thin band (237) / highlight (245+)
              "levels": [221, 230, 237, 246], "alphas": [0.22, 0.34, 0.5, 0.9], "whiten": [0.0, 0.15, 0.35, 0.8],
              "tint": (200, 238, 246), "tint_mix": 0.5, "rim": 0.95, "bevel": 0.6, "rim_color": (176, 222, 236),
              "shadow": 0.75},   # shadow: glass shadow strength vs the normal one
    # card backs as stained glass (applies to faded centre backs when on): fill/line/edge/shine alphas
    "glassy_backs": {"on": False, "fill": 0.55, "line": 0.7, "edge": 0.9, "shine": 0.6, "saturate": 1.35,
                     "line_lum": 185, "edge_lum": 70},
    # sticker on the river card: a seal sprite from the card-backs sheet ("" = none)
    "seal": {"id": "back_r04c05", "alpha": 0.85},       # red seal; alpha: how see-through
    # which side the centre faces: True = seats 1-2-3
    "centre_flip": True,
    # centre text look, matched to the game's score digits: bolder strokes + a dark-green drop shadow
    # straight below (fractions of the cap height)
    "text_style": {"font": "m6x11", "bold": 0.0, "seal": 0.0, "shadow": (0.0, 0.11), "shadow_color": (55, 70, 73),
                   "shadow_fixed": (0.08, 0.10), "shadow_fixed_alpha": 0.55},   # used when shadow_fix is on,
    # line boil on the centre text, frozen for print: per-letter tilt (deg) and bounce (x cap height),
    # plus a smooth edge wobble (px) at a wavelength of wobble_scale x cap height. 0 turns a part off.
    "boil": {"tilt": 0, "bounce": 0.06, "wobble": 0, "wobble_scale": 0.18, "seed": 7},
    "shadow": {"baked": 30, "baked_spread": 1.6, "centre_fan": 5,   # centre cards sit near the middle: fan them harder   # spread: sideways fan at the ends of a side (x baked)
                 # baked: px straight toward each element's reader
              "offset": (-24, -30),   # light from the 6-7-8 side: shadows fall toward seats 1-2-3
               "alpha": 0.45, "alpha_strong": 0.45,   # strong: centre jokers + text
               "color": (12, 30, 26)},   # canvas px, down-right
}
EXTRAS = set()                  # game elements to add: "stakes", "blinds", "score", "deck"

# modelled on the game's own display settings
EFFECTS = {
    "shadows": True,            # drop shadow under every game element
    "pixel_smoothing": True,    # fisheye with blended sampling (False = nearest-pixel, crisper but skews)
    "crt": 0.50,               # 0..1: scanlines + shadow mask + bulge strength, background/band only
    "bloom": True,              # bright areas glow (whole mat); does nothing at crt 0
    "crt_global": True,         # scanlines + shadow mask over the whole mat (False = background only)
    "fisheye_global": False,    # bulge the whole finished mat in one pass (False = background + pipe only)
    "shadow_mask": True,        # the CRT's RGB stripe mask (reads as a holo sheen); scanlines stay
}
PAD_HOOKS = []                  # f(padded, pad): draw into the padding the global fisheye samples at the corners
SIDE_ANGLE = {"bottom": 0, "top": 180, "left": -90, "right": 90}      # PIL rotate() is counter-clockwise


def glass_fx(im):
    """the Glass enhancement as actual glass. the sprite is an opaque pale card (meant to overlay a card
    face), so fading it whole reads grey. here each pixel gets its own see-through-ness by brightness:
    the base is clear and faintly cyan, the wide diagonal bands are soft reflections, only the small
    highlights are bright, and the edge stays crisp and light."""
    g = CONFIG["glass"]
    a = np.array(im).astype(np.float32)
    lum = a[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
    on = a[..., 3] > 0
    # rim = the card's outline (1 sprite px all round), found from its shape, not from pixel brightness:
    # the sprite's bottom edge mixes dark and light pixels, which made a broken, dashed rim
    inner = np.asarray(Image.fromarray((on * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 0
    rim = (on & ~inner) | (on & (lum < 180))                      # outline + the dark bottom "thickness" band
    above = np.zeros_like(on)
    above[3:] = on[:-3]
    bevel = on & ~above & ~rim                                    # top 3 px: mixed highlight tones -> one even band
    face = on & ~rim & ~bevel
    k = np.interp(lum, g["levels"], g["alphas"])                  # 0..1 by brightness
    w = np.interp(lum, g["levels"], g["whiten"])[..., None]       # how far toward white
    tint = np.array(g["tint"], np.float32)
    col = (a[..., :3] * (1 - g["tint_mix"]) + tint * g["tint_mix"]) * (1 - w) + 255 * w
    out = a.copy()
    out[face, :3] = col[face]
    out[face, 3] = 255 * k[face]
    out[rim, :3] = g["rim_color"]
    out[rim, 3] = 255 * g["rim"]
    out[bevel, :3] = g["rim_color"]
    out[bevel, 3] = 255 * g["bevel"]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def glassy_back(im):
    """a card back as stained glass: its coloured fill turns into see-through tinted glass, the light
    pattern lines stay bright like etching, the dark edge stays solid, and the Glass card's reflections
    sit on top for the shine."""
    g = CONFIG["glassy_backs"]
    a = np.array(im).astype(np.float32)
    lum = a[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
    on = a[..., 3] > 0
    sat = a[..., :3].max(-1) - a[..., :3].min(-1)
    line = on & (lum > g["line_lum"]) & (sat < 60)             # pale pattern lines
    edge = on & (lum < g["edge_lum"])
    fill = on & ~line & ~edge
    out = a.copy()
    grey = a[..., :3].mean(-1, keepdims=True)                  # richer colour so it survives the felt
    out[..., :3] = np.where(fill[..., None], grey + (a[..., :3] - grey) * g["saturate"], a[..., :3])
    out[fill, 3] = 255 * g["fill"]
    out[line, :3] = a[line, :3] * 0.4 + 255 * 0.6
    out[line, 3] = 255 * g["line"]
    out[edge, 3] = 255 * g["edge"]
    back = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    shine = glass_fx(Image.open(card_path(CONFIG['glass']['ids'][0])).convert("RGBA"))
    sa = np.array(shine).astype(np.float32)
    sa[..., 3] *= g["shine"]
    back.alpha_composite(Image.fromarray(sa.astype(np.uint8)))
    return back


def tilted(sid, deg, px=G, alpha=1.0):
    """rotate at native sprite resolution (nearest) then scale x px -> stays on the pixel grid."""
    im = Image.open(card_path(sid)).convert("RGBA")
    if sid in CONFIG["glass"]["ids"] and CONFIG["glass"]["on"]:
        im, alpha = glass_fx(im), 1.0                       # per-pixel glass instead of a flat fade
    elif sid.startswith("back_") and CONFIG["glassy_backs"]["on"] and alpha < 1:
        im, alpha = glassy_back(im), 1.0                    # faded card backs drawn as stained glass
    if CONFIG["centre"].get("smooth_tilt", True) and deg % 90:
        # scale up first, then turn smoothly at print size: straight edges stay straight
        # (turning at 1x makes a chunky staircase along every edge)
        im = im.resize((round(im.width * px), round(im.height * px)), Image.NEAREST)
        im = im.rotate(deg, resample=Image.BICUBIC, expand=True)
    else:
        im = im.rotate(deg, resample=Image.NEAREST, expand=True)
        im = im.resize((round(im.width * px), round(im.height * px)), Image.NEAREST)
    if alpha < 1:
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    return im


# ---------------------------------------------------------------- layers
def layer_background():
    return Image.open(CONFIG["background"]).convert("RGBA")


def inner_shadow(cv):
    """soft dark shadow along the inside edge of the play area, cast from the top-left (sunken look)."""
    from PIL import ImageFilter
    s = CONFIG["inner_shadow"]
    x0, y0, x1, y1 = M2.grid_box()
    t = M2.BAND["depth"] * M2.BAND["scale"]
    R = M2.BAND["radius"]
    w, h = math.ceil(W / G), math.ceil(H / G)
    hole = Image.new("L", (w, h), 255)                         # 255 everywhere except the play area
    ImageDraw.Draw(hole).rounded_rectangle([x0 + t + s["dx"], y0 + t + s["dy"], x1 - t + s["dx"], y1 - t + s["dy"]],
                                           max(R - t, 2), fill=0)
    soft = hole.filter(ImageFilter.GaussianBlur(s["blur"]))
    inside = Image.new("L", (w, h), 0)
    ImageDraw.Draw(inside).rounded_rectangle([x0 + t, y0 + t, x1 - t, y1 - t], max(R - t, 2), fill=255)
    a = (np.asarray(soft).astype(np.float32) * (np.asarray(inside) / 255) * s["alpha"]).astype(np.uint8)
    a = Image.fromarray(a).resize((w * G, h * G), Image.BILINEAR).crop((0, 0, W, H))
    sh = Image.new("RGBA", (W, H), s["color"] + (0,))
    sh.putalpha(a)
    cv.alpha_composite(sh)


def layer_pipe(cv):
    """the betting line as a thin pipe in pixel-art style: drawn on the 6 px grid, shaded in a few flat
    stepped tones across its width (shadow side / base / lit side / small highlight), dark 1 px outline,
    hard stepped drop shadow. no gloss or blur. bent with the rest of the base by the fisheye."""
    pc = dict(CONFIG["pipe"])
    ck = pc.get("chunk", 1)                                      # pixel size: 1 = 6 px, 2 = 12 px ...
    g = G * ck
    gx0, gy0, gx1, gy1 = M2.grid_box()                           # drawn px
    inset = M2.BAND["depth"] * M2.BAND["scale"] / 2              # centre line = middle of the old band
    x0, y0, x1, y1 = [(v + (inset if i < 2 else -inset)) / ck for i, v in enumerate((gx0, gy0, gx1, gy1))]
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    rc, half = pc["corner"] / ck, pc["thick"] / 2 / ck
    if pc.get("lines"):
        pc["lines"] = [(o / ck, t / ck, c) for o, t, c in pc["lines"]]
    pc["thick"] = pc["thick"] / ck
    w, h = math.ceil(W / g), math.ceil(H / g)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px, py = xx + 0.5 - cx, yy + 0.5 - cy
    sx, sy = np.sign(px), np.sign(py)
    qx, qy = np.abs(px) - (hx - rc), np.abs(py) - (hy - rc)
    ox, oy = np.maximum(qx, 0), np.maximum(qy, 0)
    out_len = np.hypot(ox, oy)
    d = out_len + np.minimum(np.maximum(qx, qy), 0) - rc          # signed distance to the centre line
    corner = out_len > 0
    nx = np.where(corner, ox / np.maximum(out_len, 1e-6), (qx >= qy)) * sx
    ny = np.where(corner, oy / np.maximum(out_len, 1e-6), (qy > qx)) * sy
    Lx, Ly, Lz = (0, 0, 1) if CONFIG["light"] != "angled" else pc["light"]
    ln = math.sqrt(Lx * Lx + Ly * Ly + Lz * Lz)
    arc = (ox > 0) & (oy > 0)                            # the rounded corners themselves
    straight_h = (qy > qx) & ~arc
    along = np.where(arc, rc * np.arctan2(oy, ox), np.where(straight_h, px, py))      # position along the line
    ang = np.arctan2(py * hx / hy, px)                                               # -pi..pi around the box
    img = np.zeros((h, w, 4), np.uint8)
    on_any = np.zeros((h, w), bool)
    edge_any = np.zeros((h, w), bool)
    lines = pc.get("lines") or [(0, pc["thick"], pc["color"])]
    for off, thick, colour in lines:                     # (offset inward in drawn px, width, colour)
        dd = d + off
        hf = thick / 2
        on = np.abs(dd) < hf
        u = np.clip(dd / hf, -1, 1)
        nz = np.sqrt(np.maximum(0, 1 - u * u))
        lit = (nx * u * Lx + ny * u * Ly + nz * Lz) / ln
        lvl = np.digitize(lit, pc["steps"])
        basecol = np.empty((h, w, 3), np.float32)
        basecol[:] = M2.rgba(colour)[:3]
        if pc.get("split"):
            basecol[py > 0] = M2.rgba(pc["split"])[:3]
        if pc.get("segments"):                           # colour changes around the loop
            segs = pc["segments"]
            idx = ((ang + np.pi) / (2 * np.pi) * len(segs)).astype(int) % len(segs)
            for k, sc in enumerate(segs):
                basecol[idx == k] = M2.rgba(sc)[:3]
        if pc.get("dashes"):                             # white inserts along the line, like a chip edge
            per, ln_ = pc["dashes"]
            dash = (np.mod(along, per) < ln_) & (np.abs(u) < 0.75)
            basecol[dash] = M2.rgba("paper")[:3]
        f = np.array(pc["tones"], np.float32)[np.clip(lvl, 0, len(pc["tones"]) - 1)][..., None]
        col = np.where(f <= 1, basecol * f, basecol + (255 - basecol) * (f - 1))
        img[on, :3] = np.clip(col[on], 0, 255).astype(np.uint8)
        img[on, 3] = 255
        edge_any |= on & (np.abs(dd) >= hf - pc["outline"])
        on_any |= on
    on = on_any
    half = max(t for _, t, _ in lines) / 2
    img[edge_any] = M2.rgba(pc["outline_color"])
    sh = np.zeros((h, w, 4), np.uint8)
    col = CONFIG["shadow"]["color"]
    if CONFIG["light"] != "angled":
        # no single lamp: the same stepped shade on every inner edge, 1 drawn px per step
        for k, alpha in reversed(list(enumerate(pc["inset_alphas"], start=1))):
            band = (d < -half) & (d >= -half - k)
            sh[band] = col + (round(255 * alpha),)
    elif pc["shadow_mode"] == "inset":
        # the play area sits a step below the pipe: the rim nearest the light shades a thin band of felt
        # just inside it. stepped (pixel art): a darker 1st step, a lighter 2nd step, no blur.
        floor = d < -half
        dx, dy = pc["shadow_offset"]
        for k, alpha in reversed(list(enumerate(pc["inset_alphas"], start=1))):
            band = floor & ~shift(floor, dx * k, dy * k)
            sh[band] = col + (round(255 * alpha),)
    else:                                                # hard stepped drop shadow, offset in drawn px
        dx, dy = pc["shadow_offset"]
        sh[shift(on, dx, dy)] = col + (round(255 * pc["shadow_alpha"]),)
    small = Image.fromarray(sh)
    small.alpha_composite(Image.fromarray(img))
    cv.alpha_composite(small.resize((w * g, h * g), Image.NEAREST).crop((0, 0, W, H)))


def halo(layer, alpha):
    """overhead light: an even shadow all round each shape, in stepped rings on the 6 px grid
    (darker ring hugging the shape, lighter ring outside it)."""
    o = CONFIG["overhead"]
    w, h = math.ceil(W / G), math.ceil(H / G)
    m = np.asarray(layer.getchannel("A")) > 0
    pad = np.zeros((h * G, w * G), bool)
    pad[:H, :W] = m
    small = Image.fromarray((pad.reshape(h, G, w, G).any(axis=(1, 3)) * 255).astype(np.uint8))
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = CONFIG["shadow"]["color"]
    for r, f in reversed(o["rings"]):                    # (radius in drawn px, strength factor)
        ring = np.asarray(small.filter(ImageFilter.MaxFilter(2 * r + 1))) > 0
        out[ring, 3] = round(255 * alpha * f)
    img = Image.fromarray(out).resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H))
    return img


def shift(a, dx, dy):
    """move a 2-D array by (dx, dy) px, either sign, filling with zeros (for drop shadows)."""
    out = np.zeros_like(a)
    h, w = a.shape[:2]
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out


def C_shade(c, f):
    """f < 1 darkens; f > 1 mixes toward white (keeps the hue instead of clipping)."""
    if f <= 1:
        return tuple(round(v * f) for v in c)
    k = f - 1
    return tuple(round(v + (255 - v) * k) for v in c)


def layer_band(cv, bulge=True):
    if CONFIG.get("band_style") == "none":               # border drawn elsewhere (or not at all)
        return
    if CONFIG.get("band_style") == "pipe":
        return layer_pipe(cv)
    """band body (blue + rails + shadow) is warped at its own 6-px pixel size -> clean stepped curve;
    the white inserts are then placed as identical upright squares at their bulged positions."""
    inner_shadow(cv)
    L = M2.band_base(cv, 0)                                   # body only, drawn-px resolution
    small = crt.warp(L.im) if bulge else L.im
    dr = ImageDraw.Draw(small)
    sq = CONFIG["band_square"]                                  # block length along the band
    rail = M2.BAND["scale"] * M2.BAND.get("rail_w", 1)          # dark edge lines, in drawn px
    across = M2.BAND["depth"] * M2.BAND["scale"] - 2 * rail     # full height between the edge lines
    slots, _ = M2.band_geometry()
    w, h = small.size
    for x, y, side in slots:
        fx, fy = crt.forward(x, y, w, h) if bulge else (x, y)
        bw, bh = (sq, across) if side in ("top", "bottom") else (across, sq)
        x0, y0 = round(fx - bw / 2), round(fy - bh / 2)
        dr.rectangle([x0, y0, x0 + bw - 1, y0 + bh - 1], fill=M2.rgba("paper"))
    cv.alpha_composite(small.resize((w * G, h * G), Image.NEAREST).crop((0, 0, W, H)))


def seats_bulged():
    """M2's 10 seats, re-centred between the band's *bulged* outer edge and the safe line."""
    seats, *_ = M2.seat_layout()
    x0, y0, x1, y1 = (v * G for v in M2.grid_box())
    m = V.SAFE + 3
    out = []
    for n, sx, sy, side in seats:
        if side in ("left", "right"):                       # spread each end pair toward the corners
            sy = H / 2 - CONFIG["end_spread"] if sy < H / 2 else H / 2 + CONFIG["end_spread"]
        if side in ("top", "bottom") and CONFIG.get("long_spread") and abs(sx - W / 2) > 1:
            sx = W / 2 + math.copysign(CONFIG["long_spread"], sx - W / 2)   # outer long-side seats, from the middle
        d = CONFIG["seat_inset"]                     # anchored to the safe line, not to the band
        if side == "top":
            sy = m + d
        elif side == "bottom":
            sy = H - m - d
        elif side == "left":
            sx = m + d
        else:
            sx = W - m - d
        nx, ny = CONFIG.get("seat_nudge", {}).get(n, (0, 0))   # canvas px, to centre a seat in its zone
        out.append((n, sx + nx, sy + ny, side))
    return out


def perspective(img, squash, keystone):
    """lay a flat glyph image onto a face tilted away from the viewer: rows are squashed vertically and
    each row narrows linearly toward the top (top width = keystone x bottom width). Nearest sampling at
    print resolution, so the pixel-font edges stay hard."""
    a = np.asarray(img)
    h, w = a.shape[:2]
    oh = max(1, round(h * squash))
    out = np.zeros((oh, w, 4), np.uint8)
    cx = (w - 1) / 2
    xs = np.arange(w, dtype=np.float32)
    for y in range(oh):
        t = y / max(oh - 1, 1)                       # 0 at the far (top) edge, 1 at the near edge
        k = keystone + (1 - keystone) * t            # row width factor
        sy = min(h - 1, int(y / squash))
        sx = (xs - cx) / k + cx
        ok = (sx >= 0) & (sx <= w - 1)
        out[y, ok] = a[sy, np.rint(sx[ok]).astype(np.int32)]
    return Image.fromarray(out)


def stake_chip(n):
    """1x stake chip for seat n; seat 10 is a hue-shifted copy of a plain chip."""
    import colorsys
    if n < 10:
        return Image.open(A1 / f"{V.STAKES[n - 1]}.png").convert("RGBA")
    c = CONFIG["seat10_chip"]
    im = Image.open(A1 / f"{c['from']}.png").convert("RGBA")
    a = np.asarray(im).copy()
    for y in range(a.shape[0]):
        for x in range(a.shape[1]):
            r, g, b, al = a[y, x]
            if not al:
                continue
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if s < 0.25:                                  # greys / whites stay as they are
                continue
            r2, g2, b2 = colorsys.hls_to_rgb((h + c["hue_shift"]) % 1, l, s)
            a[y, x, :3] = (round(r2 * 255), round(g2 * 255), round(b2 * 255))
    return Image.fromarray(a)


def T(cv, side):
    """target layer: per-side dict (baked shadows) or one shared canvas."""
    return cv[side] if isinstance(cv, dict) else cv


def seat_label(n):
    """the number shown at seat position n. "reverse": counted the other way round the table, so seats
    1-2-3 still share a side but run right to left as their players see it."""
    if CONFIG.get("seat_order") == "reverse":
        return (3 - n) % 10 + 1
    return n


def pair_img(back, bx, by, front, fx, fy, side):
    """back card + joker as one piece, with the joker's shadow falling onto the back card the same way
    (and as strongly) as every element's baked shadow falls on the felt. returns (image, centre x, y)."""
    l = min(bx - back.width / 2, fx - front.width / 2)
    t = min(by - back.height / 2, fy - front.height / 2)
    r = max(bx + back.width / 2, fx + front.width / 2)
    b = max(by + back.height / 2, fy + front.height / 2)
    out = Image.new("RGBA", (math.ceil(r - l) + 2, math.ceil(b - t) + 2), (0, 0, 0, 0))
    bpos = (round(bx - back.width / 2 - l), round(by - back.height / 2 - t))
    fpos = (round(fx - front.width / 2 - l), round(fy - front.height / 2 - t))
    out.alpha_composite(back, bpos)
    s = CONFIG["shadow"]
    tw, dn, k = CONFIG["seat_pair"]["contact"]
    ux, uy = BAKED_DIR[side]
    vx, vy = bx - fx, by - fy                          # toward the back card, so the shadow lands on it
    L = math.hypot(vx, vy) or 1
    ox, oy = round(vx / L * tw + ux * dn), round(vy / L * tw + uy * dn)
    fm = np.zeros((out.height, out.width), bool)
    fa = np.asarray(front.getchannel("A")) > 0
    x0, y0 = fpos[0] + ox, fpos[1] + oy
    xs0, ys0 = max(0, -x0), max(0, -y0)
    x1, y1 = min(out.width, x0 + front.width), min(out.height, y0 + front.height)
    fm[max(0, y0):y1, max(0, x0):x1] = fa[ys0:ys0 + y1 - max(0, y0), xs0:xs0 + x1 - max(0, x0)]
    ba = np.asarray(out.getchannel("A")) > 0
    sh = np.zeros((out.height, out.width, 4), np.uint8)
    sh[..., :3] = s["color"]
    sh[fm & ba, 3] = round(255 * k)
    out.alpha_composite(Image.fromarray(sh))
    out.alpha_composite(front, fpos)
    return out, l + out.width / 2, t + out.height / 2


def layer_seats_jokers(cv):
    seats = seats_bulged()
    L = Layer()
    chips = []
    for i, ((n, sx, sy, side), sid, tilt) in enumerate(zip(seats, CONFIG["seat_jokers"], CONFIG["seat_tilt"])):
        im = tilted(sid, SIDE_ANGLE[side], px=CONFIG["seat_joker_px"])          # 90-degree turn: lossless
        if tilt:
            im = im.rotate(tilt, resample=Image.BICUBIC, expand=True)           # few degrees at print res
        tx, ty = M2.TANGENT[side]
        off = CONFIG["seat_joker_off"]
        fa, fc = CONFIG["seat_float"][n - 1]
        inx, iny = {"bottom": (0, -1), "top": (0, 1), "left": (1, 0), "right": (-1, 0)}[side]
        jx = sx + (tx * (off + fa) + inx * fc) * G
        jy = sy + (ty * (off + fa) + iny * fc) * G
        pr = CONFIG.get("seat_pair", {})
        if pr.get("on"):                                    # a face-down card back tucked under the joker
            back = tilted(pr["ids"][i], SIDE_ANGLE[side], px=CONFIG["seat_joker_px"])
            bt = -math.copysign(pr["tilt"], tilt or 1)      # leans the other way from its joker
            back = back.rotate(bt, resample=Image.BICUBIC, expand=True)
            bx = jx + (tx * pr["dx"] + inx * pr["dy"]) * G
            by = jy + (ty * pr["dx"] + iny * pr["dy"]) * G
            im, jx, jy = pair_img(back, bx, by, im, jx, jy, side)
        V.put(T(cv, side), im, jx, jy)
        co = CONFIG["seat_chip_off"]
        chips.append((n, sx / G + tx * co, sy / G + ty * co, side))
    stakes = "stakes" in EXTRAS
    if stakes:                                              # the game's own stake chips, turned to face their player
        inward = {"bottom": (0, -1), "top": (0, 1), "left": (1, 0), "right": (-1, 0)}
        lift = CONFIG["stake_face_lift"] * CONFIG["stake_px"]
        turn = {"bottom": None, "top": Image.Transpose.ROTATE_180,
                "left": Image.Transpose.ROTATE_270, "right": Image.Transpose.ROTATE_90}
        for n, cx, cy, side in chips:
            lbl = seat_label(n)
            chip = stake_chip(CONFIG.get("chip_colours", {}).get(lbl, lbl))
            if turn[side] is not None:
                chip = chip.transpose(turn[side])
            px = CONFIG["stake_px"]
            V.put(T(cv, side), chip.resize((round(chip.width * px), round(chip.height * px)), Image.NEAREST), cx * G, cy * G)
            ix, iy = inward[side]
            num = number_fx(lbl, "bottom", scale=CONFIG["stake_number_scale"], outline=True, shadow=False)
            num = perspective(num, CONFIG["stake_squash"], CONFIG["stake_keystone"])
            num = num.crop(num.getbbox())                   # centre the visible number, not its padding
            if M2.ROT[side] is not None:
                num = num.transpose(M2.ROT[side])
            V.put(T(cv, side), num, cx * G + ix * lift, cy * G + iy * lift)
    else:
        for n, cx, cy, side in chips:
            M2.chip_ring(L, cx, cy, M2.SEAT_COLORS[n - 1], r_out=44, ring=8, inserts=8)
        L.paste(cv)
        for n, cx, cy, side in chips:
            V.put(T(cv, side), number_fx(n, side), cx * G, cy * G)


# ---------------------------------------------------------------- white numbers: drop shadow + chromatic aberration
X_GLYPH = ["#   #", " # # ", "  #  ", " # # ", "#   #"]


def glyph_fx(rows, scale=3, side="bottom", outline=False, shadow=True):
    """rows of '#' -> white glyph with a dark drop shadow and red/blue fringes, on the 6 px grid.
    rotation happens before the effects, so the shadow and fringes always sit the same way on the mat."""
    gh, gw = len(rows), len(rows[0])
    m = np.array([[ch == "#" for ch in r] for r in rows], bool)
    # whole scales build on the 6 px grid; fractional ones build at canvas resolution (font px = scale*6 px)
    f = 1 if float(scale).is_integer() else G
    m = np.kron(m, np.ones((round(scale * f),) * 2, bool))
    rot = {"bottom": 0, "top": 2, "left": 3, "right": 1}[side]
    m = np.rot90(m, rot)
    p = 4 * f
    H_, W_ = m.shape[0] + 2 * p, m.shape[1] + 2 * p
    out = np.zeros((H_, W_, 4), np.uint8)

    def stamp(dx, dy, col):
        dx, dy = dx * f, dy * f
        sub = np.zeros((H_, W_), bool)
        sub[p + dy:p + dy + m.shape[0], p + dx:p + dx + m.shape[1]] = m
        out[sub] = col

    if shadow:
        stamp(2, 2, M2.rgba("panel", 230))   # drop shadow
    if outline:                              # dark keyline all round, for light backgrounds (white stake chip)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            stamp(dx, dy, M2.rgba("panel"))
    stamp(0, 0, M2.rgba("paper"))            # white face
    im = Image.fromarray(out)
    return im if f > 1 else im.resize((W_ * G, H_ * G), Image.NEAREST)


FONTS = {   # file, render size, font-pixel size at that render size, default scale on the mat
    "thin_sans": (HERE / "assets" / "fonts" / "Thin Sans.ttf", 64, 8, 4),   # digits 10 px tall
    "balatro":   (HERE / "assets" / "fonts" / "balatro.otf", 8, 1, 5),      # digits 7 px tall
    "m6x11":     (HERE / "assets" / "fonts" / "M6x11plus.woff", 36, 2, 4),  # native 18 px; 36 = clean 2 px grid
}
FONT = "m6x11"                 # one font everywhere: seat numbers use it too (centre text via text_style)


def font_rows(text, font=None):
    """render text with a pixel font, then sample one point per font pixel -> rows of '#'/' '."""
    from PIL import ImageFont
    path, size, unit, _ = FONTS[font or FONT]
    ft = ImageFont.truetype(str(path), size)
    im = Image.new("L", (len(text) * size * 2 + 16, size * 3), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((8, 8), text, font=ft, fill=255)
    a = np.asarray(im) > 127
    ys, xs = np.nonzero(a)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    a = a[unit // 2::unit, unit // 2::unit]
    return ["".join("#" if v else " " for v in r) for r in a]


def text_rows(text, font="balatro", pad=1):
    """font_rows, but laid out glyph by glyph so an apostrophe gets a clear column on each side
    (balatro.otf butts it against the I in I'M, which then reads as ']')."""
    from PIL import ImageFont
    path, size, unit, _ = FONTS[font]
    ft = ImageFont.truetype(str(path), size)
    im = Image.new("L", (len(text) * size * 2 + 16, size * 3), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    x = 8
    for ch in text:
        if ch == "'":
            x += pad * unit
        d.text((x, 8), ch, font=ft, fill=255)
        x += ft.getlength(ch) + (pad * unit if ch == "'" else 0)
    a = np.asarray(im) > 127
    ys, xs = np.nonzero(a)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    a = a[unit // 2::unit, unit // 2::unit]
    return ["".join("#" if v else " " for v in r) for r in a]


C_TEXT_SHADOW = tuple(round(v * 0.7) for v in M2.rgba("panel")[:3]) + (255,)   # darker than panel


def text_fx(text, side="bottom", cap=165, font=None, angle=0, boil=None):
    """balatro.otf is an outline font drawn to look pixelated (no true pixel grid), so it is rendered
    large and crisp at the target size instead of being sampled onto font pixels. Same look as
    glyph_fx: white face + dark drop shadow, turned for the side it faces."""
    from PIL import ImageFont
    path = FONTS[font or CONFIG["text_style"]["font"]][0]
    probe = ImageFont.truetype(str(path), 160).getbbox("H")
    size = round(160 * cap / (probe[3] - probe[1]))     # size the font so a capital is `cap` px tall
    ft = ImageFont.truetype(str(path), size)
    b = dict(CONFIG["boil"], **(boil or {}))
    rng = np.random.default_rng(b["seed"] + sum(map(ord, text)))
    w = int(ft.getlength(text)) + 4 * size
    im = Image.new("L", (w, size * 3), 0)
    x = size
    for ch in text:                                      # each letter set on its own, nudged + tilted
        g = Image.new("L", (size * 2, size * 2), 0)
        gd = ImageDraw.Draw(g)
        gd.fontmode = "1"
        gd.text((size // 2, size // 2), ch, font=ft, fill=255)
        if ch != " ":
            g = g.rotate(rng.uniform(-b["tilt"], b["tilt"]), Image.NEAREST, center=(size, size))
        dy = rng.uniform(-b["bounce"], b["bounce"]) * cap
        im.paste(255, (round(x - size // 2), round(size // 2 + dy)), g)
        x += ft.getlength(ch) + CONFIG["centre_text"].get("tracking", 0) * cap
    if b["wobble"]:                                      # hand-drawn edge: smooth displacement field
        a = np.asarray(im)
        H_, W_ = a.shape
        cell = max(4, round(cap * b["wobble_scale"]))
        def field():
            n = rng.uniform(-1, 1, (H_ // cell + 3, W_ // cell + 3)).astype(np.float32)
            f = Image.fromarray(n, "F").resize(((W_ // cell + 3) * cell, (H_ // cell + 3) * cell), Image.BICUBIC)
            return np.asarray(f)[:H_, :W_] * b["wobble"]
        yy, xx = np.mgrid[0:H_, 0:W_]
        sy = np.clip((yy + field()).round().astype(int), 0, H_ - 1)
        sx = np.clip((xx + field()).round().astype(int), 0, W_ - 1)
        im = Image.fromarray(a[sy, sx])
    ts = CONFIG["text_style"]
    if ts["bold"]:                                       # no bold cut of the font: thicken the strokes
        im = im.filter(ImageFilter.MaxFilter(2 * round(ts["bold"] * cap) + 1))
    if ts.get("seal"):                                   # close slits too narrow to read as counters
        k = 2 * round(ts["seal"] * cap) + 1              # (else the shadow shows through as a hairline)
        im = im.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
    m = im.crop(im.getbbox())
    if side == "top":
        m = m.rotate(180)
    if angle:                                            # tilt the letter shapes, then shadow straight down
        m = m.convert("L").rotate(angle, resample=Image.BICUBIC, expand=True).point(lambda v: 255 if v > 127 else 0)
    # game-style shadow: the same letters in a dark shade of what's behind them, dropped mostly straight down
    fix = CONFIG["shadow_fix"]
    sh = ts["shadow_fixed"] if fix else ts["shadow"]
    sdx, sdy = round(sh[0] * cap), round(sh[1] * cap)
    pad = max(abs(sdx), abs(sdy)) + 4
    out = Image.new("RGBA", (m.width + 2 * pad, m.height + 2 * pad), (0, 0, 0, 0))
    if side == "top" and not fix:
        sdx, sdy = -sdx, -sdy                            # turned text: shadow falls toward its own baseline
    if fix:                                              # one light for the whole mat: felt-green, see-through
        shade = CONFIG["shadow"]["color"] + (round(255 * ts["shadow_fixed_alpha"]),)
    else:
        shade = ts["shadow_color"] + (255,)
    if CONFIG["light"] == "overhead":
        r = max(1, round(CONFIG["overhead"]["text_ring"] * cap))
        ring = m.convert("L").filter(ImageFilter.MaxFilter(2 * r + 1))
        pad = max(pad, r + 4)
        out = Image.new("RGBA", (m.width + 2 * pad, m.height + 2 * pad), (0, 0, 0, 0))
        out.paste(Image.new("RGBA", ring.size, CONFIG["shadow"]["color"] + (round(255 * CONFIG["overhead"]["text_alpha"]),)),
                  (pad, pad), ring)
    else:
        out.paste(Image.new("RGBA", m.size, shade), (pad + sdx, pad + sdy), m)
    out.paste(Image.new("RGBA", m.size, M2.rgba("paper")), (pad, pad), m)
    return out


def number_fx(n, side="bottom", scale=None, outline=False, shadow=True):
    if not FONTS[FONT][0].exists():
        rows = ["".join(M2.BOLD_DIGITS[ch][r] + " " for ch in str(n)).rstrip() for r in range(7)]
    else:
        rows = font_rows(str(n))
    return glyph_fx(rows, scale or FONTS[FONT][3], side, outline=outline, shadow=shadow)


def layer_seats_minimal(cv):
    seats = seats_bulged()
    L = Layer()
    for n, sx, sy, side in seats:
        tx, ty = M2.TANGENT[side]
        gx, gy = sx / G, sy / G
        M2.chip_ring(L, gx + tx * 44, gy + ty * 44, M2.SEAT_COLORS[n - 1], r_out=28, ring=6, inserts=8)
        M2.card_slots(L, gx - tx * 44, gy - ty * 44, side)
    L.paste(cv)
    for n, sx, sy, side in seats:
        tx, ty = M2.TANGENT[side]
        im = M2.number_img(n, scale=2)
        if M2.ROT[side] is not None:
            im = im.transpose(M2.ROT[side])
        V.put(cv, im, sx + tx * 44 * G, sy + ty * 44 * G)


def face_img(flip=False):
    """the opaque joker face with its stepped keyline (as borders2.face), optionally mirrored."""
    px = CONFIG["face"]["px"]
    im = V.sprite(V.FACE, px, trim=True)
    im.putalpha(im.getchannel("A").point(lambda v: 255 if v else 0))   # sheet stores this layer at 75% alpha
    ed = CONFIG["face"].get("edition")
    if ed:
        arr = np.array(im).astype(np.float32)
        on = arr[..., 3] > 0
        if ed == "negative":                                # Negative edition: inverted colours
            arr[on, :3] = 255 - arr[on, :3]
        elif ed in ("foil", "holo"):                        # diagonal sheen bands across the sprite
            yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
            band = np.sin((xx + yy) / (px * 5)) * 0.5 + 0.5
            if ed == "foil":
                tint = np.array([200, 220, 255], np.float32)
                arr[on, :3] = arr[on, :3] * (1 - 0.35 * band[on, None]) + tint * 0.35 * band[on, None]
            else:
                import colorsys
                hue = ((xx + yy) / (px * 40)) % 1.0
                rgb = np.stack(np.vectorize(lambda h: colorsys.hsv_to_rgb(h, 0.5, 1.0))(hue), -1) * 255
                arr[on, :3] = arr[on, :3] * 0.7 + rgb[on] * 0.3
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if flip:                                                # the far-side copy
        im = im.transpose(Image.FLIP_TOP_BOTTOM if CONFIG["face"]["mirror"] else Image.ROTATE_180)
    pad = px * 6
    big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    mask = big.getchannel("A").point(lambda v: 255 if v else 0)
    key = mask.filter(ImageFilter.MaxFilter(2 * px // 6 * 2 + 1))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    gl = CONFIG["face"].get("glow")
    if gl:                                                  # game-style glows (scoring glow / editions)
        import colorsys
        r = CONFIG["face"].get("glow_size", 4)
        cx_, cy_ = big.width / 2, big.height / 2
        for k, al in ((r, 0.22), (r * 2 / 3, 0.38), (r / 3, 0.6)):
            ring = mask.filter(ImageFilter.MaxFilter(2 * round(px * k) + 1))
            if gl == "rainbow":                             # polychrome: hue sweeps round the joker
                yy, xx = np.mgrid[0:big.height, 0:big.width]
                hue = (np.arctan2(yy - cy_, xx - cx_) / (2 * np.pi) + 0.5)
                rgb = np.zeros((big.height, big.width, 3), np.float32)
                for i, hv in enumerate(np.linspace(0, 1, 12, endpoint=False)):
                    band = (hue >= hv) & (hue < hv + 1 / 12)
                    rgb[band] = [v * 255 for v in colorsys.hsv_to_rgb(hv, 0.65, 1.0)]
                col = np.dstack([rgb, np.asarray(ring, np.float32) * al]).astype(np.uint8)
                out.alpha_composite(Image.fromarray(col))
            else:
                c = {"gold": "gold", "blue": "blue", "red": "red", "white": "paper"}[gl]
                layer = Image.new("RGBA", big.size, (0, 0, 0, 0))
                layer.paste(Image.new("RGBA", big.size, M2.rgba(c)[:3] + (round(255 * al),)), (0, 0), ring)
                out.alpha_composite(layer)
    hl = CONFIG["face"].get("halo", 0)
    if hl:                                                  # dark stepped glow behind the joker (pixel rings)
        for k, al in ((hl, 0.18), (hl * 2 / 3, 0.28), (hl / 3, 0.38)):
            ring = mask.filter(ImageFilter.MaxFilter(2 * round(px * k) + 1))
            layer = Image.new("RGBA", big.size, (0, 0, 0, 0))
            layer.paste(Image.new("RGBA", big.size, (8, 26, 20, round(255 * al))), (0, 0), ring)
            out.alpha_composite(layer)
    st = CONFIG["face"].get("sticker", 0)
    if st:                                                  # white sticker border outside the dark keyline
        ring = mask.filter(ImageFilter.MaxFilter(2 * round(px * st) + 1))
        out.paste(Image.new("RGBA", big.size, M2.rgba("paper")), (0, 0), ring)
        rim = ring.filter(ImageFilter.MaxFilter(2 * max(1, px // 6) + 1))   # thin dark edge round the sticker
        under = Image.new("RGBA", big.size, (0, 0, 0, 0))
        under.paste(Image.new("RGBA", big.size, M2.rgba("panel")), (0, 0), rim)
        under.alpha_composite(out)
        out = under
    out.paste(Image.new("RGBA", big.size, M2.rgba("panel")), (0, 0), key)
    out.alpha_composite(big)
    return out, im.width


def layer_spots(cv, y):
    """dealer button spot (ring + label), muck spot (outlined card box + label), table name line."""
    sp = CONFIG["spots"]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    ink = M2.rgba("paper", sp["alpha"])
    lw = sp["line"]
    dx, dy = W / 2 + sp["dealer"][0], y + sp["dealer"][1]
    r = sp["dealer_r"]
    d.ellipse([dx - r, dy - r, dx + r, dy + r], outline=ink, width=lw)
    mx, my = W / 2 + sp["muck"][0], y + sp["muck"][1]
    mw, mh = sp["muck_size"]
    d.rounded_rectangle([mx - mw / 2, my - mh / 2, mx + mw / 2, my + mh / 2], 36, outline=ink, width=lw)
    cv.alpha_composite(ov)
    V.put(cv, text_fx("D", "bottom", round(r * 0.9)), dx, dy)
    V.put(cv, text_fx("DEALER", "bottom", sp["label_cap"]), dx, dy + r + 40 + sp["label_cap"] / 2)
    V.put(cv, text_fx("MUCK", "bottom", sp["label_cap"]), mx, my)
    if sp.get("name"):
        V.put(cv, text_fx(sp["name"], "bottom", sp["name_cap"]), W / 2, y + sp["name_y"])


def again_badge(turned=False):
    """the game's "Again!" call-out: white bouncing letters with a straight-down shadow, over a tilted
    orange square tucked behind the middle of the word."""
    a = CONFIG["again"]
    txt = text_fx(a["text"], "top" if turned else "bottom", a["cap"], boil=a["boil"])
    sq = round(a["cap"] * a["square"])
    tile = Image.new("RGBA", (sq, sq), M2.rgba(a["square_color"]))
    tile = tile.rotate(a["square_tilt"], resample=Image.BICUBIC, expand=True)
    m = tile.width
    out = Image.new("RGBA", (txt.width + 2 * m, txt.height + 2 * m), (0, 0, 0, 0))
    sx, sy = a["square_at"]
    if turned:
        sx, sy = 1 - sx, 1 - sy
    out.alpha_composite(tile, (round(m + txt.width * sx - tile.width / 2), round(m + txt.height * sy - tile.height / 2)))
    out.alpha_composite(txt, (m, m))
    return out.crop(out.getbbox())


def layer_centre(cv, strong=None, flat=None, ghost=None):
    strong = strong if strong is not None else cv     # jokers: their own, darker shadow
    flat = flat if flat is not None else strong       # text: carries its own game-style shadow only
    ghost = ghost if ghost is not None else cv        # faded card backs
    c = CONFIG["centre"]
    cw = 71 * c["px"]
    row = 5 * cw + 4 * c["gap"]
    y = H / 2
    flip = False
    if CONFIG["face"]["layout"] == "middle":
        y = B2.face(cv)
    else:                                                   # [joker] [cards] [mirrored joker], one row
        for side in (-1, 1):
            img, fw = face_img(flip=side > 0)
            dr = CONFIG["face"].get("drop")
            if dr:                                          # flat game-style drop shadow, hard edged
                ddx, ddy, dal = dr
                pxf = CONFIG["face"]["px"]
                a = np.asarray(img.getchannel("A")) > 0
                sh = shift(a, round(side * ddx * pxf), round((-1 if CONFIG["centre_flip"] else 1) * ddy * pxf))
                sim = np.zeros(a.shape + (4,), np.uint8)
                sim[..., :3] = CONFIG["shadow"]["color"]
                sim[sh, 3] = round(255 * dal)
                sim = Image.fromarray(sim)
                sim.alpha_composite(img)
                img = sim
            dst = T(strong, "top" if side > 0 else "bottom") if CONFIG["face"].get("shadow", True) else flat
            V.put(dst, img, W / 2 + side * (row / 2 + CONFIG["face"]["gap"] + fw / 2), y)
        if CONFIG["spots"]["on"]:
            layer_spots(strong, y)
        t = CONFIG["centre_text"]
        flip = CONFIG["centre_flip"]                       # True: the centre reads from seats 1-2-3 (top)
        near, far = ("top", "bottom") if flip else ("bottom", "top")
        for key, side in (("bottom", near), ("top", far)):  # "bottom" = the reader's own line
            if t.get(key):
                im = text_fx(t[key], side, t["cap"])
                V.put(flat, im, W / 2, y + (1 if side == "bottom" else -1) * t["edge_y"])
    ids, tilts, lifts = list(c["ids"]), list(c["tilt"]), list(c["lift"])
    if flip:                                                # whole row turned 180 deg about the centre
        ids, tilts, lifts = ids[::-1], tilts[::-1], [-v for v in lifts[::-1]]
    xs = [W / 2 - row / 2 + cw / 2 + i * (cw + c["gap"]) for i in range(5)]
    for sid, deg, lift, x in zip(ids, tilts, lifts, xs):
        V.put(T(ghost, "top" if flip else "bottom"), tilted(sid, deg, px=c["px"], alpha=c["alpha"]), x, y + lift)
    sl = CONFIG["seal"]
    if sl["id"]:                                            # sticker on the river (the reader's last card)
        i = 0 if flip else 4
        im = Image.open(A1 / f"{sl['id']}.png").convert("RGBA")   # card-sized canvas, seal already in place
        if flip:
            im = im.transpose(Image.ROTATE_180)             # upright for seats 1-2-3
        im = im.rotate(tilts[i], resample=Image.NEAREST, expand=True)
        im = im.resize((round(im.width * c["px"]), round(im.height * c["px"])), Image.NEAREST)
        k = sl.get("alpha", c["alpha"])
        im.putalpha(im.getchannel("A").point(lambda v: int(v * k)))   # faded like the cards
        V.put(T(ghost, "top" if flip else "bottom"), im, xs[i], y + lifts[i])
    a = CONFIG["again"]
    if CONFIG["face"]["layout"] != "middle" and a["text"]:
        turned_inside = flip and CONFIG["shadow_fix"]
        g = again_badge(turned_inside)                      # upright from the reader's side
        i = 0 if flip else 4                                # the reader's right-most card
        top_edge = 99 * c["px"] / 2 + a["gap"] + g.height / 2
        if flip:
            if not turned_inside:
                g = g.rotate(180)
            V.put(flat, g, xs[i] + a["dx"] * -1, y + lifts[i] + top_edge)
        else:
            V.put(flat, g, xs[i] + a["dx"], y + lifts[i] - top_edge)
    ch = 99 * c["px"]

    if "deck" in EXTRAS:                                    # deck spot (booster pack) + discard (tarot)
        d = CONFIG["deck"]
        dw = 71 * d["px"]
        V.put(cv, tilted(d["pack"], d["tilt"][0], px=d["px"]), W / 2 - row / 2 - d["gap"] - dw / 2, y)
        V.put(cv, tilted(d["discard"], d["tilt"][1], px=d["px"]), W / 2 + row / 2 + d["gap"] + dw / 2, y)

    if "score" in EXTRAS:                                   # chips x mult panel as the pot
        L = Layer()
        bw, bh, gap = 64, 30, 34
        cy = (y + ch / 2 + 160) / G + bh / 2
        cxl, cxr = W / 2 / G - gap / 2 - bw / 2, W / 2 / G + gap / 2 + bw / 2
        for cx, col in ((cxl, "blue"), (cxr, "red")):
            L.dr.rounded_rectangle([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], 5, fill=M2.rgba(col))
        L.paste(cv)
        for cx in (cxl, cxr):
            V.put(cv, number_fx(0), cx * G, cy * G)
        V.put(cv, glyph_fx(X_GLYPH, 3), W / 2, cy * G)

    if "blinds" in EXTRAS:                                  # small / big blind betting spots
        b = CONFIG["blinds"]
        for sid, sx in zip(b["ids"], (-1, 1)):
            V.put(cv, V.sprite(sid, b["px"]), W / 2 + sx * b["dx"], b["y"])


SEATS = {"A": (layer_seats_jokers, "Joker card per seat + small numbered chip"),
         "B": (layer_seats_minimal, "Minimal: smaller chips + card slots")}


BAKED_DIR = {"bottom": (0, 1), "top": (0, -1), "left": (-1, 0), "right": (1, 0)}   # toward the reader


class _Sink:
    """stands in for a layer: composites onto a shared canvas and stamps that element's own shadow,
    falling toward its reader and fanning out sideways the further it sits from the middle of its side."""
    def __init__(self, canvas, shadow, alpha, side, fan=1.0):
        self.canvas, self.shadow, self.alpha, self.side, self.fan = canvas, shadow, alpha, side, fan

    def alpha_composite(self, im, dest=(0, 0)):
        self.canvas.alpha_composite(im, dest)
        o, spread = CONFIG["shadow"]["baked"], CONFIG["shadow"]["baked_spread"] * self.fan
        ux, uy = BAKED_DIR[self.side]
        x0, y0 = dest
        cx, cy = x0 + im.width / 2, y0 + im.height / 2
        along = (cx - W / 2) / (W / 2) if uy else (cy - H / 2) / (H / 2)    # -1 .. 1 along its side
        ox = round(ux * o + (along * spread * o if uy else 0))
        oy = round(uy * o + (along * spread * o if ux else 0))
        m = (np.asarray(im.getchannel("A")) > 0).astype(np.float32) * self.alpha
        X0, Y0 = x0 + ox, y0 + oy
        sx0, sy0 = max(0, -X0), max(0, -Y0)
        X1, Y1 = min(W, X0 + im.width), min(H, Y0 + im.height)
        if X1 <= max(0, X0) or Y1 <= max(0, Y0):
            return
        tgt = self.shadow[max(0, Y0):Y1, max(0, X0):X1]
        np.maximum(tgt, m[sy0:sy0 + tgt.shape[0], sx0:sx0 + tgt.shape[1]], out=tgt)


class _Group(dict):
    def __init__(self, shadow, alpha, fan=1.0):
        super().__init__()
        self.canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.shadow, self.alpha, self.fan = shadow, alpha, fan

    def __missing__(self, side):
        self[side] = _Sink(self.canvas, self.shadow, self.alpha, side, self.fan)
        return self[side]


def build_baked(cv, flat, variant, shadows=True):
    """sprite-style shadows: every element casts its own shadow toward its reader, fanned out by its
    position along that side (middle seat straight, outer seats angled outward)."""
    s = CONFIG["shadow"]
    a = np.zeros((H, W), np.float32)
    ghost_k = (CONFIG["glass"]["shadow"] if CONFIG["glass"]["on"] or CONFIG["glassy_backs"]["on"]
               else CONFIG["centre"]["alpha"])
    el, ghost, strong = (_Group(a, s["alpha"]), _Group(a, s["alpha"] * ghost_k, s["centre_fan"]),
                         _Group(a, s["alpha_strong"]))
    SEATS[variant][0](el)
    layer_centre(el, strong, flat, ghost)
    if shadows:
        sh = np.zeros((H, W, 4), np.uint8)
        sh[..., :3] = s["color"]
        sh[..., 3] = (a * 255).astype(np.uint8)
        cv.alpha_composite(Image.fromarray(sh))
    for g in (el, ghost, strong):
        cv.alpha_composite(g.canvas)


def equal_margins():
    """widen (or narrow) the play area so its edge sits as far from the trim at the left/right ends as it
    does at the top/bottom, measured on the finished (bulged) mat at the middle of each side."""
    import betline
    if not CONFIG.get("equal_margins"):
        return
    k = crt.CONFIG["curvature"] * (EFFECTS["crt"] / 0.70)
    inset = M2.BAND["depth"] * M2.BAND["scale"] / 2                # the line runs mid-band
    y0 = betline.Y0 // G + inset
    target = crt.forward(W / 2, y0 * G, W, H, k)[1]                 # top margin after the bulge
    x = target
    for _ in range(30):                                            # pre-bulge x that lands on it
        x += target - crt.forward(x, H / 2, W, H, k)[0]
    betline.X0 = round((x / G - inset) * G) + round(CONFIG.get("end_extra_cm", 0) * 59.06)   # deeper end rails
    betline.X1 = W - betline.X0


def build(variant, effect=True):
    """pipeline:
       1. flat base: background + soft scanlines, then the betting band drawn normally on top
       2. fisheye over that whole base image (bilinear)
       3. game elements on top, flat: seats, joker face, centre cards"""
    equal_margins()
    fx = EFFECTS
    c = fx["crt"] / 0.70 if effect else 0          # 70% = the look we tuned; scales every CRT part
    base = layer_background().convert("RGB")
    glob = c and fx["crt_global"]
    if c and not glob:                                 # background-only CRT
        base = crt.scanlines(base, strength=c)
        base = crt.shadow_mask(base, strength=0.04 * c)
    base = base.convert("RGBA")
    layer_band(base, bulge=False)
    warp_all = c and fx.get("fisheye_global")
    if warp_all:                                       # everything is drawn flat, then bulged together
        cv = base.copy()
    elif c:
        k = crt.CONFIG["curvature"] * c
        cv = (crt.fisheye(base, k) if fx["pixel_smoothing"] else crt.warp(base.convert("RGB"), k)).convert("RGBA")
    else:
        cv = base
    # game elements on their own layer, casting one shared hard drop shadow (light from top-left)
    el = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    SEATS[variant][0](el)
    flat = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if CONFIG["light"] == "baked":
        build_baked(cv, flat, variant, fx["shadows"])
        el = strong = ghost = None
    else:
        strong = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ghost = Image.new("RGBA", (W, H), (0, 0, 0, 0)) if CONFIG["shadow_fix"] else el
        layer_centre(el, strong, flat, ghost)
    if fx["shadows"] and el is not None:
        s = CONFIG["shadow"]
        dx, dy = s["offset"]
        # shape-based: anything drawn casts the same full shadow, however faded it is itself
        layers = [(el, s["alpha"]), (strong, s["alpha_strong"])]
        if ghost is not el:                            # a 45%-opaque card casts a 45%-strength shadow
            layers.append((ghost, s["alpha"] * CONFIG["centre"]["alpha"]))
        for layer, alpha in layers:
            if CONFIG["light"] == "overhead":
                cv.alpha_composite(halo(layer, alpha))
                continue
            a = (np.asarray(layer.getchannel("A")) > 0).astype(np.float32) * 255 * alpha
            sh = np.zeros((H, W, 4), np.uint8)
            sh[..., :3] = s["color"]
            sh[..., 3] = shift(a, dx, dy).astype(np.uint8)
            cv.alpha_composite(Image.fromarray(sh))
    if el is not None:
        cv.alpha_composite(el)
        if ghost is not el:
            cv.alpha_composite(ghost)
        cv.alpha_composite(strong)
    cv.alpha_composite(flat)
    if warp_all:
        P = 420                                        # the corners sample up to ~320 px past the edge
        padded = Image.fromarray(np.pad(np.asarray(base), ((P, P), (P, P), (0, 0)), mode="reflect"))
        for hook in PAD_HOOKS:
            hook(padded, P)
        padded.paste(cv, (P, P))
        cv = crt.fisheye_padded(padded, P, W, H, crt.CONFIG["curvature"] * c).convert("RGBA")
    out = cv.convert("RGB")
    if glob:                                           # CRT over everything: cards, chips and text too
        out = crt.scanlines_bent(out, strength=c, k=crt.CONFIG["curvature"] * c)
        if fx.get("shadow_mask", True):
            out = crt.shadow_mask(out, strength=0.04 * c)
    if c and fx["bloom"]:
        out = crt.bloom(out, strength=0.28 * c)
    return out


def safe_report():
    """seats are flat now: closest seat element (joker card / chip, generous box) to the canvas edge."""
    seats = seats_bulged()
    worst = 1e9
    for n, sx, sy, side in seats:
        along, across = 700, 330
        hw, hh = (along, across) if side in ("top", "bottom") else (across, along)
        worst = min(worst, sx - hw, sy - hh, W - sx - hw, H - sy - hh)
    return worst


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    a = sys.argv[1:]
    if a[:1] == ["final"]:
        v = a[1] if len(a) > 1 else "A"
        build(v).save(OUT / f"poker-mat_{v}_162x91cm_150dpi.png", dpi=(150, 150))
        return
    previews = []
    for v, (_, label) in SEATS.items():
        img = build(v)
        prev = img.resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        dr, k = ImageDraw.Draw(prev), 1600 / W
        dr.rectangle([V.SAFE * k, V.SAFE * k, (W - V.SAFE) * k, (H - V.SAFE) * k], outline=(60, 255, 140), width=1)
        prev.save(OUT / f"{v}.png")
        previews.append((f"{v}. {label}", prev))
        if v == "A":
            img.crop((W // 2 - 1500, H // 2 - 300, W // 2 + 1500, H // 2 + 700)).save(OUT / "centre_closeup.png")
            img.crop((W // 2 - 1700, 120, W // 2 - 300, 1050)).save(OUT / "seat_closeup.png")
            img.crop((0, 0, 1700, 1300)).save(OUT / "corner_closeup.png")
        print("built", v)
    M2.grid(previews, OUT / "compare.png")
    print("closest seat corner to edge after bulge:", round(safe_report()), f"px (needs >= {V.SAFE})")


if __name__ == "__main__":
    main()
