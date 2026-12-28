"""Cut an unrolled scroll into one tifxyz mesh and one image per text column."""
import argparse
import csv
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import tifffile
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
import find
import strip

Image.MAX_IMAGE_PIXELS = None
MM = 0.2          # mm per pixel of the ink strip used for the search
PICTURE = 0.1     # mm per pixel of the column images
LEAST = 20        # mm, narrower end pieces join the next column


def stop(text):
    sys.exit(f"error: {text}")


def load_ink(path, mask):
    """Return the ink map as bright ink on dark and the papyrus mask at the size of the map.

    Dark maps mark places without papyrus as black, so those places leave the mask too.
    """
    im = Image.open(path).convert("L")
    m = np.asarray(Image.fromarray(mask).resize(im.size, Image.NEAREST))
    g = np.asarray(im)
    if m.any() and np.median(g[m]) > 128:
        g = 255 - g
    else:
        m = m & (g > 14)
    return np.where(m, g, 0).astype("u1"), m


def _piece(args):
    rec, ink, cell = args
    mask = np.isfinite(strip.read_mesh(rec["path"])[0][0])
    g, m = load_ink(ink, mask)
    px = mask.shape[1] * cell / g.shape[1]
    k = max(1, int(0.06 / px))
    if k > 1:
        g, m = [np.asarray(Image.fromarray(a.astype("u1") * (1 if a is g else 255)).reduce(k)) for a in (g, m)]
        m, px = m > 127, px * k
    lab, n = nd.label((g > 110) & m, np.ones((3, 3)))
    area = np.bincount(lab.ravel(), minlength=n + 1) * px * px
    keep = area >= 0.25
    keep[0] = False

    def size(mm):
        return max(1, round(mask.shape[1] * cell / mm)), max(1, round(mask.shape[0] * cell / mm))

    def box(a, mm):
        return np.asarray(Image.fromarray(a).resize(size(mm), Image.BOX))

    big = lambda a: (a * 255).astype("u1")
    return box(big(keep[lab]), MM), box(big(m), MM) > 127, box(g, PICTURE), box(big(m), PICTURE) > 127


def paste(recs, parts, size, cell, mm):
    h, w = [int(np.ceil(s * cell / mm)) + 2 for s in size]
    ink, mask = np.zeros((h, w), "u1"), np.zeros((h, w), bool)
    for r, (i, m) in zip(recs, parts):
        y, x = round(r["y"] * cell / mm), round(r["x"] * cell / mm)
        q = slice(y, y + i.shape[0]), slice(x, x + i.shape[1])
        i, m = i[: h - y, : w - x], m[: h - y, : w - x]
        new = m & ~mask[q]
        ink[q] = np.where(new, i, ink[q])
        mask[q] |= m
    return ink, mask


def bounds(gaps, mask, mm):
    """Turn gap lines into columns, each a pair of lines, and drop slivers at both ends."""
    h, w = mask.shape
    cols = np.where(mask.any(0))[0] * mm
    lines = [(cols[0] - 1, 0.0, None, None)] + list(gaps) + [(cols[-1] + 1, 0.0, None, None)]
    while len(lines) > 2 and lines[1][0] - lines[0][0] < LEAST:
        lines.pop(1)
    while len(lines) > 2 and lines[-1][0] - lines[-2][0] < LEAST:
        lines.pop(-2)
    # Open ends keep every papyrus cell, because the end columns have no gap line outside.
    lines[0], lines[-1] = (-1e6, 0.0, None, None), (1e6, 0.0, None, None)
    return list(zip(lines[:-1], lines[1:]))


def window(col, size, mm):
    """Return the first and last grid column that the part between two gap lines can touch, and that part."""
    (a, s, *_), (b, t, *_) = col
    half = size[0] / 2 * mm
    x0 = min(size[1], max(0, int((a - abs(s) * half) / mm) - 1))
    x1 = max(x0, min(size[1], int((b + abs(t) * half) / mm) + 2))
    y = (np.arange(size[0]) - (size[0] - 1) / 2)[:, None] * mm
    x = np.arange(x0, x1)[None] * mm
    return x0, x1, (x >= a + s * y) & (x < b + t * y)


def cut_mesh(col, recs, size, cell, folder, name, extra):
    """Write the part of the strip between two gap lines as one tifxyz mesh and return the cells kept."""
    x0, x1, inside = window(col, size, cell)
    out = np.full((3, size[0], x1 - x0), np.nan, "f4")
    for r in recs:
        p0, p1 = max(x0, r["x"]), min(x1, r["x"] + r["shape"][1])
        if p0 >= p1:
            continue
        m = strip.read_mesh(r["path"])[0][:, :, p0 - r["x"]: p1 - r["x"]]
        q = out[:, r["y"]: r["y"] + r["shape"][0], p0 - x0: p1 - x0]
        q[:] = np.where(np.isfinite(q), q, m)
    out[:, ~inside] = np.nan
    step = recs[0]["step"]
    # A cell loses the point where two joined pieces lie more than three cells apart in the scan.
    jump = np.linalg.norm(np.diff(out, axis=2), axis=0) > 3 * step
    out[:, :, :-1][:, jump] = np.nan
    v = np.isfinite(out[0])
    if not v.any():
        return 0, 0
    rows, cols = np.where(v.any(1))[0], np.where(v.any(0))[0]
    out = out[:, rows[0]: rows[-1] + 1, cols[0]: cols[-1] + 1]
    folder.mkdir(parents=True, exist_ok=True)
    lo, hi = np.nanmin(out, (1, 2)), np.nanmax(out, (1, 2))
    for k, d in zip("xyz", np.where(np.isfinite(out), out, -1)):
        tifffile.imwrite(folder / f"{k}.tif", d.astype("f4"), compression="zlib")
    meta = dict(format="tifxyz", type="seg", uuid=name, scale=[1 / step, 1 / step],
                bbox=[lo.tolist(), hi.tolist()], **extra)
    (folder / "meta.json").write_text(json.dumps(meta, indent=1))
    return int(v.sum()), int(jump.sum())


def font(size):
    return ImageFont.load_default(size)


def picture(ink, mask):
    """Draw dark ink on light papyrus with black outside."""
    return np.where(mask, 225 - ink * 0.8, 0).astype("u1")


def column_image(col, ink, mask, path):
    x0, x1, inside = window(col, mask.shape, PICTURE)
    ink, keep = ink[:, x0:x1], mask[:, x0:x1] & inside
    if not keep.any():
        return
    r, c = np.where(keep.any(1))[0], np.where(keep.any(0))[0]
    q = slice(r[0], r[-1] + 1), slice(c[0], c[-1] + 1)
    a = picture(ink[q], keep[q])
    im = Image.new("L", (a.shape[1] + 40, a.shape[0] + 100), 0)
    im.paste(Image.fromarray(a), (20, 20))
    d, y = ImageDraw.Draw(im), a.shape[0] + 50
    d.rectangle((20, y, 20 + round(10 / PICTURE), y + 8), fill=255)
    d.text((30 + round(10 / PICTURE), y - 16), "1 cm", fill=255, font=font(32))
    im.save(path)


def banner(cols, ink, mask, path, level, mm=PICTURE):
    """Draw the whole scroll with column numbers. Solid gap lines beat the noise level, dashed ones do not."""
    k = max(1, int(np.ceil(ink.shape[1] / 30000)))
    a = Image.fromarray(picture(ink, mask)).reduce(k)
    mm, top = mm * k, 90
    im = Image.new("RGB", (a.size[0], a.size[1] + top), 0)
    im.paste(a.convert("RGB"), (0, top))
    d, h = ImageDraw.Draw(im), a.size[1]
    for i, (l, r) in enumerate(cols, 1):
        if l[2] is not None:
            for y in range(0, h, 40):
                f = lambda v: (l[0] + l[1] * (v - h / 2) * mm) / mm
                if l[2] >= level or y % 80 == 0:
                    d.line((f(y), y + top, f(min(y + 40, h)), min(y + 40, h) + top), fill=(230, 60, 40), width=5)
        a0, b0 = max(l[0], 0), min(r[0], ink.shape[1] * PICTURE)
        d.text(((a0 + b0) / 2 / mm, 45), str(i), fill=(255, 210, 60), font=font(64), anchor="mm")
    im.save(path)
    return im
