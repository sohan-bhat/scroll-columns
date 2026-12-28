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


def shear(a, s, pad):
    h, w = a.shape
    o = np.zeros((h, w + 2 * pad), "f4")
    sh = np.rint(s * (np.arange(h) - (h - 1) / 2)).astype(int)
    for r in range(h):
        o[r, pad - sh[r]: pad - sh[r] + w] = a[r]
    return o


def _slant(args):
    e, w, s, pad, shifts = args
    h, n0 = e.shape
    ed = np.linspace(0, h, BLOCKS + 1).astype(int)
    n, x, f = n0 + 2 * pad, np.arange(pad, pad + n0), int(FLANK / GRID)
    ce, cw = [np.add.reduceat(shear(a, s, pad), ed[:-1], 0) for a in (e, w)]
    if shifts is not None:
        ce, cw = [np.stack([np.roll(r, t) for r, t in zip(a, shifts)]) for a in (ce, cw)]
    ce, cw = [np.pad(np.cumsum(a, 1), ((0, 0), (1, 0))) for a in (ce, cw)]

    def mean(a, b):
        a, b = np.clip(a, 0, n), np.clip(b, 0, n)
        q = cw[:, b] - cw[:, a]
        return (ce[:, b] - ce[:, a]) / np.maximum(q, 1e-3), q

    best, width = np.full(n0, -9, "f4"), np.zeros(n0, "f4")
    for wd in WIDTHS:
        c = int(round(wd / 2 / GRID))
        (i, qi), (l, _), (r, _) = mean(x - c, x + c), mean(x - c - f, x - c), mean(x + c, x + c + f)
        full = np.clip(qi / (np.diff(ed)[:, None] * 2 * c), 0, 1)
        v = np.clip(0.5 * np.minimum(l, r) + 0.25 * (l + r) - i, -0.6, 0.6) * full
        q = v.sum(0) / np.maximum(full.sum(0), BLOCKS / 4)
        u = q > best
        best[u], width[u] = q[u], wd
    return best, width


def gap_scores(e, w, seed=None, pool=None):
    """Score every place and slant by how much less text a gap holds than both sides.

    With a seed the row bands move sideways by random amounts, which breaks real gaps and gives a noise level.
    """
    pad = int(SLANTS.max() * e.shape[0] / 2) + 2
    shifts = None if seed is None else np.random.default_rng(seed).integers(0, e.shape[1] + 2 * pad, BLOCKS)
    r = list((pool.map if pool else map)(_slant, [(e, w, s, pad, shifts) for s in SLANTS]))
    return np.stack([a for a, _ in r]), np.stack([b for _, b in r])


def chain(best, width, pitch, lam=15.0, mu=60.0, tol=0.35, step=2, cost=0.0):
    """Pick the best row of gaps near the given spacing and return (x mm, slant, score, width mm)."""
    xs = np.arange(0, best.shape[1], step)
    q, n, p = best[:, xs] - cost, len(xs), pitch / GRID
    lo, hi = int(p * (1 - tol) / step), int(p * (1 + tol) / step)
    d = np.arange(lo, hi + 1)
    far = -lam / 4 * (d * step / p - 1) ** 2
    turn = -mu * (SLANTS[:, None] - SLANTS[None]) ** 2
    f, back = np.full(q.shape, -1e9), np.full(q.shape + (2,), -1)
    for j in range(n):
        base = np.zeros(len(SLANTS))
        if j >= lo:
            dd = d[d <= j]
            prev = f[:, j - dd] + far[: len(dd)]
            bi, bv = prev.argmax(1), prev.max(1)
            tot = turn + bv
            ps, tv = tot.argmax(1), tot.max(1)
            u = tv > 0 if j < hi else np.ones(len(SLANTS), bool)
            base = np.where(u, tv, 0)
            back[u, j, 0], back[u, j, 1] = ps[u], j - dd[bi[ps[u]]]
        f[:, j] = base + q[:, j]
    tail = max(0, n - hi)
    s, j = np.unravel_index(f[:, tail:].argmax(), f[:, tail:].shape)
    j += tail
    total, out = float(f[s, j]), []
    while j >= 0:
        x = xs[j]
        out.append((x * GRID, float(SLANTS[s]), float(best[s, x]), float(width[s, x])))
        s, j = back[s, j]
    return out[::-1], total


def center(e, w, gaps, reach=5.0, turn=0.06, blur=4.0):
    """Move every line to where the blurred text strength along the line is lowest.

    A wide blur finds the middle of the gap and a narrow blur steers the line between letters.
    """
    h, n = e.shape
    k = (0, blur / GRID)
    a = smooth(e, k) / np.maximum(smooth(w, k), 0.05)
    known = w > 0
    y = (np.arange(h) - (h - 1) / 2)
    dx = np.arange(-reach, reach + 0.1, GRID)
    ds = np.arange(-turn, turn + 1e-6, 0.004)
    out = []
    for x, s, q, wd in gaps:
        best = (np.inf, x, s)
        for t in s + ds:
            if abs(t) > 0.16:
                continue
            c = np.rint((x + dx[:, None]) / GRID + t * y).astype(int)
            ok = (c >= 0) & (c < n)
            c = np.clip(c, 0, n - 1)
            ok &= known[np.arange(h), c]
            m = np.where(ok, a[np.arange(h), c], 0).sum(1) / np.maximum(ok.sum(1), h / 4)
            m += 0.002 * (dx / reach) ** 2 + 0.002 * ((t - s) / turn) ** 2
            i = int(m.argmin())
            if m[i] < best[0]:
                best = (m[i], x + dx[i], t)
        out.append((float(best[1]), float(best[2]), q, wd))
    return out


def _total(args):
    scores, p, step = args
    return sum(chain(b, w, p, step=step, cost=0.1)[1] for b, w in scores)


def spacing(scores, pool=None):
    """Return the column spacing in mm that fits all strips of one scroll best, and the fit."""
    go = pool.map if pool else map
    small = [(b.astype("f4"), w) for b, w in scores]
    coarse = PITCHES[::4]
    t = list(go(_total, [(small, p, 8) for p in coarse]))
    p = coarse[int(np.argmax(t))]
    fine = np.arange(p - 4, p + 4.1, 1)
    t = list(go(_total, [(small, q, 5) for q in fine]))
    return float(fine[int(np.argmax(t))]), float(max(t))
