"""Measure how much letter ink the cuts of a finished output folder cross."""
import argparse
from pathlib import Path
import numpy as np

MM = 0.2


def crossed(ink, mask, x, slant, half=0.5):
    """Return mm of ink under a line, averaged over a band 1 mm wide."""
    h, w = ink.shape
    y = (np.arange(h) - (h - 1) / 2) * MM
    c = np.rint((x + slant * y) / MM).astype(int)
    total = []
    for d in range(-int(half / MM), int(half / MM) + 1):
        q = np.clip(c + d, 0, w - 1)
        total.append((ink[np.arange(h), q] * mask[np.arange(h), q]).sum())
    return np.mean(total) * MM


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", nargs="+", type=Path, help="output folders of columns.py")
    for run in p.parse_args().runs:
        z = np.load(run / "strip.npz")
        ink, mask, gaps = z["ink"] / 255.0, z["mask"], z["gaps"]
        width = ink.shape[1] * MM
        gaps = gaps[(gaps[:, 0] > 20) & (gaps[:, 0] < width - 20)]
        even = np.mean([crossed(ink, mask, x, 0) for x in np.arange(z["pitch"] / 2, width, z["pitch"])])
        for name, g in (("sure", gaps[gaps[:, 2] >= z["level"]]), ("all", gaps)):
            lean = np.mean([crossed(ink, mask, x, s) for x, s, *_ in g])
            up = np.mean([crossed(ink, mask, x, 0) for x, *_ in g])
            print(f"{run.name} {name} {len(g)} gaps, mm of ink per cut, leaning {lean:.1f}, upright {up:.1f}, equal spacing {even:.1f}")


if __name__ == "__main__":
    main()
