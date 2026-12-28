"""Score the finder on PHerc. 1667 against letters whose column numbers come from the published edition."""
import argparse
import csv
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from PIL import Image
import find
import score

SCAN_UM = 2.399
FULL = 8  # the letter boxes use pixels of the full map and the downloaded maps are 8 times smaller


def one(args):
    path, width = args
    ink, mask = find.letters(path, width / Image.open(path).size[0])
    e, w = find.line_energy(ink, mask)
    return path.stem.split("_", 1)[1], e, w, find.gap_scores(e, w)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("maps", type=Path, help="folder with one ink map per segment named PHerc1667_SEGMENT.jpg")
    p.add_argument("letters", type=Path, help="letters.csv from github.com/nerln/pherc1667-letters")
    p.add_argument("--sizes", type=Path, help="folder with the 2.399 um maps, needed when the maps come from another scan")
    a = p.parse_args()
    paths = sorted(a.maps.glob("PHerc1667_*.jpg"))
    if not paths:
        raise SystemExit(f"error: {a.maps} holds no PHerc1667_*.jpg. Run download.py first.")
    width = [Image.open((a.sizes or a.maps) / q.name).size[0] * FULL * SCAN_UM / 1000 for q in paths]
    truth, total = score.read_letters(a.letters), {}
    with Pool(6) as pool:
        r = pool.map(one, list(zip(paths, width)), chunksize=1)
        pitch, _ = find.spacing([x[3] for x in r], pool)
    print(f"spacing {pitch:.0f} mm")
    upright = np.argmin(abs(find.SLANTS))
    out = csv.writer(open("scores.csv", "w", newline=""))
    out.writerow(["segment", "method", "right_column", "cut", "letters"])
    for name, e, w, (b, wd) in r:
        if name not in truth:
            continue
        flat = np.full_like(b, -9)
        flat[upright] = b[upright]
        gaps = find.center(e, w, find.chain(b, wd, pitch)[0])
        ways = {"scroll-columns": find.center(e, w, gaps, reach=3.0, turn=0.012, blur=0.6),
                "upright gaps": find.chain(flat, wd, pitch)[0],
                "equal spacing": [(x, 0.0) for x in np.arange(pitch / 2, e.shape[1] * find.GRID, pitch)]}
        for k, g in ways.items():
            s = score.score(truth[name], g, e.shape[0] * find.GRID)
            out.writerow([name, k, *s])
            total[k] = total.get(k, np.zeros(3, int)) + s
    for k, (good, cut, n) in total.items():
        print(f"{k:16s} {good} of {n} letters in the right column, {good / n:.1%}, {cut} letters cut")


if __name__ == "__main__":
    main()
