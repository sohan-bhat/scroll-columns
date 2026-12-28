"""Score the finder on PHerc. 1667 against letters whose column numbers come from the published edition."""
import argparse
import csv
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from PIL import Image
import find
import lines
import score

SCAN_UM = 2.399
FULL = 8  # the letter boxes use pixels of the full map and the downloaded maps are 8 times smaller


def one(args):
    path, width = args
    ink, mask = find.letters(path, width / Image.open(path).size[0])
    e, w = find.line_energy(ink, mask)
    return path.stem.split("_", 1)[1], e, w, find.gap_scores(e, w), ink, mask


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
    truth, total, outside = score.read_letters(a.letters), {}, 0
    with Pool(6) as pool:
        r = pool.map(one, list(zip(paths, width)), chunksize=1)
        pitch, _ = find.spacing([x[3] for x in r], pool)
    print(f"spacing {pitch:.0f} mm")
    upright = np.argmin(abs(find.SLANTS))
    out = csv.writer(open("scores.csv", "w", newline=""))
    out.writerow(["segment", "method", "right_column", "cut", "letters"])
    cut = []
    for name, e, w, (b, wd), ink, mask in r:
        if name not in truth:
            continue
        rows = truth[name]
        at = [np.clip((rows[:, i] + rows[:, i + 1]) / 2 / lines.MM, 0, n - 1).astype(int) for i, n in ((3, mask.shape[0]), (1, mask.shape[1]))]
        here = mask[at[0], at[1]]
        outside += int((~here).sum())
        truth[name] = rows[here]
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
        edge = lines.ends(ways["scroll-columns"], mask)
        cut.append((name, edge, ink.shape[0] * lines.MM, [lines.level(ink, mask, *q) for q in edge]))
    print(f"{outside} letters lie outside the papyrus of these maps and are left out")
    for k, (good, c, n) in total.items():
        print(f"{k:16s} {good} of {n} letters in the right column, {good / n:.1%}, {c} letters cut")
    with Pool(6) as pool:
        found, line_mm, _ = lines.find_lines([q for *_, c in cut for q in c], pool)
    print(f"line spacing {line_mm:.1f} mm")
    sums, i = np.zeros((2, 4), int), 0
    for name, edge, height, c in cut:
        even = [(0.0, [(y, 1.0) for y in np.arange(np.argmax(m.any(1)) * lines.MM + line_mm / 2, height, line_mm)]) for _, m in c]
        rows = truth[name]
        for k, f in enumerate((found[i: i + len(c)], even)):
            sums[k] += score.address(rows[:, :5], rows[:, 5].astype(int), edge, f, line_mm, height)
        i += len(c)
    for k, (good, columns, same, n) in zip(("scroll-columns", "equal line spacing"), sums):
        print(f"{k:18s} {good} of {n} letters in the right column and line, {good / n:.1%}, same first line in {same} of {columns} columns")


if __name__ == "__main__":
    main()
