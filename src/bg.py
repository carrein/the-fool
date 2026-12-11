"""Step 0: pixel-art background from the green field capture. Deterministic.

source/green_field.webp (1280x720) -> backgrounds/<variant>.png at 9567 x 5374, 150 DPI.

  pipeline: optional spiral twist -> sample onto the art grid (cell px each) -> CRT vignette
            -> quantise to a small fixed palette, no dithering (hard pixel-art bands)
            -> x cell nearest-neighbour -> CRT scanlines on every art row

  python bg.py     renders every variant + backgrounds/compare.png + backgrounds/detail_<variant>.png
"""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent          # project root (this file lives in src/ or tools/)
SRC = HERE / "assets" / "source" / "green_field.webp"
OUT = HERE / "assets" / "backgrounds"
W, H = 9567, 5374

CONFIG = {
    "cell": 12,                # canvas px per art pixel (12 px ≈ 2 mm)
    "levels": 6,               # green ramp steps (luminance bands), from the image's own darkest -> lightest green
    "ramp_stretch": (0.80, 1.12),   # push the ramp ends apart a little for contrast
    "blur": 2,                 # source smoothing (px) to kill compression speckle before sampling
    "cleanup": 3,              # majority filter size on the banded grid (removes lone pixels); 0 = off
    "vignette": 0.30,          # darken toward the corners before banding (CRT tube falloff)
    # soft CRT lines: each line is a cosine-shaped dip (bright core, dark edges); per-line strength jitter,
    # a slow brightness drift along each line, and broad faint "refresh" bands rolling across the screen.
    "scanline": {"period": 36, "depth": 0.17, "shape": 1.6, "jitter": 0.35, "drift": 0.035,
                 "roll": [(0.30, 0.07, 700), (0.72, 0.05, 500)], "seed": 7},
    "variants": {"plain": 0.0, "spiral": 3.0},           # twist in radians at the centre, fading to 0 at the corners
    "curvature": 0.22,        # CRT barrel bulge, applied last so the scanlines bend; corners stay pinned
}


def crt_lines(w, h, oy=0):
    """(h, w) brightness multiplier: soft scanlines with deterministic irregularity."""
    sl = CONFIG["scanline"]
    rng = np.random.default_rng(sl["seed"])
    y = np.arange(h) + oy
    per = sl["period"]
    line = y // per
    phase = (y % per) / per                                    # 0..1 within a line
    edge = (0.5 + 0.5 * np.cos(2 * np.pi * phase)) ** sl["shape"]  # 1 at the gap between lines, 0 at a line's core
    n_lines = line.max() + 1
    strength = 1 + sl["jitter"] * (rng.random(n_lines) * 2 - 1)    # per-line depth variation
    row = 1 - sl["depth"] * strength[line] * edge
    # roll bands: broad, faint brighter regions
    for pos, amp, width in sl["roll"]:
        row = row * (1 + amp * np.exp(-((y - pos * h) / width) ** 2))
    # slow drift along x, different phase per line
    x = np.arange(w)
    ph = rng.random(n_lines) * 2 * np.pi
    drift = 1 + sl["drift"] * np.sin(2 * np.pi * x[None, :] / (w * 0.37) + ph[line][:, None])
    return (row[:, None] * drift).astype(np.float32)


def barrel(img, k):
    """fisheye bulge: centre magnified, corners map to corners (full bleed kept). nearest sampling."""
    if not k:
        return img
    a = np.asarray(img)
    h, w = a.shape[:2]
    ax, ay = (w - 1) / 2, (h - 1) / 2
    norm = 1 + k * 2.0                                  # r^2 at a corner is 2 in [-1,1]^2
    xs = (np.arange(w, dtype=np.float32) - ax) / ax
    out = np.empty_like(a)
    for y0 in range(0, h, 512):
        ys = (np.arange(y0, min(y0 + 512, h), dtype=np.float32) - ay) / ay
        X, Y = np.meshgrid(xs, ys)
        f = (1 + k * (X * X + Y * Y)) / norm
        sx = np.clip(np.rint(X * f * ax + ax), 0, w - 1).astype(np.int32)
        sy = np.clip(np.rint(Y * f * ay + ay), 0, h - 1).astype(np.int32)
        out[y0:y0 + len(ys)] = a[sy, sx]
    return Image.fromarray(out)


def sample(src, gw, gh, twist):
    """bilinear-sample src (H,W,3 float) at the centres of a gw x gh grid, cover-fit and centred."""
    sh, sw = src.shape[:2]
    s = min(sw / gw, sh / gh)
    gx = (np.arange(gw) + 0.5 - gw / 2) * s
    gy = (np.arange(gh) + 0.5 - gh / 2) * s
    x, y = np.meshgrid(gx, gy)
    if twist:
        r = np.hypot(x, y) / np.hypot(sw / 2, sh / 2)
        a = twist * np.clip(1 - r, 0, 1) ** 2
        x, y = x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)
    x = np.clip(x + sw / 2 - 0.5, 0, sw - 1.001)
    y = np.clip(y + sh / 2 - 0.5, 0, sh - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    p = src
    return ((p[y0, x0] * (1 - fx) + p[y0, x0 + 1] * fx) * (1 - fy)
            + (p[y0 + 1, x0] * (1 - fx) + p[y0 + 1, x0 + 1] * fx) * fy)


def ramp_and_bands():
    """fixed from the untwisted source so every variant shares one palette and one band split."""
    src = np.asarray(Image.open(SRC).convert("RGB")).astype(np.float32)
    lum = src @ np.array([0.299, 0.587, 0.114])
    # band edges at equal-area quantiles, so every green step covers a similar share of the mat
    edges = np.percentile(lum, np.linspace(0, 100, CONFIG["levels"] + 1)[1:-1])
    dark = src[lum <= np.percentile(lum, 5)].mean(0) * CONFIG["ramp_stretch"][0]
    light = src[lum >= np.percentile(lum, 95)].mean(0) * CONFIG["ramp_stretch"][1]
    n = CONFIG["levels"]
    ramp = np.array([dark + (light - dark) * i / (n - 1) for i in range(n)]).clip(0, 255).round().astype(np.uint8)
    return ramp, edges


def render(twist, ramp_info, crt=True):
    from PIL import ImageFilter
    ramp, edges = ramp_info
    c = CONFIG["cell"]
    gw, gh = -(-W // c), -(-H // c)
    src_img = Image.open(SRC).convert("RGB")
    if CONFIG["blur"]:
        src_img = src_img.filter(ImageFilter.GaussianBlur(CONFIG["blur"]))
    src = np.asarray(src_img).astype(np.float32)
    g = sample(src, gw, gh, twist)

    yy, xx = np.meshgrid(np.linspace(-1, 1, gh), np.linspace(-1, 1, gw), indexing="ij")
    lum = g @ np.array([0.299, 0.587, 0.114])
    lum *= 1 - CONFIG["vignette"] * (xx ** 2 + yy ** 2) / 2
    idx = np.digitize(lum, edges).astype(np.uint8)
    if CONFIG["cleanup"]:
        idx = np.asarray(Image.fromarray(idx).filter(ImageFilter.ModeFilter(CONFIG["cleanup"])))
    q = Image.fromarray(ramp[idx])

    big = q.resize((gw * c, gh * c), Image.NEAREST)
    ox, oy = (big.width - W) // 2, (big.height - H) // 2
    big = big.crop((ox, oy, ox + W, oy + H))

    if not crt:
        return big
    a = np.asarray(big).astype(np.float32)
    a *= crt_lines(W, H, oy)[..., None]
    return barrel(Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8)), CONFIG["curvature"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    info, previews = ramp_and_bands(), []
    for name, twist in CONFIG["variants"].items():
        render(twist, info, crt=False).save(OUT / f"{name}_clean.png", dpi=(150, 150))   # for the layered pipeline
        img = render(twist, info)
        img.save(OUT / f"{name}.png", dpi=(150, 150))
        img.crop((3900, 2100, 5700, 3200)).save(OUT / f"detail_{name}.png")
        previews.append(img.resize((1600, round(H * 1600 / W)), Image.LANCZOS))
        print("wrote", OUT / f"{name}.png", img.size)
    comp = Image.new("RGB", (1600, sum(p.height for p in previews) + 16 * (len(previews) - 1)), (20, 20, 24))
    y = 0
    for p in previews:
        comp.paste(p, (0, y))
        y += p.height + 16
    comp.save(OUT / "compare.png")
    print("ramp:", [tuple(int(v) for v in c) for c in info[0]])


if __name__ == "__main__":
    main()
