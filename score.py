"""Score found column gaps against letters that papyrologists assigned to numbered columns."""
import csv
from collections import Counter, defaultdict
import numpy as np
from scipy.optimize import linear_sum_assignment
import lines


def read_letters(path, um=2.399):
    """Return per segment the column and box in mm of every letter, followed by the line number."""
    out = defaultdict(list)
    for r in csv.DictReader(open(path)):
        if r["state"] in ("certain", "uncertain"):
            out[r["segment"]].append([int(r["column"])] + [float(r[k]) * um / 1000 for k in ("box_x0", "box_x1", "box_y0", "box_y1")] + [int(r["line"])])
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


def address(rows, true, edges, found, pitch, height):
    """Return letters in the right column and line, columns, columns whose count starts like the edition, and letters.

    The count starts at the first line found, so every column may differ from the edition by one fixed number.
    """
    x, y = (rows[:, 1] + rows[:, 2]) / 2, (rows[:, 3] + rows[:, 4]) / 2
    col, line = np.full(len(rows), -1), np.zeros(len(rows), int)
    for c, ((a, b), f) in enumerate(zip(edges, found)):
        v = y - height / 2
        i = (x >= a[0] + a[1] * v) & (x < b[0] + b[1] * v)
        col[i], line[i] = c, lines.number(x[i], y[i], height, a, b, f, pitch)[0]
    good = same = 0
    cols = set(rows[:, 0])
    for t in cols:
        m = rows[:, 0] == t
        ok = m & (col == Counter(col[m]).most_common(1)[0][0]) & (line > 0)
        if ok.any():
            shift, n = Counter((true[ok] - line[ok]).tolist()).most_common(1)[0]
            good, same = good + n, same + (shift == 0)
    return good, len(cols), same, len(rows)
