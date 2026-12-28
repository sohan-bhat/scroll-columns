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
