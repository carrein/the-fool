"""Betting-line exploration on top of variant 2 (spiral bg, corner suits, joker face, 5 red backs).

Every line is a rounded rectangle (no ovals), drawn on the 6 px grid like the UI panels, or a pattern of
sprites along that rectangle. Inset: 15 cm from the long trim edges, 19 cm from the short ones.

  python betline.py      -> betlines/bNN_<name>.png previews + betlines/overview.png
  python betline.py 4    -> just design 4, plus betlines/b04_full.png at print size
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import variants as V

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
OUT = HERE / "out" / "betlines"
W, H, G = V.W, V.H, V.UI["grid"]
CM = 59.06
FACE_GAP = 300                     # px between the joker face and the card row (was 120)

# rounded-rect betting area, canvas px
X0, X1 = round(V.BLEED + 21 * CM), round(W - V.BLEED - 21 * CM)
Y0, Y1 = round(V.BLEED + 19 * CM), round(H - V.BLEED - 19 * CM)

COL = {
    "light": (240, 240, 235, 190),
    "slate": (58, 70, 72, 255),
    "shadow": (28, 36, 38, 255),
    "orange": (253, 162, 0, 255),
    "red": (254, 95, 85, 255),
    "blue": (0, 157, 255, 255),
    "wash": (20, 40, 34, 90),
}


def grid_box(inset=0):
    """the betting rectangle in drawn-pixel coords, optionally inset (drawn px)."""
    return [X0 // G + inset, Y0 // G + inset, X1 // G - inset, Y1 // G - inset]


def perimeter_points(box, r, step):
    """evenly spaced points (and outward normals) along a rounded rectangle, drawn-px coords."""
    x0, y0, x1, y1 = box
    segs = []
    # straight edges and quarter arcs, clockwise from top-left after the corner
    segs.append(("line", (x0 + r, y0), (x1 - r, y0), (0, -1)))
    segs.append(("arc", (x1 - r, y0 + r), -90, 0))
    segs.append(("line", (x1, y0 + r), (x1, y1 - r), (1, 0)))
    segs.append(("arc", (x1 - r, y1 - r), 0, 90))
    segs.append(("line", (x1 - r, y1), (x0 + r, y1), (0, 1)))
    segs.append(("arc", (x0 + r, y1 - r), 90, 180))
    segs.append(("line", (x0, y1 - r), (x0, y0 + r), (-1, 0)))
    segs.append(("arc", (x0 + r, y0 + r), 180, 270))
    lens = []
    for s in segs:
        if s[0] == "line":
            lens.append(math.dist(s[1], s[2]))
        else:
            lens.append(math.pi / 2 * r)
    total = sum(lens)
    n = max(4, round(total / step))
    pts = []
    for k in range(n):
        t = k * total / n
        for s, L in zip(segs, lens):
            if t <= L:
                break
            t -= L
        if s[0] == "line":
            f = t / L if L else 0
            p = (s[1][0] + (s[2][0] - s[1][0]) * f, s[1][1] + (s[2][1] - s[1][1]) * f)
            nrm = s[3]
        else:
            a = math.radians(s[2] + (s[3] - s[2]) * (t / L))
            p = (s[1][0] + r * math.cos(a), s[1][1] + r * math.sin(a))
            nrm = (math.cos(a), math.sin(a))
        pts.append((p, nrm))
    return pts


class Layer:
    def __init__(self):
        self.im = Image.new("RGBA", (math.ceil(W / G), math.ceil(H / G)), (0, 0, 0, 0))
        self.dr = ImageDraw.Draw(self.im)

    def paste(self, cv):
        cv.alpha_composite(self.im.resize((self.im.width * G, self.im.height * G), Image.NEAREST).crop((0, 0, W, H)))


# ---------------------------------------------------------------- the 10 betting lines
def b01(cv, L):   # thin light rounded rectangle
    L.dr.rounded_rectangle(grid_box(), 18, outline=COL["light"], width=3)


def b02(cv, L):   # game-panel rim: slate band with a dark shadow slab underneath
    b = grid_box()
    L.dr.rounded_rectangle([b[0], b[1] + 3, b[2], b[3] + 3], 18, outline=COL["shadow"], width=7)
    L.dr.rounded_rectangle(b, 18, outline=COL["slate"], width=7)


def b03(cv, L):   # dashed light line
    for (x, y), _ in perimeter_points(grid_box(), 18, 9)[::2]:
        L.dr.rectangle([round(x) - 3, round(y) - 1, round(x) + 3, round(y) + 1] if abs(_[1]) > abs(_[0])
                       else [round(x) - 1, round(y) - 3, round(x) + 1, round(y) + 3], fill=COL["light"])


def b04(cv, L):   # chunky square dots
    for (x, y), _ in perimeter_points(grid_box(), 18, 10):
        L.dr.rectangle([round(x) - 2, round(y) - 2, round(x) + 2, round(y) + 2], fill=COL["light"])


def b05(cv, L):   # double line: slate outer, light inner
    b = grid_box()
    L.dr.rounded_rectangle(b, 18, outline=COL["slate"], width=5)
    L.dr.rounded_rectangle(grid_box(8), 12, outline=COL["light"], width=2)


def b06(cv, L):   # chamfered corners (stepped octagon), orange with shadow
    x0, y0, x1, y1 = grid_box()
    c = 26
    poly = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
    sh = [(x, y + 3) for x, y in poly]
    L.dr.polygon(sh, outline=COL["shadow"], width=5)
    L.dr.polygon(poly, outline=COL["orange"], width=5)


def b07(cv, L):   # corner brackets only
    x0, y0, x1, y1 = grid_box()
    a, w = 60, 5
    for cx, cy, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        L.dr.rectangle(sorted([cx, cx + sx * a]) and [min(cx, cx + sx * a), min(cy, cy + sy * w), max(cx, cx + sx * a), max(cy, cy + sy * w)], fill=COL["light"])
        L.dr.rectangle([min(cx, cx + sx * w), min(cy, cy + sy * a), max(cx, cx + sx * w), max(cy, cy + sy * a)], fill=COL["light"])


def b08(cv, L):   # darker inset "felt" panel, no line: the table area is a recessed rounded slab
    b = grid_box()
    L.dr.rounded_rectangle([b[0], b[1] + 4, b[2], b[3] + 4], 22, fill=(18, 30, 26, 110))
    L.dr.rounded_rectangle(b, 22, fill=(20, 40, 34, 110), outline=(12, 24, 20, 160), width=3)


def b09(cv, L):   # three-colour rim like the game's buttons: blue / red halves meeting, slate core
    x0, y0, x1, y1 = grid_box()
    mid = (x0 + x1) // 2
    L.dr.rounded_rectangle([x0, y0 + 3, x1, y1 + 3], 18, outline=COL["shadow"], width=6)
    L.dr.rounded_rectangle([x0, y0, x1, y1], 18, outline=COL["blue"], width=6)
    right = Image.new("RGBA", L.im.size, (0, 0, 0, 0))
    ImageDraw.Draw(right).rounded_rectangle([x0, y0, x1, y1], 18, outline=COL["red"], width=6)
    right = right.crop((mid, 0, right.width, right.height))
    L.im.alpha_composite(right, (mid, 0))


def b10(cv, L):   # suit pattern: the four suit icons marching around the rounded rectangle
    suits = ["ui_r03c03", "ui_r03c00", "ui_r03c02", "ui_r03c01"]
    ims = [V.sprite(s, 6, trim=True) for s in suits]
    pts = perimeter_points(grid_box(), 18, 34)
    for k, ((x, y), _) in enumerate(pts):
        V.put(cv, ims[k % 4], x * G, y * G)


def corner_knots(L, color, w, gap=6, sq=34, off=12):
    """reference-mat frame: two parallel square lines + two overlapping small squares at each corner."""
    x0, y0, x1, y1 = grid_box()
    L.dr.rectangle([x0, y0, x1, y1], outline=color, width=w)
    L.dr.rectangle([x0 + gap, y0 + gap, x1 - gap, y1 - gap], outline=color, width=w)
    for cx, sx in ((x0, 1), (x1, -1)):
        for cy, sy in ((y0, 1), (y1, -1)):
            # square sitting on the corner, plus a second one nudged inward
            for o in (0, off):
                ax, ay = cx - sx * (sq // 2) + sx * o, cy - sy * (sq // 2) + sy * o
                bx, by = ax + sx * sq, ay + sy * sq
                L.dr.rectangle([min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)], outline=color, width=w)


def b11(cv, L):   # the reference mat's frame, light pixel lines
    corner_knots(L, COL["light"], 2)


def b12(cv, L):   # same frame in the game's panel look: slate lines on a shadow
    sh = Layer()
    corner_knots(sh, COL["shadow"], 4)
    L.im.alpha_composite(sh.im, (0, 3))
    corner_knots(L, COL["slate"], 4)


DESIGNS = [
    ("thin_light", b01, "Thin light line"),
    ("panel_rim", b02, "Slate panel rim + shadow (game panels)"),
    ("dashed", b03, "Dashed light line"),
    ("square_dots", b04, "Chunky square dots"),
    ("double", b05, "Double: slate outer, light inner"),
    ("chamfer_orange", b06, "Chamfered corners, orange + shadow"),
    ("brackets", b07, "Corner brackets only"),
    ("felt_inset", b08, "Recessed darker area, no line"),
    ("blue_red", b09, "Blue/red rim (chips x mult colours)"),
    ("suit_march", b10, "Suit icons around the edge"),
    ("ref_knots_light", b11, "Your reference: double line + corner knots"),
    ("ref_knots_slate", b12, "Reference frame in slate panel style"),
]


def render(i):
    name, fn, _ = DESIGNS[i]
    cv = V.background("spiral")
    L = Layer()
    sprite_pass = fn.__name__ == "b10"
    if not sprite_pass:
        fn(cv, L)
        L.paste(cv)
    else:
        fn(cv, L)
    V.corners(cv)
    V.centre(cv, [V.RED_BACK] * 5, gap_face=FACE_GAP)
    return cv.convert("RGB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pick = [int(a) - 1 for a in sys.argv[1:]] or range(len(DESIGNS))
    thumbs = []
    for i in pick:
        name, _, label = DESIGNS[i]
        img = render(i)
        prev = img.resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        prev.save(OUT / f"b{i + 1:02d}_{name}.png")
        if len(pick) == 1:
            img.save(OUT / f"b{i + 1:02d}_full.png", dpi=(150, 150))
        thumbs.append((i, label, prev))
        print("wrote", f"b{i + 1:02d}_{name}")
    if len(thumbs) > 1:
        tw, th, pad, lab = 800, 449, 12, 34
        rows = (len(thumbs) + 1) // 2
        sheet = Image.new("RGB", (2 * (tw + pad) + pad, rows * (th + lab + pad) + pad), (24, 24, 28))
        dr = ImageDraw.Draw(sheet)
        for n, (i, label, prev) in enumerate(thumbs):
            x, y = pad + (n % 2) * (tw + pad), pad + (n // 2) * (th + lab + pad)
            dr.text((x, y + 8), f"{i + 1}. {label}", fill=(235, 235, 235), font_size=20)
            sheet.paste(prev.resize((tw, th), Image.LANCZOS), (x, y + lab))
        sheet.save(OUT / "overview.png")
        print("wrote overview.png")


if __name__ == "__main__":
    main()
