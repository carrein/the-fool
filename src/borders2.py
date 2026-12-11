"""Round 4: palette-driven borders (no corner suits/blocks), bolder joker face, shortlisted centres.

Colours come from palette.json (sampled from the sprite sheets by palette.py).

  python borders2.py          -> borders2/overview.png (11 borders) + borders2/centres.png (4 centres)
  python borders2.py b 3      -> border 3 only (+ borders2/b03_full.png at print size)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import variants as V
import borders as B
from betline import Layer, grid_box, FACE_GAP

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
OUT = HERE / "out" / "borders2"
W, H, G = V.W, V.H, V.UI["grid"]
ROLES = json.loads((HERE / "assets" / "palette.json").read_text())["roles"]
P = {k: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) + (255,) for k, v in ROLES.items()}
FACE_PX = 22


def rgba(name, a=255):
    return P[name][:3] + (a,)


# ---------------------------------------------------------------- joker face: bigger, keyline, shadow
def face(cv):
    im = V.sprite(V.FACE, FACE_PX, trim=True)
    im.putalpha(im.getchannel("A").point(lambda v: 255 if v else 0))   # sheet stores this layer at 75% alpha
    pad = FACE_PX * 3
    big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    a = big.getchannel("A").point(lambda v: 255 if v else 0)
    key = a.filter(ImageFilter.MaxFilter(2 * FACE_PX // 6 * 2 + 1))     # ~1 sprite px keyline (stepped)
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", big.size, rgba("panel", 150))
    out.paste(sh, (0, FACE_PX * 2), key)                                  # drop shadow, 2 sprite px down
    ink = Image.new("RGBA", big.size, rgba("panel"))
    out.paste(ink, (0, 0), key)
    out.alpha_composite(big)
    ch = 95 * 6
    total = im.height + FACE_GAP + ch
    top = H / 2 - total / 2
    V.put(cv, out, W / 2, top + im.height / 2)
    return top + im.height + FACE_GAP + ch / 2


# ---------------------------------------------------------------- patterns (s, d, t) -> idx, palette
def p_lace(s, d, t):
    c = (s // 12) * 12 + 6
    r = np.hypot(s - c, d - 1)
    idx = np.where(((r >= 4) & (r <= 6)) | (d <= 1) | (r < 2), 1, 0)
    return idx, [P["cream"]]


def p_rope(s, d, t):
    m = (t - 1) / 2
    ph = 2 * np.pi * s / 24
    y1, y2 = m + (m - 2) * np.sin(ph), m - (m - 2) * np.sin(ph)
    a, b = np.abs(d - y1) <= 1.6, np.abs(d - y2) <= 1.6
    idx = np.where(a & ((np.cos(ph) > 0) | ~b), 1, np.where(b, 2, 0))
    return idx, [P["cream"], P["gold"]]


def p_chip_edge(s, d, t):
    idx = np.ones_like(s)
    ins = ((s % 14) < 6) & (d >= 2) & (d <= t - 3)
    idx = np.where(ins, 2, idx)
    idx = np.where((d == 0) | (d == t - 1), 3, idx)
    return idx, [P["blue"], P["paper"], P["panel"]]


def p_wave(s, d, t):
    m = (t - 1) / 2
    ph = 2 * np.pi * s / 32
    r = np.abs(d - (m + (m - 1) * np.sin(ph))) <= 1.1
    b = np.abs(d - (m - (m - 1) * np.sin(ph))) <= 1.1
    mid = np.abs(d - m) <= 0.5
    return np.where(r, 1, np.where(b, 2, np.where(mid, 3, 0))), [P["red"], P["blue"], P["cream"]]


def p_stitched(s, d, t):
    idx = np.ones_like(s)
    st = (np.abs(d - (t - 1) / 2) <= 0.5) & ((s % 6) < 3)
    idx = np.where(st, 2, idx)
    idx = np.where((d == 0) | (d == t - 1), 3, idx)
    return idx, [P["table_dark"], P["cream"], P["ink"]]


def p_checker(s, d, t):
    return 1 + ((s // 4 + d // 4) % 2), [P["panel"], P["slate"]]


def p_pips(s, d, t):
    m = (t - 1) / 2
    u = (s % 20) - 10
    dia = np.abs(u) / 3 + np.abs(d - m) / 3 <= 1
    rails = (d == 0) | (d == t - 1)
    return np.where(dia, 1, np.where(rails, 2, 0)), [P["gold"], P["cream"]]


def band(L, t, pat, shadow=True):
    return B.band(L, t, pat, shadow=shadow, corner_blocks=False)


# ---------------------------------------------------------------- borders
def r_lace(cv, L):      band(L, 8, p_lace, shadow=False)
def r_rope(cv, L):      band(L, 12, p_rope)
def r_chip(cv, L):      band(L, 10, p_chip_edge)
def r_wave(cv, L):      band(L, 12, p_wave, shadow=False)
def r_stitched(cv, L):  band(L, 9, p_stitched)
def r_checker(cv, L):   band(L, 8, p_checker)
def r_pips(cv, L):      band(L, 9, p_pips, shadow=False)


def r_neon(cv, L):
    b = grid_box()
    for inset, col in ((0, "red"), (10, "blue")):
        bb = [b[0] + inset, b[1] + inset, b[2] - inset, b[3] - inset]
        for w, a in ((11, 40), (7, 80), (3, 255)):
            L.dr.rounded_rectangle([bb[0] - w // 2, bb[1] - w // 2, bb[2] + w // 2, bb[3] + w // 2], 22 - inset + w // 2,
                                   outline=rgba(col, a), width=w)


def r_deco(cv, L):
    x0, y0, x1, y1 = grid_box()
    col = rgba("gold")
    for k, inset in enumerate((0, 6, 12)):
        st = 16 + k * 6
        a, b, c, e = x0 + inset, y0 + inset, x1 - inset, y1 - inset
        h = st // 2
        pts = [(a + st, b), (c - st, b), (c - st, b + h), (c - h, b + h), (c - h, b + st), (c, b + st),
               (c, e - st), (c - h, e - st), (c - h, e - h), (c - st, e - h), (c - st, e),
               (a + st, e), (a + st, e - h), (a + h, e - h), (a + h, e - st), (a, e - st),
               (a, b + st), (a + h, b + st), (a + h, b + h), (a + st, b + h), (a + st, b)]
        L.dr.line(pts, fill=col, width=3 if k == 0 else 2)
    for cx, cy, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        for ang in (18, 32, 46, 60, 74):
            r = math.radians(ang)
            L.dr.line([(cx + sx * 32, cy + sy * 32), (cx + sx * (32 + 46 * math.cos(r)), cy + sy * (32 + 46 * math.sin(r)))],
                      fill=col, width=2)


def r_game_panel(cv, L):
    b = grid_box()
    L.dr.rounded_rectangle([b[0], b[1] + 4, b[2], b[3] + 4], 20, outline=rgba("ink"), width=10)
    L.dr.rounded_rectangle(b, 20, outline=rgba("panel"), width=10)
    L.dr.rounded_rectangle([b[0] + 3, b[1] + 3, b[2] - 3, b[3] - 3], 17, outline=rgba("slate"), width=2)


def r_arcs(cv, L):
    b = grid_box()
    L.dr.rounded_rectangle(b, 40, outline=rgba("cream", 220), width=2)
    x0, y0, x1, y1 = b
    for cx, cy, a0 in ((x0 + 40, y0 + 40, 180), (x1 - 40, y0 + 40, 270), (x1 - 40, y1 - 40, 0), (x0 + 40, y1 - 40, 90)):
        for r, col in ((28, "gold"), (20, "red"), (12, "blue")):
            L.dr.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + 90, fill=rgba(col), width=3)


BORDERS = [
    ("lace", r_lace, "Lace scallops (cream)"),
    ("rope", r_rope, "Braided rope (gold + cream)"),
    ("neon", r_neon, "Neon tubes: red + blue"),
    ("deco", r_deco, "Art deco, bolder (gold)"),
    ("chip_edge", r_chip, "Chip-edge band (blue + white inserts)"),
    ("game_panel", r_game_panel, "Game panel rim: slate + bevel + shadow"),
    ("wave", r_wave, "Crossing waves: red + blue"),
    ("stitched", r_stitched, "Stitched felt edge"),
    ("checker", r_checker, "Quiet slate checker"),
    ("pips", r_pips, "Gold diamond pips on cream rails"),
    ("arcs", r_arcs, "Rounded line + red/blue/gold corner arcs"),
]

CENTRE_PICKS = [2, 4, 6, 7]       # enhanced, faded rainbow, slate slots, outline slots (from borders.CENTRES)


def render(border_i, centre_i=6):
    cv = V.background("spiral")
    L = Layer()
    BORDERS[border_i][1](cv, L)
    L.paste(cv)
    y = face(cv)
    cv.alpha_composite(B.shift_cards_to(B.CENTRES[centre_i][1], y))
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
    args = sys.argv[1:]
    if args[:1] == ["b"]:
        i = int(args[1]) - 1
        img = render(i)
        img.save(OUT / f"b{i + 1:02d}_full.png", dpi=(150, 150))
        img.resize((1600, round(H * 1600 / W)), Image.LANCZOS).save(OUT / f"b{i + 1:02d}.png")
        return
    items = []
    for i, (name, _, label) in enumerate(BORDERS):
        img = render(i).resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        img.save(OUT / f"b{i + 1:02d}_{name}.png")
        items.append((f"{i + 1}. {label}", img))
        print("border", i + 1, name)
    grid(items, OUT / "overview.png")
    cent = []
    for j, ci in enumerate(CENTRE_PICKS):
        img = render(5, ci).resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        img.save(OUT / f"c{j + 1}_{B.CENTRES[ci][0]}.png")
        cent.append((f"{chr(65 + j)}. {B.CENTRES[ci][2]}", img))
        print("centre", chr(65 + j))
    grid(cent, OUT / "centres.png")


if __name__ == "__main__":
    main()
