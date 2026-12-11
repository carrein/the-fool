"""Round 5 on the chosen design (spiral bg, blue chip-edge band, opaque joker face, faded rainbow backs).

  1. band variants  -> mat2/bands.png     (suits instead of / mixed with the white squares, corner medallions)
  2. 10-seat zones  -> mat2/seats.png     (3 per long side, 2 per end; four ways to separate them)

  python mat2.py               both sheets (+ per-variant 1600 px previews in mat2/)
  python mat2.py band 4        one band variant at print size  -> mat2/band04_full.png
  python mat2.py seat 2        one seat variant at print size  -> mat2/seat02_full.png
Seat numbers use a 5x7 pixel digit font defined below (drawn here, not taken from the game).
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import variants as V
import borders as B
import borders2 as B2
import mat as M1
from betline import Layer, grid_box

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
OUT = HERE / "out" / "mat2"
W, H, G = V.W, V.H, V.UI["grid"]
P = B2.P
BAND = dict(M1.CONFIG["band"])
SUITS = ["ui_r03c03", "ui_r03c00", "ui_r03c02", "ui_r03c01"]          # ♠ ♥ ♣ ♦ (high-contrast set)


def rgba(name, a=255):
    return P[name][:3] + (a,)


# ============================================================ band
def band_geometry():
    x0, y0, x1, y1 = grid_box()
    R, t, per_target = BAND["radius"], BAND["depth"] * BAND["scale"], BAND["period"] * BAND["scale"]
    cx0, cy0, cx1, cy1 = x0 + R, y0 + R, x1 - R, y1 - R
    slots = []                                   # (drawn x, drawn y, side)
    for length, a, b, side in ((cx1 - cx0, cx0, None, "top"), (cx1 - cx0, cx0, None, "bottom"),
                               (cy1 - cy0, cy0, None, "left"), (cy1 - cy0, cy0, None, "right")):
        n = max(1, round(length / per_target))
        per = length / n
        for i in range(n):
            p = a + (i + .5) * per
            if side == "top":
                slots.append((p, y0 + t / 2, side))
            elif side == "bottom":
                slots.append((p, y1 - t / 2, side))
            elif side == "left":
                slots.append((x0 + t / 2, p, side))
            else:
                slots.append((x1 - t / 2, p, side))
    rc = R - t / 2
    corners = [(cx0 - rc * .7071, cy0 - rc * .7071), (cx1 + rc * .7071, cy0 - rc * .7071),
               (cx1 + rc * .7071, cy1 + rc * .7071), (cx0 - rc * .7071, cy1 + rc * .7071)]
    return slots, corners


def band_base(cv, insert_w):
    cfg = dict(BAND, insert=insert_w)
    L = Layer()
    M1.rounded_band(L, cfg["depth"], cfg["radius"], cfg["period"], M1.chip_edge(cfg) if insert_w else M1.chip_edge(dict(cfg, insert=0.0001)),
                    k=cfg["scale"], shadow=P[cfg["shadow"]], drop=cfg["shadow_drop"])
    return L


def white(sid):
    im = V.sprite(sid, G, trim=False)
    a = im.getchannel("A")
    out = Image.new("RGBA", im.size, rgba("paper"))
    out.putalpha(a)
    return out


ROT = {"top": V.R180, "bottom": None, "left": V.R270, "right": V.R90}


def place_drawn(cv, im, x, y, side=None):
    if side and ROT[side] is not None:
        im = im.transpose(ROT[side])
    V.put(cv, im, x * G, y * G)


def medallions(cv, L, colored=True):
    _, corners = band_geometry()
    for i, (x, y) in enumerate(corners):
        r = 15
        L.dr.ellipse([x - r, y - r + 3, x + r, y + r + 3], fill=rgba("ink"))
        L.dr.ellipse([x - r, y - r, x + r, y + r], fill=rgba("paper"), outline=rgba("panel"), width=2)
    return corners


def band_variant(cv, v):
    """draw band variant v (1-based) onto cv."""
    slots, _ = band_geometry()
    if v == 1:                                       # current: white squares
        L = band_base(cv, BAND["insert"]); L.paste(cv)
    elif v == 2:                                     # white suit silhouettes cycling
        L = band_base(cv, 0); L.paste(cv)
        for i, (x, y, side) in enumerate(slots):
            place_drawn(cv, white(SUITS[i % 4]), x, y, side)
    elif v == 3:                                     # coloured suits cycling
        L = band_base(cv, 0); L.paste(cv)
        for i, (x, y, side) in enumerate(slots):
            place_drawn(cv, V.sprite(SUITS[i % 4], G), x, y, side)
    elif v == 4:                                     # white squares alternating with white suits
        L = band_base(cv, 0)
        sq = BAND["insert"] * BAND["scale"]
        for i, (x, y, side) in enumerate(slots):
            if i % 2 == 0:
                L.dr.rectangle([round(x - sq / 2), round(y - sq / 2), round(x + sq / 2) - 1, round(y + sq / 2) - 1], fill=rgba("paper"))
        L.paste(cv)
        for i, (x, y, side) in enumerate(slots):
            if i % 2:
                place_drawn(cv, white(SUITS[(i // 2) % 4]), x, y, side)
    elif v == 5:                                     # squares + corner medallions with coloured suits
        L = band_base(cv, BAND["insert"])
        corners = medallions(cv, L)
        L.paste(cv)
        for i, (x, y) in enumerate(corners):
            place_drawn(cv, V.sprite(SUITS[i], G), x, y)
    elif v == 6:                                     # white suits + corner medallions
        L = band_base(cv, 0)
        corners = medallions(cv, L)
        L.paste(cv)
        for i, (x, y, side) in enumerate(slots):
            place_drawn(cv, white(SUITS[i % 4]), x, y, side)
        for i, (x, y) in enumerate(corners):
            place_drawn(cv, V.sprite(SUITS[i], G), x, y)


BANDS = ["White squares (current)", "White suits", "Coloured suits", "Squares alternating with white suits",
         "Squares + corner medallions", "White suits + corner medallions"]


# ============================================================ seats
DIGITS = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}
BOLD_DIGITS = {      # 6x7, two-pixel strokes
    "0": [" #### ", "##  ##", "##  ##", "##  ##", "##  ##", "##  ##", " #### "],
    "1": ["  ##  ", " ###  ", "  ##  ", "  ##  ", "  ##  ", "  ##  ", " #### "],
    "2": [" #### ", "##  ##", "    ##", "   ## ", "  ##  ", " ##   ", "######"],
    "3": ["##### ", "    ##", "    ##", " #### ", "    ##", "    ##", "##### "],
    "4": ["   ## ", "  ### ", " # ## ", "#  ## ", "######", "   ## ", "   ## "],
    "5": ["######", "##    ", "##### ", "    ##", "    ##", "##  ##", " #### "],
    "6": ["  ### ", " ##   ", "##    ", "##### ", "##  ##", "##  ##", " #### "],
    "7": ["######", "    ##", "   ## ", "  ##  ", "  ##  ", "  ##  ", "  ##  "],
    "8": [" #### ", "##  ##", "##  ##", " #### ", "##  ##", "##  ##", " #### "],
    "9": [" #### ", "##  ##", "##  ##", " #####", "    ##", "   ## ", " ###  "],
}
SEAT_COLORS = ["red", "orange", "gold", "green", "blue", "purple", "pink", "steel", "slate", "table_light"]


def number_img(n, scale=3, bold=False):
    """pixel digits at `scale` drawn px per font px, cream with a 1-px dark keyline. returns canvas-size image.
    bold: use the 6x7 two-pixel-stroke set."""
    s = str(n)
    font, on = (BOLD_DIGITS, "#") if bold else (DIGITS, "1")
    gw_glyph = len(font["0"][0])
    adv = gw_glyph + 1
    gw = len(s) * adv - 1 + 2
    gh = 7 + 2
    small = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    px = small.load()
    for k, ch in enumerate(s):
        for r, row in enumerate(font[ch]):
            for c, bit in enumerate(row):
                if bit == on:
                    px[1 + k * adv + c, 1 + r] = rgba("cream")
    a = np.asarray(small)[..., 3] > 0
    key = np.zeros_like(a)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            key |= np.roll(np.roll(a, dy, 0), dx, 1)
    arr = np.asarray(small).copy()
    arr[key & ~a] = rgba("panel")
    img = Image.fromarray(arr)
    return img.resize((gw * scale * G, gh * scale * G), Image.NEAREST)


def seat_layout():
    """10 seats: (number, centre canvas x, y, side). clockwise from top-left. plus zone polygons (canvas px)."""
    x0, y0, x1, y1 = (v * G for v in grid_box())
    m = V.SAFE + 3
    xa, xb = x0 + (x1 - x0) / 3, x0 + 2 * (x1 - x0) / 3
    ym = H / 2
    ty, by = (m + y0) / 2, (y1 + H - m) / 2
    lx, rx = (m + x0) / 2, (x1 + W - m) / 2
    seats = [(1, (x0 + xa) / 2, ty, "top"), (2, W / 2, ty, "top"), (3, (xb + x1) / 2, ty, "top"),
             (4, rx, (y0 + ym) / 2, "right"), (5, rx, (ym + y1) / 2, "right"),
             (6, (xb + x1) / 2, by, "bottom"), (7, W / 2, by, "bottom"), (8, (x0 + xa) / 2, by, "bottom"),
             (9, lx, (ym + y1) / 2, "left"), (10, lx, (y0 + ym) / 2, "left")]
    zones = {
        1: [(m, m), (xa, m), (xa, y0), (x0, y0)], 2: [(xa, m), (xb, m), (xb, y0), (xa, y0)],
        3: [(xb, m), (W - m, m), (x1, y0), (xb, y0)],
        4: [(W - m, m), (W - m, ym), (x1, ym), (x1, y0)], 5: [(x1, ym), (W - m, ym), (W - m, H - m), (x1, y1)],
        6: [(xb, y1), (x1, y1), (W - m, H - m), (xb, H - m)], 7: [(xa, y1), (xb, y1), (xb, H - m), (xa, H - m)],
        8: [(x0, y1), (xa, y1), (xa, H - m), (m, H - m)],
        9: [(m, ym), (x0, ym), (x0, y1), (m, H - m)], 10: [(m, m), (x0, y0), (x0, ym), (m, ym)],
    }
    spokes = [((xa, y0), (xa, m)), ((xb, y0), (xb, m)), ((xa, y1), (xa, H - m)), ((xb, y1), (xb, H - m)),
              ((x0, ym), (m, ym)), ((x1, ym), (W - m, ym)),
              ((x0, y0), (m, m)), ((x1, y0), (W - m, m)), ((x1, y1), (W - m, H - m)), ((x0, y1), (m, H - m))]
    return seats, zones, spokes, m


TANGENT = {"bottom": (1, 0), "top": (-1, 0), "left": (0, 1), "right": (0, -1)}
SEAT_OFF = 52            # drawn px from seat centre to the chip ring / card pair centres


def chip_ring(L, cx, cy, color, r_out=34, ring=7, inserts=8):
    """drawn-px chip: coloured ring with white inserts, dark rim, translucent dark centre."""
    ys, xs = np.mgrid[0:L.im.size[1], 0:L.im.size[0]]
    x0, x1 = int(cx - r_out - 2), int(cx + r_out + 3)
    y0, y1 = int(cy - r_out - 2), int(cy + r_out + 3)
    sub_x, sub_y = xs[y0:y1, x0:x1] + .5 - cx, ys[y0:y1, x0:x1] + .5 - cy
    r = np.hypot(sub_x, sub_y)
    ang = (np.degrees(np.arctan2(sub_y, sub_x)) + 360 + 90 / inserts) % (360 / inserts)
    arr = np.zeros(sub_x.shape + (4,), np.uint8)
    arr[(r <= r_out - ring)] = rgba("panel", 150)
    band_m = (r <= r_out) & (r > r_out - ring)
    arr[band_m] = rgba(color)
    arr[band_m & (ang < 360 / inserts * .38) & (r > r_out - ring + 1) & (r <= r_out - 1)] = rgba("paper")
    arr[(r <= r_out) & (r > r_out - 1.2)] = rgba("panel")
    arr[(r <= r_out - ring + 1) & (r > r_out - ring)] = rgba("panel")
    L.im.alpha_composite(Image.fromarray(arr), (x0, y0))


def card_slots(L, cx, cy, side, color=("cream", 200)):
    cw, ch = 64, 90                                     # drawn px (1 mm each) -> 6.4 x 9.0 cm, a real card
    if side in ("left", "right"):
        cw, ch = ch, cw
    tx, ty = TANGENT[side]
    for k, off in enumerate((-12, 12)):
        x, y = cx + tx * off, cy + ty * off
        L.dr.rounded_rectangle([x - cw / 2, y - ch / 2, x + cw / 2, y + ch / 2], 4, outline=rgba(*color), width=2)


def seat_contents(cv, L, seats, plaques=False):
    """chip ring (+ number) and two hole-card slots per seat, laid out along the seat's tangent."""
    for n, sx, sy, side in seats:
        tx, ty = TANGENT[side]
        gx, gy = sx / G, sy / G
        chip = (gx + tx * SEAT_OFF, gy + ty * SEAT_OFF)
        cards = (gx - tx * SEAT_OFF, gy - ty * SEAT_OFF)
        if plaques:
            w, h = (230, 116) if side in ("top", "bottom") else (116, 230)
            L.dr.rounded_rectangle([gx - w / 2, gy - h / 2 + 3, gx + w / 2, gy + h / 2 + 3], 10, fill=rgba("ink", 230))
            L.dr.rounded_rectangle([gx - w / 2, gy - h / 2, gx + w / 2, gy + h / 2], 10, fill=rgba("panel", 235))
        chip_ring(L, *chip, SEAT_COLORS[n - 1], r_out=42, ring=9, inserts=8)
        card_slots(L, *cards, side)
    L.paste(cv)
    for n, sx, sy, side in seats:
        tx, ty = TANGENT[side]
        im = number_img(n)
        if ROT[side] is not None:
            im = im.transpose(ROT[side])
        V.put(cv, im, sx + tx * SEAT_OFF * G, sy + ty * SEAT_OFF * G)


def seat_variant(cv, v):
    seats, zones, spokes, m = seat_layout()
    L = Layer()
    g = lambda pts: [(x / G, y / G) for x, y in pts]
    if v == 1:        # spokes like a classic layout, chip-edge styled: slate line with a cream core
        for a, b in spokes:
            L.dr.line(g([a, b]), fill=rgba("panel"), width=6)
            L.dr.line(g([a, b]), fill=rgba("cream"), width=2)
        L.dr.rounded_rectangle([m / G, m / G, (W - m) / G, (H - m) / G], 20, outline=rgba("panel"), width=6)
        L.dr.rounded_rectangle([m / G, m / G, (W - m) / G, (H - m) / G], 20, outline=rgba("cream"), width=2)
        seat_contents(cv, L, seats)
    elif v == 2:      # each player's zone tinted in their colour, separated by gaps (no lines)
        tint = Layer()
        for n, pts in zones.items():
            gp = g(pts)
            cx = sum(p[0] for p in gp) / len(gp); cy = sum(p[1] for p in gp) / len(gp)
            shrunk = [(cx + (x - cx) * .94, cy + (y - cy) * .9) for x, y in gp]
            tint.dr.polygon(shrunk, fill=rgba(SEAT_COLORS[n - 1], 55))
        tint.paste(cv)
        seat_contents(cv, L, seats)
    elif v == 3:      # floating game-style plaques, no dividers
        seat_contents(cv, L, seats, plaques=True)
    elif v == 4:      # minimal: just chip rings + slots
        seat_contents(cv, L, seats)


SEATS = ["Spokes + outer frame (classic, chip-edge styled)", "Colour-tinted zones, no lines",
         "Floating game-style plaques", "Minimal: chip ring + slots only"]


# ============================================================ render
def base(cv):
    y = B2.face(cv)
    centre = dict((n, fn) for n, fn, _ in B.CENTRES)["ghost_rainbow"]
    cv.alpha_composite(B.shift_cards_to(centre, y))


def render(kind, v, band_v=1):
    cv = V.background("spiral")
    if kind == "band":
        band_variant(cv, v)
    else:
        seat_variant(cv, v)
        band_variant(cv, band_v)
    base(cv)
    return cv.convert("RGB")


def grid(items, path):
    tw, th, pad, lab = 800, 449, 12, 34
    rows = (len(items) + 1) // 2
    sh = Image.new("RGB", (2 * (tw + pad) + pad, rows * (th + lab + pad) + pad), (24, 24, 28))
    dr = ImageDraw.Draw(sh)
    for n, (label, img) in enumerate(items):
        x, y = pad + (n % 2) * (tw + pad), pad + (n // 2) * (th + lab + pad)
        dr.text((x, y + 8), label, fill=(235, 235, 235), font_size=20)
        sh.paste(img.resize((tw, th), Image.LANCZOS), (x, y + lab))
    sh.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    a = sys.argv[1:]
    if len(a) == 2:
        kind, v = a[0], int(a[1])
        img = render(kind, v)
        img.save(OUT / f"{kind}{v:02d}_full.png", dpi=(150, 150))
        img.resize((1600, round(H * 1600 / W)), Image.LANCZOS).save(OUT / f"{kind}{v:02d}.png")
        return
    for kind, labels, sheet in (("band", BANDS, "bands.png"), ("seat", SEATS, "seats.png")):
        items = []
        for v, label in enumerate(labels, start=1):
            img = render(kind, v).resize((1600, round(H * 1600 / W)), Image.LANCZOS)
            img.save(OUT / f"{kind}{v:02d}.png")
            items.append((f"{v}. {label}", img))
            print(kind, v)
        grid(items, OUT / sheet)


if __name__ == "__main__":
    main()
