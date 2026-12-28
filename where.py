"""Turn a column and line number into a scan position, or a scan position into a column and line number."""
import argparse
import csv
import json
import sys
from pathlib import Path
import numpy as np
import tifffile
import strip


def address(run, point):
    """Return the column, the line and the distance in voxels of the mesh cell nearest to a scan position."""
    best = (np.inf, 0, 0)
    for folder in sorted((run / "meshes").glob("*.tifxyz")):
        meta = json.loads((folder / "meta.json").read_text())
        lo, hi = np.array(meta["bbox"])
        if np.linalg.norm(np.maximum(0, np.maximum(lo - point, point - hi))) >= best[0]:
            continue
        a = strip.read_mesh(folder)[0]
        d = np.linalg.norm(a - point[:, None, None], axis=0)
        i = np.nanargmin(d)
        if d.flat[i] < best[0]:
            best = (float(d.flat[i]), meta["column"], int(tifffile.imread(run / "lines" / f"{folder.stem}.tif").flat[i]))
    return best[1], best[2], best[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path, help="output folder of columns.py")
    p.add_argument("address", nargs="?", help="column and line, such as 134.7")
    p.add_argument("--at", type=float, nargs=3, metavar=("X", "Y", "Z"), help="scan position in voxels")
    a = p.parse_args()
    if not (a.run / "lines.csv").is_file():
        sys.exit(f"error: {a.run} holds no lines.csv. Run columns.py first.")
    if a.at:
        c, n, d = address(a.run, np.array(a.at))
        print(f"column {c}, " + (f"line {n}" if n else "between lines") + f", {d:.0f} voxels from the mesh")
        return
    if not a.address:
        sys.exit("error: no address given. Add one such as 134.7 or use --at X Y Z.")
    for r in csv.DictReader((a.run / "lines.csv").open()):
        if f"{r['column']}.{r['line']}" == a.address:
            for k in ("first", "middle", "last"):
                print(f"{k:6s} x {r[k + '_x']} y {r[k + '_y']} z {r[k + '_z']}")
            return
    sys.exit(f"error: {a.address} is not in {a.run / 'lines.csv'}. Check the column and line number.")


if __name__ == "__main__":
    main()
