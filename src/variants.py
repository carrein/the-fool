"""Design exploration: 10 mat variants built from the same parts, to see which elements work.

Only extracted sprites (assets/1x) and the rendered backgrounds are used; nothing is drawn.
Sprites are scaled by whole numbers, nearest-neighbour; rotations are 90° steps only.

  python variants.py          -> variants/vNN_<name>.png (1600 px previews) + variants/overview.png
  python variants.py 3        -> just variant 3 (also writes variants/v03_full.png at print size)
"""
import itertools
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
A1 = HERE / "assets" / "1x"
OUT = HERE / "out" / "variants"
MANIFEST = json.loads((HERE / "assets" / "manifest.json").read_text())
W, H = 9567, 5374
BLEED, SAFE = 59, 148                     # 1 cm bleed; nothing important within 1.5 cm of the trim (59 + 89 px)
M = 180                                   # ring / corner margin from the canvas edge (safe zone 177)
R90, R180, R270 = Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270

# ---------------------------------------------------------------- parts
SUITS_HC = {"tl": "ui_r03c03", "tr": "ui_r03c00", "bl": "ui_r03c01", "br": "ui_r03c02"}   # ♠ ♥ ♦ ♣
FACE = "joker_r09c02"                     # joker head layer from the joker sheet (no card)
RED_BACK = "back_r00c00"
RAINBOW_BACKS = ["back_r00c00", "back_r02c00", "back_r02c01", "back_r02c02", "back_r02c03"]
JOKER_SKIP = {"joker_r00c00", "joker_r00c07", "joker_r00c09", "joker_r08c03", "joker_r08c04", "joker_r08c05",
              "joker_r08c06", "joker_r08c07", "joker_r09c02", "joker_r09c03", "joker_r09c04", "joker_r09c05",
              "joker_r09c06", "joker_r09c07", "joker_r09c08", "joker_r09c09", "joker_r11c07"}
JOKERS = [k for k in sorted(MANIFEST) if k.startswith("joker_") and k not in JOKER_SKIP]
TAROTS = [k for k in sorted(MANIFEST) if k.startswith("tarot_")]
STAKES = sorted(k for k in MANIFEST if k.startswith("stake_"))
BLINDS_NO_TEXT = [f"blind_r{r:02d}" for r in range(2, 30)]
TAGS = sorted(k for k in MANIFEST if k.startswith("tag_") and k != "tag_r04c03")

_bg_cache = {}


def background(name):
    if name not in _bg_cache:
        if name == "red_crt":
            # legacy "red_crt" background (not used by the final design; file not included)
            im = Image.open(HERE / "assets" / "source" / "hi.res.crt.png").convert("RGB")
            im = im.resize((im.width * 4, im.height * 4), Image.NEAREST)
            ox, oy = (im.width - W) // 2, (im.height - H) // 2
            im = im.crop((ox, oy, ox + W, oy + H))
        else:
            im = Image.open(HERE / "assets" / "backgrounds" / f"{name}.png").convert("RGB")
        _bg_cache[name] = im
    return _bg_cache[name].convert("RGBA")


def sprite(sid, px, rot=None, trim=False):
    im = Image.open(A1 / f"{sid}.png").convert("RGBA")
    if trim:
        im = im.crop(im.getbbox())
    im = im.resize((im.width * px, im.height * px), Image.NEAREST)
    return im.transpose(rot) if rot is not None else im


def put(cv, im, cx, cy):
    cv.alpha_composite(im, (round(cx - im.width / 2), round(cy - im.height / 2)))


# ---------------------------------------------------------------- building blocks
def corners(cv, px=18, inset=None):
    """HC suit icons; centred in the ring's corner squares when inset is given."""
    for key, sid in SUITS_HC.items():
        im = sprite(sid, px, trim=True)
        d = inset if inset else M + im.height / 2
        cx = d if key[1] == "l" else W - d
        cy = d if key[0] == "t" else H - d
        put(cv, im, cx, cy)


def ring(cv, ids, px, sides=("top", "bottom", "left", "right"), gap=None):
    """sprites in a band along the edges, facing out; corner squares left free. returns band depth (px)."""
    it = itertools.cycle(ids)
    first = sprite(ids[0], px)
    iw, ih = first.width, first.height
    band = ih
    span = {"top": (M + band, W - M - band), "bottom": (M + band, W - M - band),
            "left": (M + band, H - M - band), "right": (M + band, H - M - band)}
    for side in sides:
        a, b = span[side]
        if gap is None:
            n = int((b - a) // (iw * 1.11))
        else:
            n = int((b - a + gap) // (iw + gap))
        g = (b - a - n * iw) / (n + 1)
        rot = {"top": R180, "bottom": None, "left": R270, "right": R90}[side]
        for i in range(n):
            t = a + g * (i + 1) + iw * i + iw / 2
            im = sprite(next(it), px, rot)
            if side in ("top", "bottom"):
                put(cv, im, t, M + band / 2 if side == "top" else H - M - band / 2)
            else:
                put(cv, im, M + band / 2 if side == "left" else W - M - band / 2, t)
    return band


def corner_clusters(cv, ids, px, per=3, gap=60):
    """a short run of sprites from each corner along the long edges."""
    it = iter(ids)
    iw, ih = sprite(ids[0], px).width, sprite(ids[0], px).height
    for top in (True, False):
        y = M + ih / 2 if top else H - M - ih / 2
        rot = R180 if top else None
        for left in (True, False):
            for i in range(per):
                x = M + iw / 2 + i * (iw + gap)
                put(cv, sprite(next(it), px, rot), x if left else W - x, y)


def centre(cv, backs, face=True, card_px=6, face_px=12, gap_cards=60, gap_face=120):
    """community cards with the joker face above, the whole group centred vertically."""
    cards = [sprite(s, card_px) for s in backs]
    cw, ch = cards[0].width, cards[0].height
    fim = sprite(FACE, face_px, trim=True) if face else None
    total_h = ch + (fim.height + gap_face if fim else 0)
    top = H / 2 - total_h / 2
    if fim:
        put(cv, fim, W / 2, top + fim.height / 2)
        top += fim.height + gap_face
    row = len(cards) * cw + (len(cards) - 1) * gap_cards
    for i, im in enumerate(cards):
        put(cv, im, W / 2 - row / 2 + cw / 2 + i * (cw + gap_cards), top + ch / 2)


def seats(cv, back=RED_BACK, px=6):
    """9 seats as pairs of card backs facing each player: 4 top, 3 bottom (dealer gap centre), 1 each end."""
    pair = lambda rot: [sprite(back, px, rot), sprite(back, px, rot)]
    cw, ch = sprite(back, px).width, sprite(back, px).height
    off = cw * 0.55
    d = M + ch / 2 + 260                  # inset from the edge so a ring/corner can still sit outside
    def place(cx, cy, rot, horizontal):
        a, b = pair(rot)
        if horizontal:
            put(cv, a, cx - off / 2, cy); put(cv, b, cx + off / 2, cy)
        else:
            put(cv, a, cx, cy - off / 2); put(cv, b, cx, cy + off / 2)
    for x in (W * 0.2, W * 0.4, W * 0.6, W * 0.8):
        place(x, d, R180, True)
    for x in (W * 0.25, W * 0.5, W * 0.75):      # 3 bottom seats; dealer sits at an end
        place(x, H - d, None, True)
    place(d, H / 2, R270, False)
    place(W - d, H / 2, R90, False)


# ---------------------------------------------------------------- drawn UI panels (game-UI style, on a 6 px grid)
UI = {
    "grid": 6,                          # canvas px per drawn pixel, same as the 6 px sprites
    "panel": (58, 70, 72, 235),         # dark slate panel
    "shadow": (28, 36, 38, 235),        # darker slab under each panel
    "shadow_drop": 3,                   # drawn px
    "line": (240, 240, 235, 150),       # betting line
    "line_w": 3,
}


class Panels:
    """draws aliased shapes at 1/6 scale, then upscales x6 nearest -> stepped pixel corners."""

    def __init__(self):
        g = UI["grid"]
        self.g = g
        self.im = Image.new("RGBA", (math.ceil(W / g), math.ceil(H / g)), (0, 0, 0, 0))
        self.dr = ImageDraw.Draw(self.im)

    def box(self, cx, cy, w, h, r=None, shadow=True):
        g = self.g
        x0, y0 = round((cx - w / 2) / g), round((cy - h / 2) / g)
        x1, y1 = round((cx + w / 2) / g), round((cy + h / 2) / g)
        r = r if r is not None else max(3, min(x1 - x0, y1 - y0) // 8)
        if shadow:
            d = UI["shadow_drop"]
            self.dr.rounded_rectangle([x0, y0 + d, x1, y1 + d], r, fill=UI["shadow"])
        self.dr.rounded_rectangle([x0, y0, x1, y1], r, fill=UI["panel"])

    def stadium(self, cx, cy, w, h):
        g = self.g
        x0, y0 = round((cx - w / 2) / g), round((cy - h / 2) / g)
        x1, y1 = round((cx + w / 2) / g), round((cy + h / 2) / g)
        self.dr.rounded_rectangle([x0, y0, x1, y1], (y1 - y0) // 2, outline=UI["line"], width=UI["line_w"])

    def paste(self, cv):
        big = self.im.resize((self.im.width * self.g, self.im.height * self.g), Image.NEAREST).crop((0, 0, W, H))
        cv.alpha_composite(big)


SEAT_POS = None


def seat_spots(d):
    """(cx, cy, rot, horizontal) for 9 seats: 4 top, 3 bottom, 1 each end."""
    s = [(x, d, R180, True) for x in (W * 0.2, W * 0.4, W * 0.6, W * 0.8)]
    s += [(x, H - d, None, True) for x in (W * 0.25, W * 0.5, W * 0.75)]
    s += [(d, H / 2, R270, False), (W - d, H / 2, R90, False)]
    return s


def panel_table(cv, ring_band=0):
    """drawn layout: betting stadium, community panel, 9 seat panels with card-back pairs on them."""
    p = Panels()
    cw, ch = 71 * 6, 95 * 6
    inset = M + ring_band
    d = inset + ch / 2 + 140
    # betting line just inside the seats
    p.stadium(W / 2, H / 2, W - 2 * (d + ch / 2 + 200), H - 2 * (d + ch / 2 + 200))
    # community panel
    row = 5 * cw + 4 * 60
    p.box(W / 2, H / 2, row + 240, ch + 240)
    # seat panels
    for cx, cy, rot, horiz in seat_spots(d):
        w, h = (cw * 1.55 + 200, ch + 160) if horiz else (ch + 160, cw * 1.55 + 200)
        p.box(cx, cy, w, h)
    p.paste(cv)
    off = cw * 0.55
    for cx, cy, rot, horiz in seat_spots(d):
        a, b = sprite(RED_BACK, 6, rot), sprite(RED_BACK, 6, rot)
        if horiz:
            put(cv, a, cx - off / 2, cy); put(cv, b, cx + off / 2, cy)
        else:
            put(cv, a, cx, cy - off / 2); put(cv, b, cx, cy + off / 2)
    # cards only (face sits above the panel, outside it)
    cards = [sprite(RED_BACK, 6) for _ in range(5)]
    for i, im in enumerate(cards):
        put(cv, im, W / 2 - row / 2 + cw / 2 + i * (cw + 60), H / 2)


# ---------------------------------------------------------------- the variants
def v01(cv):
    corners(cv); centre(cv, [RED_BACK] * 5, face=False)


def v02(cv):
    corners(cv); centre(cv, [RED_BACK] * 5)


def v03(cv):
    ring(cv, JOKERS, 6); corners(cv, 18, inset=M + 285); centre(cv, [RED_BACK] * 5)


def v04(cv):
    ring(cv, JOKERS, 6, sides=("top", "bottom")); corners(cv, 18, inset=M + 285); centre(cv, [RED_BACK] * 5)


def v05(cv):
    corner_clusters(cv, JOKERS[20:], 6, per=3)
    centre(cv, [RED_BACK] * 5)


def v06(cv):
    ring(cv, STAKES, 12, gap=150); corners(cv, 18, inset=M + 174); centre(cv, [RED_BACK] * 5)


def v07(cv):
    ring(cv, BLINDS_NO_TEXT, 12, gap=120); corners(cv, 18, inset=M + 204); centre(cv, [RED_BACK] * 5)


def v08(cv):
    ring(cv, TAGS, 12, gap=150); corners(cv, 18, inset=M + 204); centre(cv, RAINBOW_BACKS)


def v09(cv):
    ring(cv, JOKERS[50:], 6); corners(cv, 18, inset=M + 285); centre(cv, RAINBOW_BACKS)


def v10(cv):
    corners(cv); seats(cv); centre(cv, [RED_BACK] * 5)


def v11(cv):
    corners(cv); panel_table(cv)


def v12(cv):
    band = ring(cv, JOKERS, 6); corners(cv, 18, inset=M + 285); panel_table(cv, ring_band=band - 140)


VARIANTS = [
    ("minimal", "spiral", v01, "Spiral + corner suits + 5 red backs"),
    ("face", "spiral", v02, "+ joker face above the cards"),
    ("joker_ring", "spiral", v03, "Full joker ring, suits in ring corners"),
    ("joker_long_sides", "spiral", v04, "Jokers on the long sides only"),
    ("joker_corners", "spiral", v05, "3 jokers out from each corner, open middle"),
    ("stake_ring", "spiral", v06, "Ring of stake chips (UI)"),
    ("blind_ring", "spiral", v07, "Ring of boss blind chips (UI)"),
    ("tag_ring", "spiral", v08, "Ring of tags (UI) + rainbow backs"),
    ("loud_red", "red_crt", v09, "Loud: red CRT bg, joker ring, rainbow backs"),
    ("seats", "spiral", v10, "Seats as card-back pairs, no ring"),
    ("panels", "spiral", v11, "Drawn UI panels: seats, community, betting line"),
    ("panels_joker_ring", "spiral", v12, "UI panels inside a joker ring"),
]


def render(i):
    name, bg, fn, _ = VARIANTS[i]
    cv = background(bg)
    fn(cv)
    return cv.convert("RGB")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pick = [int(a) - 1 for a in sys.argv[1:]] or range(len(VARIANTS))
    thumbs = []
    for i in pick:
        name, _, _, label = VARIANTS[i]
        img = render(i)
        prev = img.resize((1600, round(H * 1600 / W)), Image.LANCZOS)
        dr, k = ImageDraw.Draw(prev), 1600 / W
        dr.rectangle([SAFE * k, SAFE * k, (W - SAFE) * k, (H - SAFE) * k], outline=(60, 255, 140), width=1)
        prev.save(OUT / f"v{i + 1:02d}_{name}.png")
        if len(pick) == 1:
            img.save(OUT / f"v{i + 1:02d}_full.png", dpi=(150, 150))
        thumbs.append((i, label, prev))
        print("wrote", f"v{i + 1:02d}_{name}")
    if len(thumbs) > 1:
        tw, th, pad, lab = 800, 449, 12, 34
        cols = 2
        rows = (len(thumbs) + 1) // cols
        sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (24, 24, 28))
        dr = ImageDraw.Draw(sheet)
        for n, (i, label, prev) in enumerate(thumbs):
            x = pad + (n % cols) * (tw + pad)
            y = pad + (n // cols) * (th + lab + pad)
            dr.text((x, y + 8), f"{i + 1}. {label}", fill=(235, 235, 235), font_size=20)
            sheet.paste(prev.resize((tw, th), Image.LANCZOS), (x, y + lab))
        sheet.save(OUT / "overview.png")
        print("wrote overview.png")


if __name__ == "__main__":
    main()
