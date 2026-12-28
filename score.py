"""Score found column gaps against letters that papyrologists assigned to numbered columns."""
import csv
from collections import defaultdict
import numpy as np
from scipy.optimize import linear_sum_assignment


def read_letters(path, um=2.399):
    out = defaultdict(list)
    for r in csv.DictReader(open(path)):
        if r["state"] in ("certain", "uncertain"):
            out[r["segment"]].append([int(r["column"])] + [float(r[k]) * um / 1000 for k in ("box_x0", "box_x1", "box_y0", "box_y1")])
    return {k: np.array(v) for k, v in out.items()}


def score(rows, gaps, height):
    """Return letters in the right column, letters cut by a line and the letter count."""
    y = (rows[:, 3] + rows[:, 4]) / 2 - height / 2
    lines = np.array([[x + s * y for x, s, *_ in gaps]]).reshape(len(gaps), len(y)) if gaps else np.zeros((0, len(y)))
    mid = (rows[:, 1] + rows[:, 2]) / 2
    found = (lines < mid).sum(0)
    cut = ((lines > rows[:, 1]) & (lines < rows[:, 2])).any(0)
    cols = sorted(set(rows[:, 0]))
    m = np.array([[np.sum((rows[:, 0] == c) & (found == k)) for k in range(len(gaps) + 1)] for c in cols])
    i, j = linear_sum_assignment(-m)
    return int(m[i, j].sum()), int(cut.sum()), len(rows)
