"""Build the mat's colour system by sampling the game's own sprite colours. Deterministic.

Counts exact pixel colours across the sprite sheets (pixel art uses a small fixed palette), merges
near-duplicates, then picks one colour per role by hue/lightness. Writes:
  palette.json   roles -> hex, plus the top sampled colours with counts
  palette.png    swatch sheet (roles on top, sampled colours below)
"""
import colorsys
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent / "assets"
SRC = HERE / "source" / "sheets"
SHEETS = ["Miscellaneous - UI Assets", "Blinds - Stakes", "Blinds - Blind Chips", "Blinds - Tags",
          "Playing Cards - Card Backs, Enhancers and Seals", "Playing Cards - Playing Cards",
          "Playing Cards - Playing Cards (High Contrast)", "Jokers and Consumables - Jokers",
          "Jokers and Consumables - Vouchers", "Jokers and Consumables - Booster Packs",
          "Jokers and Consumables - Tarot, Planet and Spectral Cards"]


def sample():
    cnt = Counter()
    for s in SHEETS:
        a = np.asarray(Image.open(SRC / f"PC _ Computer - Balatro - {s}.png").convert("RGBA"))
        px = a[a[..., 3] == 255][:, :3]
        cnt.update(map(tuple, px.tolist()))
    # merge near-duplicates into the most frequent representative
    merged = []
    for col, n in cnt.most_common(400):
        for m in merged:
            if sum((a - b) ** 2 for a, b in zip(col, m[0])) < 18 ** 2:
                m[1] += n
                break
        else:
            merged.append([col, n])
    merged.sort(key=lambda m: -m[1])
    return merged


def hsl(c):
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
    return h * 360, s, l


def pick(merged, test):
    for col, n in merged:
        if test(*hsl(col)):
            return col
    return None


def table_greens():
    src = np.asarray(Image.open(HERE / "source" / "green_field.webp").convert("RGB")).reshape(-1, 3).astype(float)
    lum = src @ [0.299, 0.587, 0.114]
    return [tuple(int(v) for v in src[(lum >= np.percentile(lum, q - 5)) & (lum <= np.percentile(lum, q + 5))].mean(0))
            for q in (8, 50, 92)]


def main():
    merged = sample()
    sat = lambda lo=0.45: (lambda h, s, l: s >= lo and 0.25 <= l <= 0.75)
    roles = {
        "red": pick(merged, lambda h, s, l: (h < 12 or h > 345) and s > .5 and .35 < l < .75),
        "orange": pick(merged, lambda h, s, l: 18 <= h < 38 and s > .6 and .4 < l < .75),
        "gold": pick(merged, lambda h, s, l: 38 <= h < 55 and s > .6 and .4 < l < .8),
        "green": pick(merged, lambda h, s, l: 95 <= h < 170 and s > .3 and .25 < l < .6),
        "blue": pick(merged, lambda h, s, l: 190 <= h < 215 and s > .6 and .35 < l < .7),
        "purple": pick(merged, lambda h, s, l: 250 <= h < 290 and s > .3 and .35 < l < .75),
        "pink": pick(merged, lambda h, s, l: 320 <= h < 345 and s > .5 and .4 < l < .75),
        "ink": pick(merged, lambda h, s, l: l < .25),
        "slate": pick(merged, lambda h, s, l: s < .25 and .25 <= l < .45),
        "steel": pick(merged, lambda h, s, l: s < .25 and .45 <= l < .7),
        "paper": pick(merged, lambda h, s, l: l > .9),
        "cream": pick(merged, lambda h, s, l: 30 <= h < 50 and s > .4 and .82 < l < .96),
        "panel": pick(merged, lambda h, s, l: s < .2 and .18 <= l < .3),
    }
    g = table_greens()
    roles.update({"table_dark": g[0], "table": g[1], "table_light": g[2]})
    hexs = lambda c: "#%02X%02X%02X" % tuple(c)
    data = {"roles": {k: hexs(v) for k, v in roles.items() if v},
            "sampled": [{"hex": hexs(c), "pixels": n} for c, n in merged[:48]]}
    (HERE / "palette.json").write_text(json.dumps(data, indent=1) + "\n")

    # swatch sheet
    sw, pad = 120, 10
    rl = [(k, v) for k, v in roles.items() if v]
    cols = 7
    rows_r = -(-len(rl) // cols)
    rows_s = -(-48 // 12)
    img = Image.new("RGB", (cols * (sw + pad) + pad, rows_r * (sw + 44 + pad) + 40 + rows_s * (60 + 30) + 40), (24, 24, 28))
    dr = ImageDraw.Draw(img)
    dr.text((pad, 8), "Roles", fill=(230, 230, 230), font_size=20)
    for i, (k, c) in enumerate(rl):
        x, y = pad + (i % cols) * (sw + pad), 36 + (i // cols) * (sw + 44 + pad)
        dr.rectangle([x, y, x + sw, y + sw], fill=tuple(c))
        dr.text((x, y + sw + 4), f"{k}\n{hexs(c)}", fill=(230, 230, 230), font_size=15)
    y0 = 36 + rows_r * (sw + 44 + pad) + 4
    dr.text((pad, y0), "Most-used sprite colours", fill=(230, 230, 230), font_size=20)
    w2 = (img.width - pad) // 12 - pad
    for i, (c, n) in enumerate(merged[:48]):
        x, y = pad + (i % 12) * (w2 + pad), y0 + 30 + (i // 12) * 90
        dr.rectangle([x, y, x + w2, y + 60], fill=tuple(c))
        dr.text((x, y + 63), hexs(c), fill=(200, 200, 200), font_size=13)
    img.save(HERE / "palette.png")
    for k, v in data["roles"].items():
        print(f"{k:12s} {v}")


if __name__ == "__main__":
    main()
