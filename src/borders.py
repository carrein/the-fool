"""Round 3 exploration on variant 2: patterned borders, and alternative centre cards.

Borders are original pixel patterns drawn on the 6 px grid (1 drawn px = 6 canvas px). Band patterns are
defined as f(s, d): s = distance along the frame, d = depth into the band; corners get suit blocks.
Centre treatments use other card backs / enhancement cards from the sheets, or drawn slots.

  python borders.py           -> borders/overview.png + centres/overview.png (+ per-design previews)
  python borders.py b 4       -> border 4 only, plus borders/b04_full.png at print size
  python borders.py c 3       -> centre 3 only, plus centres/c03_full.png
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import variants as V
from betline import Layer, grid_box, X0, X1, Y0, Y1, FACE_GAP

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
W, H, G = V.W, V.H, V.UI["grid"]

C = {
    "cream": (240, 234, 214, 255), "slate": (58, 70, 72, 255), "shadow": (28, 36, 38, 255),
    "red": (254, 95, 85, 255), "blue": (0, 157, 255, 255), "gold": (253, 162, 0, 255),
    "dim": (110, 70, 20, 255), "pink": (255, 90, 190, 255), "cyan": (80, 230, 255, 255),
}
SUITS = {"tl": "ui_r03c03", "tr": "ui_r03c00", "bl": "ui_r03c01", "br": "ui_r03c02"}


# ---------------------------------------------------------------- band engine
PATTERN_SCALE = 2      # each pattern pixel = 2x2 drawn px = 12x12 canvas px


def band(L, t, pattern, shadow=True, corner_blocks=True, k=PATTERN_SCALE):
    """paint pattern(s, d) -> (idx array, palette) into a frame band of depth t*k inside the betting box."""
    t0, t = t, t * k
    x0, y0, x1, y1 = grid_box()
    hh, ww = L.im.size[1], L.im.size[0]
    ys, xs = np.mgrid[0:hh, 0:ww]
    dist = np.stack([xs - x0, x1 - xs, ys - y0, y1 - ys])
    d = dist.min(0)
    edge = dist.argmin(0)
    inb = (d >= 0) & (d < t)
    s = np.where(edge >= 2, xs - x0, ys - y0)          # top/bottom run along x, left/right along y
    idx, pal = pattern(s // k, d // k, t0)
    rgba = np.zeros((hh, ww, 4), np.uint8)
    for k, col in enumerate(pal, start=1):
        rgba[inb & (idx == k)] = col
    if shadow:
        sh = np.zeros_like(rgba)
        m = rgba[..., 3] > 0
        sh[3:][m[:-3]] = C["shadow"]
        L.im.alpha_composite(Image.fromarray(sh, "RGBA"))
    L.im.alpha_composite(Image.fromarray(rgba, "RGBA"))
    if corner_blocks:
        for cx, cy in ((x0, y0), (x1 - t + 1, y0), (x0, y1 - t + 1), (x1 - t + 1, y1 - t + 1)):
            L.dr.rectangle([cx - 2, cy - 2, cx + t + 1, cy + t + 1], fill=C["slate"], outline=C["cream"], width=1)
    return t


def corner_suits(cv, t):
    """suit icons centred in the corner blocks."""
    x0, y0, x1, y1 = grid_box()
    spots = {"tl": (x0, y0), "tr": (x1 - t + 1, y0), "bl": (x0, y1 - t + 1), "br": (x1 - t + 1, y1 - t + 1)}
    for k, (cx, cy) in spots.items():
        im = V.sprite(SUITS[k], 6 * max(1, (t - 4) // 16), trim=True)
        V.put(cv, im, (cx + t / 2) * G, (cy + t / 2) * G)


# ---------------------------------------------------------------- patterns  (s, d, t) -> idx, palette
def p_checker(s, d, t):
    return 1 + ((s // 6 + d // 6) % 2), [C["cream"], C["slate"]]


def p_chevron(s, d, t):
    return 1 + ((s + np.abs(d - t // 2)) // 4) % 2, [C["red"], C["cream"]]


def p_harlequin(s, d, t):
    u = (s % 16) - 8
    v = d - (t - 1) / 2
    inside = np.abs(u) / 8 + np.abs(v) / (t / 2) <= 1
    which = (s // 16) % 3
    idx = np.where(inside, 2 + which, 1)
    return idx, [C["slate"], C["red"], C["blue"], C["gold"]]


def p_marquee(s, d, t):
    c = (s // 12) * 12 + 6
    r = np.hypot(s - c, d - (t - 1) / 2)
    lit = (s // 12) % 2 == 0
    idx = np.ones_like(s)
    idx = np.where((d == 0) | (d == t - 1), 2, idx)
    idx = np.where(r <= 3.2, np.where(lit, 3, 4), idx)
    return idx, [C["slate"], C["cream"], C["gold"], C["dim"]]


def p_lace(s, d, t):
    c = (s // 12) * 12 + 6
    r = np.hypot(s - c, d - 1)
    idx = np.zeros_like(s)
    idx = np.where((r >= 4) & (r <= 6), 1, idx)
    idx = np.where(d <= 1, 1, idx)
    idx = np.where((r < 2), 1, idx)
    return idx, [C["cream"]]


def p_rope(s, d, t):
    m = (t - 1) / 2
    ph = 2 * np.pi * s / 24
    y1, y2 = m + (m - 2) * np.sin(ph), m - (m - 2) * np.sin(ph)
    a, b = np.abs(d - y1) <= 1.6, np.abs(d - y2) <= 1.6
    front_a = np.cos(ph) > 0
    idx = np.zeros_like(s)
    idx = np.where(b, 2, idx)
    idx = np.where(a & (front_a | ~b), 1, idx)
    return idx, [C["cream"], C["gold"]]


def p_chain(s, d, t):
    u = s % 24
    ring = ((u >= 1) & (u <= 15)) & ((d >= 1) & (d <= t - 2))
    edge = ring & ((u <= 2) | (u >= 14) | (d <= 2) | (d >= t - 3))
    bar = (u >= 12) & (u <= 28 - 24 + 24) & (np.abs(d - (t - 1) / 2) <= 1)
    bar = ((u >= 12) | (u <= 4)) & (np.abs(d - (t - 1) / 2) <= 1)
    idx = np.where(edge, 1, np.where(bar, 2, 0))
    return idx, [C["cream"], C["gold"]]


def p_ticket(s, d, t):
    holes = (np.hypot((s % 8) - 4, d - (t - 3)) <= 1.6)
    dash = (d == 3) & ((s // 3) % 2 == 0)
    idx = np.where(holes, 0, np.where(dash, 2, 1))
    return idx, [C["red"], C["cream"]]


# ---------------------------------------------------------------- the borders
def b_checker(cv, L):   return band(L, 12, p_checker)
def b_chevron(cv, L):   return band(L, 12, p_chevron)
def b_harlequin(cv, L): return band(L, 14, p_harlequin)
def b_marquee(cv, L):   return band(L, 14, p_marquee)
def b_lace(cv, L):      return band(L, 8, p_lace, shadow=False)
def b_rope(cv, L):      return band(L, 12, p_rope)
def b_chain(cv, L):     return band(L, 12, p_chain)
def b_ticket(cv, L):    return band(L, 14, p_ticket)


def b_neon(cv, L):
    b = grid_box()
    for inset, col in ((0, "pink"), (10, "cyan")):
        bb = [b[0] + inset, b[1] + inset, b[2] - inset, b[3] - inset]
        r = 20 - inset
        for w, a in ((9, 35), (6, 70), (2, 255)):
            c = C[col][:3] + (a,)
            L.dr.rounded_rectangle([bb[0] - w // 2, bb[1] - w // 2, bb[2] + w // 2, bb[3] + w // 2], r + w // 2,
                                   outline=c, width=w)
    return 0


def b_deco(cv, L):
    x0, y0, x1, y1 = grid_box()
    col = C["gold"]
    for k, inset in enumerate((0, 4, 8)):
        st = 10 + k * 4          # stepped corner notch grows inward
        a, b, c, e = x0 + inset, y0 + inset, x1 - inset, y1 - inset
        pts = [(a + st, b), (c - st, b), (c - st, b + st // 2), (c - st // 2, b + st // 2), (c - st // 2, b + st),
               (c, b + st), (c, e - st), (c - st // 2, e - st), (c - st // 2, e - st // 2), (c - st, e - st // 2),
               (c - st, e), (a + st, e), (a + st, e - st // 2), (a + st // 2, e - st // 2), (a + st // 2, e - st),
               (a, e - st), (a, b + st), (a + st // 2, b + st), (a + st // 2, b + st // 2), (a + st, b + st // 2), (a + st, b)]
        L.dr.line(pts, fill=col, width=1 if k else 2)
    for cx, cy, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        for ang in (20, 35, 50, 65):
            r = math.radians(ang)
            L.dr.line([(cx + sx * 20, cy + sy * 20), (cx + sx * (20 + 38 * math.cos(r)), cy + sy * (20 + 38 * math.sin(r)))],
                      fill=col, width=1)
    return 0


def b_stacks(cv, L):
    """thin cream frame + a fanned-out stack of four card backs (offset, not rotated) on each corner."""
    L.dr.rectangle(grid_box(), outline=C["cream"], width=2)
    L.dr.rectangle(grid_box(5), outline=C["cream"], width=1)
    return 0


def after_stacks(cv):
    decks = ["back_r02c03", "back_r02c00", "back_r02c01", "back_r00c00"]
    step = 48
    for cx, cy, sx, sy in ((X0, Y0, 1, 1), (X1, Y0, -1, 1), (X0, Y1, 1, -1), (X1, Y1, -1, -1)):
        for k, sid in enumerate(decks):
            im = V.sprite(sid, 6, V.R180 if sy == 1 else None)
            V.put(cv, im, cx + sx * (k * step - 60), cy + sy * (k * step - 60))


BORDERS = [
    ("checker", b_checker, "Checkerboard band"),
    ("chevron", b_chevron, "Chevron stripes"),
    ("harlequin", b_harlequin, "Jester diamonds"),
    ("marquee", b_marquee, "Marquee bulbs"),
    ("lace", b_lace, "Lace scallops"),
    ("rope", b_rope, "Braided rope"),
    ("chain", b_chain, "Chain links"),
    ("ticket", b_ticket, "Ticket perforations"),
    ("neon", b_neon, "Double neon tube"),
    ("deco", b_deco, "Art-deco steps + sunbursts"),
    ("stacks", b_stacks, "Card stacks on the corners"),
]


# ---------------------------------------------------------------- centre treatments
def faded(sid, a):
    im = V.sprite(sid, 6)
    al = np.asarray(im)[..., 3].astype(np.float32) * a
    im.putalpha(Image.fromarray(al.astype(np.uint8)))
    return im


def slots(cv, fill=None, outline=None):
    L = Layer()
    cw, ch = 71, 95
    row = 5 * cw + 4 * 10
    top = (H / 2) / G - ch / 2
    left = (W / 2) / G - row / 2
    for i in range(5):
        x = left + i * (cw + 10)
        if fill:
            L.dr.rounded_rectangle([x, top + 3, x + cw, top + ch + 3], 6, fill=C["shadow"][:3] + (120,))
            L.dr.rounded_rectangle([x, top, x + cw, top + ch], 6, fill=fill)
        if outline:
            L.dr.rounded_rectangle([x, top, x + cw, top + ch], 6, outline=outline, width=2)
            L.dr.rounded_rectangle([x + 5, top + 5, x + cw - 5, top + ch - 5], 3, outline=outline, width=1)
    L.paste(cv)


def row_of(cv, ims):
    cw = ims[0].width
    row = 5 * cw + 4 * 60
    top_face = None
    for i, im in enumerate(ims):
        V.put(cv, im, W / 2 - row / 2 + cw / 2 + i * (cw + 60), H / 2)


CENTRES = [
    ("red_backs", lambda cv: row_of(cv, [V.sprite("back_r00c00", 6)] * 5), "Red backs (current)"),
    ("black_backs", lambda cv: row_of(cv, [V.sprite("back_r02c03", 6)] * 5), "Black deck backs"),
    ("enhanced", lambda cv: row_of(cv, [V.sprite(s, 6) for s in
                                       ["back_r00c05", "back_r01c05", "back_r00c06", "back_r01c06", "back_r01c04"]]),
     "Enhancement cards: stone, steel, gold, glass, ..."),
    ("pattern_decks", lambda cv: row_of(cv, [V.sprite(s, 6) for s in
                                            ["back_r03c01", "back_r03c02", "back_r04c00", "back_r04c01", "back_r04c03"]]),
     "Patterned deck backs"),
    ("ghost_rainbow", lambda cv: row_of(cv, [faded(s, 0.45) for s in V.RAINBOW_BACKS]), "Rainbow backs, faded"),
    ("blank_white", lambda cv: row_of(cv, [V.sprite("back_r00c01", 6)] * 5), "Blank white cards"),
    ("slate_slots", lambda cv: slots(cv, fill=(58, 70, 72, 200)), "Drawn slate card slots (game style)"),
    ("outline_slots", lambda cv: slots(cv, outline=(240, 234, 214, 220)), "Drawn outline slots (your reference)"),
]


# ---------------------------------------------------------------- rendering
def face(cv):
    """joker face above the card row, same spacing as the betting-line round."""
    im = V.sprite(V.FACE, 12, trim=True)
    ch = 95 * 6
    total = im.height + FACE_GAP + ch
    top = H / 2 - total / 2
    V.put(cv, im, W / 2, top + im.height / 2)
    return top + im.height + FACE_GAP + ch / 2      # card row centre


def shift_cards_to(cv_fn, y):
    """centre treatments place the row at H/2; render on a temp layer and move it to y."""
    tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cv_fn(tmp)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(tmp, (0, round(y - H / 2)))
    return out


def render_border(i):
    name, fn, _ = BORDERS[i]
    cv = V.background("spiral")
    L = Layer()
    t = fn(cv, L)
    L.paste(cv)
    if name == "stacks":
        after_stacks(cv)
    if t:
        corner_suits(cv, t)
    else:
        V.corners(cv)
    y = face(cv)
    cv.alpha_composite(shift_cards_to(CENTRES[6][1], y))      # slate slots as the neutral centre here
    return cv.convert("RGB")


def render_centre(i):
    name, fn, _ = CENTRES[i]
    cv = V.background("spiral")
    L = Layer()
    L.dr.rounded_rectangle(grid_box(), 18, outline=(240, 240, 235, 160), width=2)
    L.paste(cv)
    V.corners(cv)
    y = face(cv)
    cv.alpha_composite(shift_cards_to(fn, y))
    return cv.convert("RGB")


def sheet(items, out, prefix):
    out.mkdir(parents=True, exist_ok=True)
    thumbs = []
    for i, label, img in items:
        prev = img.resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        prev.save(out / f"{prefix}{i + 1:02d}.png")
        thumbs.append((i, label, prev))
    if len(thumbs) > 1:
        tw, th, pad, lab = 800, 449, 12, 34
        rows = (len(thumbs) + 1) // 2
        sh = Image.new("RGB", (2 * (tw + pad) + pad, rows * (th + lab + pad) + pad), (24, 24, 28))
        dr = ImageDraw.Draw(sh)
        for n, (i, label, prev) in enumerate(thumbs):
            x, y = pad + (n % 2) * (tw + pad), pad + (n // 2) * (th + lab + pad)
            dr.text((x, y + 8), f"{i + 1}. {label}", fill=(235, 235, 235), font_size=20)
            sh.paste(prev.resize((tw, th), Image.LANCZOS), (x, y + lab))
        sh.save(out / "overview.png")


def main():
    args = sys.argv[1:]
    which = args[0] if args else "both"
    picks = [int(a) - 1 for a in args[1:]]
    if which in ("b", "both"):
        idx = picks or range(len(BORDERS))
        items = []
        for i in idx:
            img = render_border(i)
            if len(idx) == 1:
                img.save(HERE / "out" / "borders" / f"b{i + 1:02d}_full.png", dpi=(150, 150))
            items.append((i, BORDERS[i][2], img))
            print("border", i + 1, BORDERS[i][0])
        sheet(items, HERE / "out" / "borders", "b")
    if which in ("c", "both"):
        idx = picks or range(len(CENTRES))
        items = []
        for i in idx:
            img = render_centre(i)
            if len(idx) == 1:
                img.save(HERE / "out" / "centres" / f"c{i + 1:02d}_full.png", dpi=(150, 150))
            items.append((i, CENTRES[i][2], img))
            print("centre", i + 1, CENTRES[i][0])
        sheet(items, HERE / "out" / "centres", "c")


if __name__ == "__main__":
    main()
