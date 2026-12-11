"""The Fool poker mat: one entry point.

  python make.py preview            -> out/preview.png (2400 px wide) + out/corner.png, seen from seats 1-2-3
  python make.py full               -> out/mat_full.png (full size, 162 x 91 cm with bleed, 150 dpi)
  python make.py export [--seller]  -> final/ print files:
                                         the-fool_162x91cm_bleed_150dpi.png   (full canvas, 1 cm bleed each side)
                                         the-fool_160x89cm_150dpi.jpg         (trimmed to the finished size)
                                         the-fool_161x90cm_150dpi.png         (--seller: 0.5 cm bleed, if the printer asks)
                                         the-fool_161x90cm_300dpi.png         (--seller: the same pixels doubled)
                                       every print file carries an embedded sRGB profile
  python make.py brighten [pct]     -> final/the-fool_161x90cm_{150,300}dpi_bright<pct>.png: the seller files with
                                       mid-tones lifted pct percent (default 10) for a print that comes out darker
  python make.py variant "<name>"   -> out/rail/<name>.png preview of any variant in src/rail.py VARIANTS

The design that prints is rail.VARIANTS["final"]. A full render takes a few minutes.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image, ImageCms  # noqa: E402

import rail  # noqa: E402
import mat3 as M  # noqa: E402

OUT, FINAL = ROOT / "out", ROOT / "final"
DPI = 150
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()   # embedded in every print file
PX_PER_CM = DPI / 2.54                      # 59.06: 1 cm of bleed = 59 px (M.V.BLEED)


def render(name="final"):
    """full-size canvas, 9567 x 5374 px = 162 x 91 cm at 150 dpi (print orientation)."""
    return rail.render(name)


def preview(img, path, width=2400):
    """small copy turned to read from seats 1-2-3 (the side the centre text faces)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    r = img.rotate(180)
    r.resize((width, round(r.height * width / r.width)), Image.LANCZOS).save(path)
    return r


def crop_cm(img, w_cm, h_cm):
    """centre crop to w x h cm."""
    w, h = round(w_cm * PX_PER_CM), round(h_cm * PX_PER_CM)
    x0, y0 = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x0, y0, x0 + w, y0 + h))


def main():
    a = sys.argv[1:] or ["preview"]
    cmd = a[0]
    if cmd == "preview":
        r = preview(render(), OUT / "preview.png")
        r.crop((0, 0, 3600, 2200)).resize((1800, 1100), Image.LANCZOS).save(OUT / "corner.png")
        print("wrote", OUT / "preview.png", OUT / "corner.png")
    elif cmd == "full":
        OUT.mkdir(exist_ok=True)
        render().save(OUT / "mat_full.png", dpi=(DPI, DPI))
        print("wrote", OUT / "mat_full.png")
    elif cmd == "export":
        FINAL.mkdir(exist_ok=True)
        img = render().convert("RGB")
        assert img.size == (M.W, M.H), img.size
        img.save(FINAL / "the-fool_162x91cm_bleed_150dpi.png", dpi=(DPI, DPI), icc_profile=SRGB)
        trim = img.crop((M.V.BLEED, M.V.BLEED, M.W - M.V.BLEED, M.H - M.V.BLEED))
        trim.save(FINAL / "the-fool_160x89cm_150dpi.jpg", dpi=(DPI, DPI), quality=95, subsampling=0, icc_profile=SRGB)
        if "--seller" in a:
            s = crop_cm(img, 161, 90)
            s.save(FINAL / "the-fool_161x90cm_150dpi.png", dpi=(DPI, DPI), icc_profile=SRGB)
            # the same pixels doubled (nearest): no new detail, for a seller who asks for 300 dpi
            s.resize((s.width * 2, s.height * 2), Image.NEAREST).save(
                FINAL / "the-fool_161x90cm_300dpi.png", dpi=(DPI * 2, DPI * 2), icc_profile=SRGB)
        preview(img, FINAL / "preview.png")
        Image.MAX_IMAGE_PIXELS = None
        for f in sorted(FINAL.iterdir()):
            print(f.name, Image.open(f).size)
    elif cmd == "brighten":
        # pre-compensate a print that comes out darker: a gamma curve that lifts mid-grey by pct percent.
        # Black and white stay fixed, so nothing clips. Works on the exported seller files; originals are kept.
        import math
        pct = float(a[1]) if len(a) > 1 else 10
        e = math.log(0.5 * (1 + pct / 100)) / math.log(0.5)
        lut = [round(255 * (i / 255) ** e) for i in range(256)] * 3
        Image.MAX_IMAGE_PIXELS = None
        for dpi in (DPI, DPI * 2):
            src = FINAL / f"the-fool_161x90cm_{dpi}dpi.png"
            dst = FINAL / f"the-fool_161x90cm_{dpi}dpi_bright{pct:g}.png"
            Image.open(src).convert("RGB").point(lut).save(dst, dpi=(dpi, dpi), icc_profile=SRGB)
            print("wrote", dst.name, Image.open(dst).size, f"gamma {e:.4f}")
    elif cmd == "variant":
        name = a[1]
        preview(render(name), OUT / "rail" / f"{name}.png")
        print("wrote", OUT / "rail" / f"{name}.png")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
