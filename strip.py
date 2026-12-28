"""Join tifxyz pieces of one unrolled scroll into a single strip by matching neighboring edges."""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import tifffile


def read_mesh(folder):
    """Return x, y, z as one array and the voxels per cell, with holes set to nan."""
    folder = Path(folder)
    a = np.stack([tifffile.imread(folder / f"{k}.tif").astype("f4") for k in "xyz"])
    a[:, (a <= -0.999).all(0) | (a[2] <= 0)] = np.nan
    return a, 1 / json.loads((folder / "meta.json").read_text())["scale"][0]


def edges(folder):
    """Return the first and last papyrus cell of every row."""
    a, step = read_mesh(folder)
    v = np.isfinite(a[0])
    rows = np.where(v.any(1))[0]
    if not len(rows):
        raise SystemExit(f"{folder} holds no surface. Remove this piece from the list.")
    zr = np.nanmedian(a[2][rows], 1)
    slope, top = np.polyfit(rows, zr, 1)
    left = v[rows].argmax(1)
    right = v.shape[1] - 1 - v[rows][:, ::-1].argmax(1)
    return dict(shape=v.shape, step=step, slope=slope, top=top, rows=rows, left=left, right=right,
                pl=a[:, rows, left], pr=a[:, rows, right])


def offset(a, b):
    """Return how many cells right of piece a the piece b starts, and the edge distance in cells."""
    order = np.argsort(b["pl"][2])
    z = b["pl"][2][order]
    j = order[np.clip(np.searchsorted(z, a["pr"][2]), 0, len(z) - 1)]
    ok = np.abs(b["pl"][2][j] - a["pr"][2]) < 2 * a["step"]
    if ok.sum() < 5:
        return None, np.inf
    d = np.linalg.norm(a["pr"][:, ok] - b["pl"][:, j[ok]], axis=0) / a["step"]
    near = d <= np.percentile(d, 40)
    dx = a["right"][ok] + d - b["left"][j[ok]]
    return float(np.median(dx[near])), float(np.median(d[near]))


def layout(folders, workers=6):
    """Place all pieces on one grid and return one record per piece plus the grid size."""
    with Pool(min(workers, len(folders))) as pool:
        e = pool.map(edges, folders, chunksize=1)
    x, out = 0.0, []
    for i, p in enumerate(e):
        gap = 0.0
        if i:
            dx, gap = offset(e[i - 1], p)
            if dx is None or gap > 60:
                dx, gap = e[i - 1]["shape"][1], float("nan")
            x += dx
        down = np.sign(p["slope"]) * p["top"] / p["step"] if abs(p["slope"]) > 0.5 * p["step"] else 0.0
        out.append(dict(path=str(folders[i]), x=x, y=down, shape=p["shape"], step=p["step"], gap=gap))
    x0, y0 = min(o["x"] for o in out), min(o["y"] for o in out)
    for o in out:
        o["x"], o["y"] = int(round(o["x"] - x0)), int(round(o["y"] - y0))
    size = (max(o["y"] + o["shape"][0] for o in out), max(o["x"] + o["shape"][1] for o in out))
    return out, size
