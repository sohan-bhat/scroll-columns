"""Find and number the lines of text inside every column."""
import numpy as np
from scipy import ndimage as nd
import find

MM = 0.2                                 # mm per pixel of the ink strip
TILTS = np.arange(-0.06, 0.0601, 0.005)  # mm down per mm to the right
PITCHES = np.arange(4.0, 10.01, 0.2)     # line spacings tried in mm
PARTS = 8                                # upright bands of a column that each vote once


def level(ink, mask, left, right, trim=4.0):
    """Return a column moved so that the left gap line stands upright, as ink and mask bands of equal width."""
    h, w = ink.shape
    y = (np.arange(h) - (h - 1) / 2) * MM
    a, b = [(x + s * y) / MM for x, s in (left, right)]
    n = max(4 * PARTS, int(np.median(b - a) - 2 * trim / MM))
    c = np.rint(a[:, None] + trim / MM + np.arange(n)).astype(int)
    ok = (c >= 0) & (c < w)
    c = np.clip(c, 0, w - 1)
    r = np.arange(h)[:, None]
    return ink[r, c] * ok, mask[r, c] & ok


def bands(ink, mask):
    """Return ink and papyrus sums per row for upright bands, with ink limited where noise is dense."""
    s = nd.gaussian_filter(ink.astype("f4"), (0.35 / MM, 1.2 / MM))
    m = nd.gaussian_filter(mask.astype("f4"), (8 / MM, 8 / MM)) + 1e-3
    loc = nd.gaussian_filter(s * mask, (8 / MM, 8 / MM)) / m
    v = np.minimum(s / np.maximum(loc, 0.25 * np.median(loc[mask]) if mask.any() else 1), 4) * mask
    ed = np.linspace(0, ink.shape[1], PARTS + 1).astype(int)
    mid = (ed[:-1] + ed[1:]) / 2 - ink.shape[1] / 2
    return np.add.reduceat(v, ed[:-1], 1), np.add.reduceat(mask.astype("f4"), ed[:-1], 1), mid * MM


def profile(b, m, mid, tilt, shifts=None):
    """Return how much more ink every row holds than the rows around, on a scale where 1 is the mean ink."""
    n = len(b)
    p, q = np.zeros(n, "f4"), np.zeros(n, "f4")
    for i, u in enumerate(mid):
        d = int(round(-tilt * u / MM)) + (0 if shifts is None else int(shifts[i]))
        a, z = max(0, d), min(n, n + d)
        p[a:z] += b[a - d: z - d, i]
        q[a:z] += m[a - d: z - d, i]
    top = m.max(0).sum() + 1e-3
    full = np.clip(q / (0.35 * top), 0, 1)
    r = p / np.maximum(q, 0.1 * top)
    k = 2.6 / MM
    base = nd.gaussian_filter1d(r * full, k) / np.maximum(nd.gaussian_filter1d(full, k), 1e-2)
    return (nd.gaussian_filter1d(r, 0.7 / MM) - base) * full


def tilt_profiles(args):
    """Return the row profile of one column at every tilt."""
    ink, mask, seed = args
    b, m, mid = bands(ink, mask)
    shifts = None if seed is None else np.random.default_rng(seed).integers(0, int(12 / MM), PARTS)
    return np.stack([profile(b, m, mid, t, shifts) for t in TILTS])


def tilts(ps, mu=4000.0):
    """Pick one tilt per column so that lines stay sharp and neighboring columns tilt alike."""
    e = (np.maximum(ps, 0) ** 2).sum(2)
    e = e / np.median(e.max(1))
    turn = -mu * (TILTS[:, None] - TILTS[None]) ** 2 / 10
    f, back = e[0], []
    for q in e[1:]:
        t = turn + f
        back.append(t.argmax(1))
        f = t.max(1) + q
    k = [int(f.argmax())]
    for b in back[::-1]:
        k.append(int(b[k[-1]]))
    return np.array(k[::-1])


def chain(p, pitch, tol=0.2, lam=6.0):
    """Return evenly spaced rows with the highest total for every column of a stack of profiles."""
    c, n = p.shape
    step = np.arange(int(pitch * (1 - tol) / MM), int(np.ceil(pitch * (1 + tol) / MM)) + 1)
    cost = lam * (step * MM / pitch - 1) ** 2
    best, back = p.copy(), np.full((c, n), -1)
    for y in range(step[0], n):
        s = step[step <= y]
        v = best[:, y - s] - cost[: len(s)]
        j = v.argmax(1)
        g = v[np.arange(c), j]
        best[:, y] += np.maximum(g, 0)
        back[:, y] = np.where(g > 0, y - s[j], -1)
    rows = []
    for i, y in enumerate(best.argmax(1)):
        r = []
        while y >= 0:
            r.append(int(y))
            y = back[i, y]
        rows.append(r[::-1])
    return rows, best.max(1)


def spacing(p):
    """Return the line spacing in mm that fits all columns of a scroll best, and the fit per spacing."""
    t = np.array([chain(p[:, ::1], q)[1].sum() for q in PITCHES])
    return float(PITCHES[int(t.argmax())]), t


def ends(gaps, mask):
    """Return the left and right line of every column, with papyrus edges standing in for the outer lines."""
    x = np.where(mask.any(0))[0] * MM
    g = [(float(a[0]), float(a[1])) for a in gaps]
    if not g:
        return [((x[0], 0.0), (x[-1], 0.0))]
    g = [(min(x[0], g[0][0] - 1), g[0][1]), *g, (max(x[-1], g[-1][0] + 1), g[-1][1])]
    return list(zip(g[:-1], g[1:]))


def find_lines(cut, pool, pitch=None):
    """Find the lines in a list of upright columns from level().

    Returns per column the tilt and the lines as (mm below the top at the column middle, score), then the line
    spacing and the noise level, which 95 % of lines miss when the bands of every column move up or down at random.
    """
    h = max(i.shape[0] for i, _ in cut)
    cut = [[np.pad(a, ((0, h - a.shape[0]), (0, 0))) for a in c] for c in cut]
    real = np.stack(pool.map(tilt_profiles, [(i, m, None) for i, m in cut], chunksize=1))
    fake = np.stack(pool.map(tilt_profiles, [(i, m, k) for k, (i, m) in enumerate(cut)], chunksize=1))
    n, k = np.arange(len(cut)), tilts(real)
    p, q = real[n, k], fake[n, tilts(fake)]
    pitch = pitch or spacing(p)[0]
    noise = float(np.percentile([q[i, y] for i, r in enumerate(chain(q, pitch)[0]) for y in r], 95))
    out = []
    for i, r in enumerate(chain(p, pitch)[0]):
        out.append((float(TILTS[k[i]]), [(y * MM, float(p[i, y])) for y in r]))
    return out, pitch, noise


def number(x, y, height, left, right, found, pitch):
    """Return the line number of points in mm inside one column, 0 between lines, and the distance to that line."""
    tilt, rows = found
    if not rows:
        return np.zeros(np.broadcast(x, y).shape, "u1"), np.full(np.broadcast(x, y).shape, np.inf)
    v = y - height / 2
    mid = (left[0] + right[0]) / 2 + (left[1] + right[1]) / 2 * v
    d = np.stack([y - (r + tilt * (x - mid)) for r, _ in rows])
    j = np.abs(d).argmin(0)
    d = np.take_along_axis(d, j[None], 0)[0]
    return np.where(np.abs(d) <= 0.6 * pitch, j + 1, 0).astype("u1"), d
