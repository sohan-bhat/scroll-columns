"""Find the slanted gaps between text columns in an ink map of an unrolled scroll."""
import numpy as np
from PIL import Image
from scipy import ndimage as nd

Image.MAX_IMAGE_PIXELS = None
GRID = 0.4                              # mm per pixel of the search grid
SLANTS = np.arange(-0.13, 0.131, 0.013)  # sideways mm per mm down
WIDTHS = (10, 13, 16)                   # gap widths in mm
FLANK = 18                              # mm of text compared on each side of a gap
BLOCKS = 12                             # row bands that each vote once
PITCHES = np.arange(45, 111, 1.0)       # column spacings tried in mm


def smooth(a, sigma):
    return nd.gaussian_filter(a.astype("f4"), sigma, truncate=3)


def letters(path, mm_px, out=0.2):
    """Return the share of letter sized ink and the papyrus mask on a 0.2 mm grid."""
    im = Image.open(path).convert("L")
    k = max(1, int(0.06 / mm_px))
    a = np.asarray(im.reduce(k) if k > 1 else im)
    px = im.size[0] * mm_px / a.shape[1]
    lab, n = nd.label(a > 110, np.ones((3, 3)))
    area = np.bincount(lab.ravel(), minlength=n + 1) * px * px
    keep = area >= 0.25
    keep[0] = False
    size = (int(a.shape[1] * px / out), int(a.shape[0] * px / out))

    def box(m):
        return np.asarray(Image.fromarray((m * 255).astype("u1")).resize(size, Image.BOX), "f4") / 255

    return box(keep[lab]), nd.binary_opening(box(a > 14) > 0.5, iterations=3)


def half(a):
    a = a[: a.shape[0] // 2 * 2, : a.shape[1] // 2 * 2]
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def line_energy(ink, mask, mm=0.2):
    """Return the strength of horizontal text lines and the weight of every pixel."""
    s = smooth(ink, (0.35 / mm, 1.2 / mm))
    hp = half(np.abs(s - smooth(s, (2.6 / mm, 0))) * mask)
    v = half(mask.astype("f4"))
    k = (12 / GRID, 25 / GRID)
    loc = smooth(hp, k) / np.maximum(smooth(v, k), 1e-3)
    mid = np.median(loc[v > 0.5])
    e = np.where(v > 0.5, np.minimum(hp / np.maximum(loc, 0.25 * mid), 3), 0)
    w = np.clip(loc / mid, 0.2, 1.5) * v
    return e * w, w
