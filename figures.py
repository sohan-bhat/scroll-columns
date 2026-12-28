"""Draw the figures of RESULTS.md from finished output folders."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None
MM, WIDE = 0.2, 300
RED, BLUE = (225, 50, 35), (40, 110, 230)


def fold(path, out, rows=8, width=2400):
    im = Image.open(path)
    w = im.size[0] // rows + 1
    o = Image.new("RGB", (w, (im.size[1] + 12) * rows))
    for r in range(rows):
        o.paste(im.crop((r * w, 0, min(im.size[0], (r + 1) * w), im.size[1])), (0, r * (im.size[1] + 12)))
    o.resize((width, round(o.size[1] * width / w)), Image.BOX).save(out, quality=88)


def view(run, at, ours):
    """Draw 300 mm of the strip around a share of its length with one set of cuts."""
    z = np.load(run / "strip.npz")
    ink, mask, level, pitch = z["ink"], z["mask"], float(z["level"]), float(z["pitch"])
    h, n = ink.shape
    x0 = int(at * n - WIDE / MM / 2)
    a = np.where(mask, 225 - ink * 0.8, 0).astype("u1")[:, x0: x0 + int(WIDE / MM)]
    im = Image.fromarray(a).convert("RGB")
    d = ImageDraw.Draw(im)
    gaps = z["gaps"] if ours else [(x, 0, 1, 0) for x in np.arange(pitch / 2, n * MM, pitch)]
    for x, s, q, _ in gaps:
        f = lambda y: (x + s * (y - h / 2) * MM) / MM - x0
        for y in range(0, h, 40):
            if q >= level or y % 80 == 0:
                d.line((f(y), y, f(y + 40), y + 40), fill=RED if ours else BLUE, width=6)
    return im


def compare(runs, out, spots=(1 / 8, 3 / 8, 5 / 8, 7 / 8)):
    rows = []
    for run in runs:
        for at in spots:
            a, b = view(run, at, False), view(run, at, True)
            r = Image.new("RGB", (a.size[0] * 2 + 20, a.size[1] + 60), "white")
            r.paste(a, (0, 60)), r.paste(b, (a.size[0] + 20, 60))
            d, f = ImageDraw.Draw(r), ImageFont.load_default(40)
            d.text((10, 6), f"{run.name} at {at:.1%} of the length, equal spacing", fill="black", font=f)
            d.text((a.size[0] + 30, 6), "scroll-columns", fill="black", font=f)
            rows.append(r)
    o = Image.new("RGB", (rows[0].size[0], sum(r.size[1] for r in rows)), "white")
    y = 0
    for r in rows:
        o.paste(r, (0, y))
        y += r.size[1]
    o.resize((1800, round(o.size[1] * 1800 / o.size[0])), Image.LANCZOS).save(out, quality=85)


def sheets(runs, out, spots=(1 / 8, 3 / 8, 5 / 8, 7 / 8), tall=1100):
    """Put the numbered columns at fixed shares of every scroll side by side."""
    pics = []
    for run in runs:
        files = sorted((run / "lines").glob("*.png"))
        for at in spots:
            f = files[int(at * len(files))]
            im = Image.open(f)
            im = im.resize((round(im.size[0] * tall / im.size[1]), tall), Image.LANCZOS)
            r = Image.new("L", (im.size[0], tall + 40), 255)
            r.paste(im, (0, 40))
            ImageDraw.Draw(r).text((4, 6), f"{run.name} {f.stem[7:]}", fill=0, font=ImageFont.load_default(24))
            pics.append(r)
    o = Image.new("L", (sum(p.size[0] + 12 for p in pics), tall + 40), 255)
    x = 0
    for p in pics:
        o.paste(p, (x, 0))
        x += p.size[0] + 12
    o.save(out, quality=88)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", nargs="+", type=Path, help="output folders of columns.py")
    p.add_argument("--out", type=Path, default=Path("figures"))
    a = p.parse_args()
    a.out.mkdir(exist_ok=True)
    for r in a.runs:
        fold(r / "banner.png", a.out / f"{r.name}-banner.jpg")
    compare(a.runs, a.out / "cuts.jpg")
    sheets(a.runs, a.out / "lines.jpg")


if __name__ == "__main__":
    main()
