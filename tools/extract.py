"""Step 1: slice the sprite sheets into individual, ready-to-place sprites.

Deterministic: fixed grid per sheet, row-major order, fully transparent cells skipped.
Outputs (all under ./assets):
  1x/<id>.png        native pixels
  12x/<id>.png       x12 nearest-neighbour (1 art px = 12 canvas px, the mat grid)
  manifest.json      id -> sheet, col, row, size, sha256 of the 1x pixels
  contact/<sheet>.png  labelled contact sheet for picking ids
Re-running produces byte-identical sprites. It wipes only assets/1x, assets/12x and assets/contact first;
the hand-redrawn assets/1x_poker, fonts, backgrounds and sheets are never touched. 12x/ and contact/ are
reference output only (git-ignored); the renderer reads 1x/ and 1x_poker/.
"""
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

SRC = Path(__file__).resolve().parent.parent / "assets" / "source" / "sheets"
OUT = Path(__file__).resolve().parent.parent / "assets"
SCALE = 12

# sheet title -> (id prefix, cell w, cell h, only these columns or None)
# Logos and the shop sign are left out on purpose (branding / text).
SHEETS = {
    "Jokers and Consumables - Jokers": ("joker", 71, 95, None),
    "Jokers and Consumables - Tarot, Planet and Spectral Cards": ("tarot", 71, 95, None),
    "Jokers and Consumables - Vouchers": ("voucher", 71, 95, None),
    "Jokers and Consumables - Booster Packs": ("booster", 71, 95, None),
    "Jokers and Consumables - Stickers": ("sticker", 71, 95, None),
    "Playing Cards - Playing Cards": ("card", 71, 95, None),
    "Playing Cards - Playing Cards (High Contrast)": ("cardhc", 71, 95, None),
    "Playing Cards - Card Backs, Enhancers and Seals": ("back", 71, 95, None),
    "Blinds - Blind Chips": ("blind", 34, 34, [0]),   # column 0 = first animation frame
    "Blinds - Tags": ("tag", 34, 34, None),
    "Blinds - Stakes": ("stake", 29, 29, None),
}


def main():
    for d in ("1x", f"{SCALE}x", "contact"):        # only the extracted sprite folders: assets/ also holds fonts + sheets
        if (OUT / d).exists():
            shutil.rmtree(OUT / d)
        (OUT / d).mkdir(parents=True)
    manifest = {}
    for title, (prefix, cw, ch, cols_only) in SHEETS.items():
        sheet = Image.open(SRC / f"PC _ Computer - Balatro - {title}.png").convert("RGBA")
        cols, rows = sheet.width // cw, sheet.height // ch
        assert cols * cw == sheet.width and rows * ch == sheet.height, (title, sheet.size)
        ids = []
        for r in range(rows):
            for c in range(cols):
                if cols_only is not None and c not in cols_only:
                    continue
                spr = sheet.crop((c * cw, r * ch, c * cw + cw, r * ch + ch))
                if spr.getextrema()[3][1] == 0:
                    continue
                sid = f"{prefix}_r{r:02d}" if cols_only else f"{prefix}_r{r:02d}c{c:02d}"
                spr.save(OUT / "1x" / f"{sid}.png", optimize=False)
                spr.resize((cw * SCALE, ch * SCALE), Image.NEAREST).save(OUT / f"{SCALE}x" / f"{sid}.png")
                manifest[sid] = {"sheet": title, "col": c, "row": r, "w": cw, "h": ch,
                                 "sha256": hashlib.sha256(spr.tobytes()).hexdigest()[:16]}
                ids.append(sid)
        contact(prefix, ids, cw, ch)
        print(f"{prefix:8s} {len(ids):4d} sprites  ({cols}x{rows} grid of {cw}x{ch})")
    manifest.update(extract_ui())
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    print("total", len(manifest))


def runs(mask):
    """[(start, end)] of consecutive True values."""
    out, start = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    return out


def extract_ui():
    """UI Assets sheet has uneven spacing, so tiles are found from empty rows/columns. ids: ui_rRRcCC."""
    import numpy as np
    sheet = Image.open(SRC / "PC _ Computer - Balatro - Miscellaneous - UI Assets.png").convert("RGBA")
    a = np.asarray(sheet)[..., 3] > 0
    found, ids = {}, []
    for r, (y0, y1) in enumerate(runs(a.any(1))):
        for c, (x0, x1) in enumerate(runs(a[y0:y1].any(0))):
            spr = sheet.crop((x0, y0, x1, y1))
            sid = f"ui_r{r:02d}c{c:02d}"
            spr.save(OUT / "1x" / f"{sid}.png", optimize=False)
            spr.resize((spr.width * SCALE, spr.height * SCALE), Image.NEAREST).save(OUT / f"{SCALE}x" / f"{sid}.png")
            found[sid] = {"sheet": "Miscellaneous - UI Assets", "col": c, "row": r, "w": spr.width, "h": spr.height,
                          "sha256": hashlib.sha256(spr.tobytes()).hexdigest()[:16]}
            ids.append(sid)
    contact("ui", ids, max(v["w"] for v in found.values()), max(v["h"] for v in found.values()), per_row=4, k=6)
    print(f"ui       {len(ids):4d} sprites  (auto-split)")
    return found


def contact(prefix, ids, cw, ch, per_row=10, k=2, label_h=12):
    if not ids:
        return
    n_rows = (len(ids) + per_row - 1) // per_row
    tw, th = cw * k + 8, ch * k + label_h + 8
    img = Image.new("RGB", (per_row * tw, n_rows * th), (40, 40, 48))
    dr = ImageDraw.Draw(img)
    for i, sid in enumerate(ids):
        x, y = (i % per_row) * tw + 4, (i // per_row) * th + 4
        spr = Image.open(OUT / "1x" / f"{sid}.png").resize((cw * k, ch * k), Image.NEAREST)
        img.paste(spr, (x, y), spr)
        dr.text((x, y + ch * k + 1), sid.split("_", 1)[1], fill=(230, 230, 230))
    img.save(OUT / "contact" / f"{prefix}.png")


if __name__ == "__main__":
    main()
