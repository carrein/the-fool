# The Fool

A 160 × 89 cm, 10-seat poker mat in Balatro's pixel style, generated in Python (Pillow + numpy)
and printed on rubber.

![The full mat](docs/preview.jpg)

![The printed mat in play](docs/photo.jpg)

## How it's made

### The swirl

Balatro's green felt is a moving shader, so it can't be cut from a sprite sheet. The mat starts from a single
1280 × 720 screen capture of it (left). `src/bg.py` twists it into a spiral (3 radians at the centre, fading to
nothing at the corners), samples it onto a coarse grid of 12 px "art pixels" (about 2 mm each) and cuts it down to
6 flat greens with no dithering, so it reads as hand-placed pixel art rather than a blurred photo (right).

![Source capture and the pixel-art spiral](docs/swirl.jpg)

The player rail around the edge is the same swirl recoloured to slate, lifted slightly brighter because a rubber
print comes out darker than the screen.

### The CRT look

Balatro is played through a CRT filter, so the mat gets one too (`src/crt.py`):

- **Bulge:** only the background is barrel-warped, like curved tube glass. Anything that must stay straight
  (seat dividers, corner diagonals, the blue pipe) is drawn *after* the warp, along the bulged edge.
- **Scanlines:** soft cosine-shaped lines with slight per-line variation and two faint "refresh" bands, computed
  after the warp so they curve smoothly instead of stair-stepping.
- **Shadow mask and bloom:** a faint RGB column pattern and a soft glow on the brightest areas.
- A global contrast boost was tried and dropped; the contrast comes from the dark rail, the sunken trench and the
  blue pipe instead.

### Cards at real size

Balatro's cards are 69 × 93 pixels, a squatter shape than a real poker card (63.5 × 88.9 mm). Scaled straight up,
a real card wouldn't fit on its printed spot. The 10 seat jokers, their card backs and the glass community card
were redrawn 4 pixels taller, at 69 × 97 (left: original, right: redrawn).

![Original vs redrawn cards](docs/cards.jpg)

Each art pixel prints at 5.4 px at 150 dpi, so every printed card is 6.31 × 8.87 cm: a real card sits on it 1-to-1.
Sprites are always scaled nearest-neighbour, so pixels stay sharp.

![Five glass community cards, sized for real cards](docs/centre.jpg)

### Seats

Each of the 10 seats gets a joker, a matching card back tucked behind it, and a stake chip in a colour that
doesn't clash with its cards. Seats are numbered 1, 2, 3… from the red joker's side. Pressed creases split the
seats and run diagonally into the corners, and each seat's cards and chip are centred in their zone by measured
offsets rather than a formula.

![Corner seats, crease and blue pipe](docs/corner.jpg)

The centre has two large mirrored jokers, the five glass cards, "Again!" and the lines "WHAT'S YOUR EXCUSE?" /
"I'M LITERALLY A FOOL" in m6x11.

## Build

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python make.py preview           # out/preview.png (a few minutes)
.venv/bin/python make.py export --seller   # print files in final/
```

Print spec, every design parameter and a code map are in [DESIGN.md](DESIGN.md).

## Credits

Unofficial fan art, not affiliated with or endorsed by LocalThunk or Playstack.
The sprites, sprite sheets, logos and the Balatro font are © LocalThunk / Playstack.
m6x11plus is by Daniel Linssen. These assets are not covered by this repo's licence.

The code is MIT-licensed: see [LICENSE](LICENSE).
