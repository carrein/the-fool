# The Fool: design notes

A print-ready 10-seat poker mat built in Python (Pillow + numpy) from Balatro's sprite sheets.

## Print spec
- Finished (trim) size 160 x 89 cm; file with 1 cm bleed = 162 x 91 cm = 9567 x 5374 px at 150 dpi.
- `make.py export` writes the bleed PNG and a trimmed 160 x 89 JPG to `final/`. With `--seller` it also writes the
  161 x 90 cm PNG the seller prints from (9508 x 5315 px; the mat shrinks to 160 x 89) and a 300 dpi copy
  (19016 x 10630 px, the same pixels doubled, no extra detail).
- Every print file is RGB with an embedded sRGB profile. No CMYK conversion (the seller prints from RGB).
- Print files are saved in print orientation; previews are turned 180° to read from seats 1-2-3.

## Running
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python make.py preview     # out/preview.png + out/corner.png  (a few minutes)
.venv/bin/python make.py export --seller   # final/ (all four print files)
```
The `.venv` is not portable: rebuild it if the folder moves.

## The chosen design
`src/rail.py` → `VARIANTS["final"]` (chosen 2026-12-02; built up as `"g5 thicker"` → `"ends+2 vcentred"` →
`"deep1"` → `"deep1 lip1"` → `"div x1.2"` + lifted rail):
- **Felt:** green swirl background (`assets/backgrounds/spiral_clean.png`), bulged by a CRT fisheye;
  scanlines / shadow mask / bloom from `src/crt.py`.
- **Player rail** (outside the play area): the same swirl recoloured to slate ("17 bold" tones, `SWIRL` in rail.py),
  lifted to x1.045 (`tones` in the final variant) so the swirl survives the darkening of a rubber print.
- **Play area:** the short ends are pulled in 2 cm each (`end_extra_cm`), giving the end seats a deeper rail. The corner
  diagonals still run to the mat's corners.
- **Creases:** seat dividers (±1450 px on the long sides, the middle on the ends) and four corner diagonals, drawn as a
  pressed crease (dark valley + lit lip) on the 6 px grid, after the fisheye so they stay straight. They are 1.2x thick
  (`div_w`) and shaded like the trench crease (`div_lip`).
- **Blue pipe** around the play area: drawn after the fisheye along the bulged border, on a 3 px grid
  (`"grid": 3`), 8 units wide, 6 stepped blue tones with a 1 px checkerboard dither between tones, a stepped
  sunken channel (`"trench"`, 1.33x wider and darker than in g5) and a groove crease outside it with a brighter lit
  edge and darker valley (`groove_lip`), and a stepped inset shadow on the felt.
- **Seats:** 10 seats; each has a joker card + an overlapping, colour-matched card back (`seat_pair` in mat3.py) and a stake chip.
  Numbering: 1, 2, 3 left to right along the red joker's side; seat 1 = red joker + white chip
  (`seat_order: "reverse"`, `chip_colours`). Chip colours were picked so no chip matches its seat's cards.
  Each seat's cards + chip are centred between its zone's edges in the up-down direction of the preview
  (`seat_nudge`, y only); left-right positions are the original even spacing.
- **Cards:** the 10 seat jokers, their 10 backs and the glass card are redrawn at poker ratio: 69 x 97 visible px
  (71 x 99 with a 1 px pad) in `assets/1x_poker/`, which `mat3.card_path()` prefers over `assets/1x`. Seat cards
  (`seat_joker_px` 5.4) and the centre glass cards (`centre.px` 5.4) are both 6.31 x 8.87 cm, to fit a real
  63.5 x 88.9 mm card.
- **Centre:** two big jokers (`face`: px 21, gap 900, mirrored), five glass community cards, "Again!",
  and the lines "WHAT'S YOUR EXCUSE?" / "I'M LITERALLY A FOOL" in m6x11.
- Play area equidistant from the trim on all sides (`equal_margins` in mat3.py).

## Code map
- `make.py` — entry point (preview / full / export / variant).
- `src/rail.py` — top layer: rail recolour, creases, post-warp blue pipe; `render(name)` builds a variant.
- `src/mat3.py` — `CONFIG` (seats, cards, chips, centre, pipe, shadows), `build()`.
- `src/mat2.py`, `mat.py`, `variants.py`, `borders.py`, `borders2.py`, `betline.py` — earlier rounds that mat3 still imports
  (palette, grid helpers, sprite placement). Keep them; they are load-bearing.
- `src/crt.py` — fisheye (`forward`) and CRT effects. `src/bg.py` — regenerates the swirl from `assets/source/green_field.webp`.
- `tools/extract.py` — re-cuts `assets/1x` from the sheets in `assets/source/sheets`. `tools/palette.py` — rebuilds `assets/palette.json`.

## Rules learned the hard way
- No global fisheye: only the base (background) is bulged. Lines that must stay straight (dividers, corners) and
  anything past the canvas corners are drawn *after* the warp.
- Creases stay on the 6 px grid. Only the blue pipe uses the finer 3 px grid; at 6 px its thin tone bands vanish.
- Sprites scale nearest-neighbour. Seat and centre cards are real poker-card size (6.31 x 8.87 cm).
- `assets/1x_poker/` is hand-redrawn: `tools/extract.py` only regenerates `assets/1x`, never overwrite the redraws.
- If card sizes or the play area change, re-measure `seat_nudge` (seats are centred by measured offsets, not by formula).
- A global contrast/saturation grade was tried and rejected as too much; contrast comes from the rail, trench and pipe.
- No grey band between the groove and the blue pipe (the pipe has no outline in the final design).
- Back cards are indexed by list order, the same order as `seat_jokers`, not by seat number.

## Outputs
`out/` and `final/` are git-ignored (full renders are ~13 MB each).
