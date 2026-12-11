"""CRT effects, split by layer.

  apply_bg(img)   background only: barrel bulge (nearest, keeps pixels crisp) + soft scanlines.
                  The scanlines are evaluated *after* the warp, at each output pixel's continuous source
                  position, so they come out as smooth curves instead of stair-stepped bands.
  warp(layer)     bulge only, for overlays that should bow with the screen (the betting band). RGBA ok.

Scanline settings live in bg.CONFIG["scanline"]. The bulge keeps the middle of each edge pinned and
reflects at the very corners (only background ever reaches there).
"""
import numpy as np
from PIL import Image

import bg

CONFIG = {"curvature": 0.10}
CHUNK = 384


def _coords(w, h, y0, y1, k):
    ax, ay = (w - 1) / 2, (h - 1) / 2
    xs = (np.arange(w, dtype=np.float32) - ax) / ax
    ys = (np.arange(y0, y1, dtype=np.float32) - ay) / ay
    X, Y = np.meshgrid(xs, ys)
    f = (1 + k * (X * X + Y * Y)) / (1 + k)        # smooth barrel; mid-edges pinned, corners reflect
    sx, sy = X * f * ax + ax, Y * f * ay + ay
    sx = np.where(sx < 0, -sx, np.where(sx > w - 1, 2 * (w - 1) - sx, sx))
    sy = np.where(sy < 0, -sy, np.where(sy > h - 1, 2 * (h - 1) - sy, sy))
    return sx, sy


class _Lines:
    """continuous version of the soft scanline pattern: multiplier(sx, sy) with float positions."""

    def __init__(self, w, h):
        sl = bg.CONFIG["scanline"]
        rng = np.random.default_rng(sl["seed"])
        self.sl, self.w, self.h = sl, w, h
        n = h // sl["period"] + 2
        self.strength = (1 + sl["jitter"] * (rng.random(n) * 2 - 1)).astype(np.float32)
        self.phase = (rng.random(n) * 2 * np.pi).astype(np.float32)

    def __call__(self, sx, sy):
        sl = self.sl
        per = sl["period"]
        line = np.clip((sy // per).astype(np.int64), 0, len(self.strength) - 1)
        ph = (sy % per) / per
        edge = (0.5 + 0.5 * np.cos(2 * np.pi * ph)) ** sl["shape"]
        m = 1 - sl["depth"] * self.strength[line] * edge
        for pos, amp, width in sl["roll"]:
            m = m * (1 + amp * np.exp(-((sy - pos * self.h) / width) ** 2))
        m = m * (1 + sl["drift"] * np.sin(2 * np.pi * sx / (self.w * 0.37) + self.phase[line]))
        return m.astype(np.float32)


def apply_bg(img, k=None):
    k = CONFIG["curvature"] if k is None else k
    a = np.asarray(img.convert("RGB"))
    h, w = a.shape[:2]
    lines = _Lines(w, h)
    out = np.empty_like(a)
    for y0 in range(0, h, CHUNK):
        y1 = min(y0 + CHUNK, h)
        sx, sy = _coords(w, h, y0, y1, k)
        px = a[np.rint(sy).astype(np.int32), np.rint(sx).astype(np.int32)].astype(np.float32)
        out[y0:y1] = np.clip(px * lines(sx, sy)[..., None] + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def shadow_mask(img, strength=0.05, period=12):
    """faint aperture-grille: vertical R/G/B column triads, each column `period/3` px wide."""
    if strength <= 0:
        return img
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    w = a.shape[1]
    col = (np.arange(w) % period) * 3 // period              # 0, 1, 2 -> R, G, B column
    gain = np.full((w, 3), 1 - strength, np.float32)
    gain[np.arange(w), col] = 1 + strength
    return Image.fromarray(np.clip(a * gain[None] + 0.5, 0, 255).astype(np.uint8))


def bloom(img, strength=0.3, threshold=0.72, radius=40):
    """CRT bloom: bright areas bleed a soft glow (screen blend)."""
    if strength <= 0:
        return img
    from PIL import ImageFilter
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    with np.errstate(all="ignore"):   # macOS Accelerate raises spurious FP warnings on this matmul; result is fine
        lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    bright = a * np.clip((lum - threshold) / (1 - threshold), 0, 1)[..., None]
    small = Image.fromarray((bright * 255).astype(np.uint8)).resize((a.shape[1] // 4, a.shape[0] // 4), Image.BILINEAR)
    glow = small.filter(ImageFilter.GaussianBlur(radius / 4)).resize((a.shape[1], a.shape[0]), Image.BILINEAR)
    g = np.asarray(glow).astype(np.float32) / 255 * strength
    out = 1 - (1 - a) * (1 - g)
    return Image.fromarray(np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8))


def scanlines(img, strength=1.0):
    """flat soft scanlines (no warp) — the fisheye pass bends them afterwards. strength scales line depth."""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w = a.shape[:2]
    lines = _Lines(w, h)
    lines.sl = dict(lines.sl, depth=lines.sl["depth"] * strength)
    out = np.empty(a.shape, np.uint8)
    xs = np.arange(w, dtype=np.float32)
    for y0 in range(0, h, CHUNK):
        y1 = min(y0 + CHUNK, h)
        sx, sy = np.meshgrid(xs, np.arange(y0, y1, dtype=np.float32))
        out[y0:y1] = np.clip(a[y0:y1] * lines(sx, sy)[..., None] + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def scanlines_bent(img, strength=1.0, k=None):
    """the same soft scanlines, laid over a finished image along the bulged screen curve (lines bend like
    the background's, but the image itself is not warped)."""
    k = CONFIG["curvature"] if k is None else k
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w = a.shape[:2]
    lines = _Lines(w, h)
    lines.sl = dict(lines.sl, depth=lines.sl["depth"] * strength)
    out = np.empty(a.shape, np.uint8)
    for y0 in range(0, h, CHUNK):
        y1 = min(y0 + CHUNK, h)
        sx, sy = _coords(w, h, y0, y1, k)
        out[y0:y1] = np.clip(a[y0:y1] * lines(sx, sy)[..., None] + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def fisheye(img, k=None):
    """barrel bulge over a whole flat image with bilinear sampling (shapes keep their proportions)."""
    k = CONFIG["curvature"] if k is None else k
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w = a.shape[:2]
    out = np.empty((h, w, 3), np.uint8)
    for y0 in range(0, h, CHUNK):
        y1 = min(y0 + CHUNK, h)
        sx, sy = _coords(w, h, y0, y1, k)
        x0 = np.clip(np.floor(sx).astype(np.int32), 0, w - 2)
        yy0 = np.clip(np.floor(sy).astype(np.int32), 0, h - 2)
        fx, fy = (sx - x0)[..., None], (sy - yy0)[..., None]
        top = a[yy0, x0] * (1 - fx) + a[yy0, x0 + 1] * fx
        bot = a[yy0 + 1, x0] * (1 - fx) + a[yy0 + 1, x0 + 1] * fx
        out[y0:y1] = np.clip(top * (1 - fy) + bot * fy + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def fisheye_padded(padded, pad, w, h, k=None):
    """the same bulge for a w x h image, sampled from a copy padded by `pad` px on every side, so the
    corners (which reach past the edge) show real padding instead of a mirrored copy of the image."""
    k = CONFIG["curvature"] if k is None else k
    a = np.asarray(padded.convert("RGB")).astype(np.float32)
    ph, pw = a.shape[:2]
    out = np.empty((h, w, 3), np.uint8)
    ax, ay = (w - 1) / 2, (h - 1) / 2
    xs = (np.arange(w, dtype=np.float32) - ax) / ax
    for y0 in range(0, h, CHUNK):
        y1 = min(y0 + CHUNK, h)
        ys = (np.arange(y0, y1, dtype=np.float32) - ay) / ay
        X, Y = np.meshgrid(xs, ys)
        f = (1 + k * (X * X + Y * Y)) / (1 + k)
        sx = np.clip(X * f * ax + ax + pad, 0, pw - 1.001)
        sy = np.clip(Y * f * ay + ay + pad, 0, ph - 1.001)
        x0 = np.floor(sx).astype(np.int32)
        yy0 = np.floor(sy).astype(np.int32)
        fx, fy = (sx - x0)[..., None], (sy - yy0)[..., None]
        top = a[yy0, x0] * (1 - fx) + a[yy0, x0 + 1] * fx
        bot = a[yy0 + 1, x0] * (1 - fx) + a[yy0 + 1, x0 + 1] * fx
        out[y0:y1] = np.clip(top * (1 - fy) + bot * fy + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def forward(x, y, w, h, k=None):
    """where a point (x, y) of a flat w x h image lands after the bulge (inverse of the sampling map)."""
    k = CONFIG["curvature"] if k is None else k
    ax, ay = (w - 1) / 2, (h - 1) / 2
    tx, ty = (x - ax) / ax, (y - ay) / ay
    px, py = tx, ty
    for _ in range(60):
        f = (1 + k * (px * px + py * py)) / (1 + k)
        px, py = tx / f, ty / f
    return px * ax + ax, py * ay + ay


def warp(img, k=None):
    k = CONFIG["curvature"] if k is None else k
    a = np.asarray(img)
    h, w = a.shape[:2]
    out = np.empty_like(a)
    for y0 in range(0, h, CHUNK):
        y1 = min(y0 + CHUNK, h)
        sx, sy = _coords(w, h, y0, y1, k)
        out[y0:y1] = a[np.rint(sy).astype(np.int32), np.rint(sx).astype(np.int32)]
    return Image.fromarray(out)
