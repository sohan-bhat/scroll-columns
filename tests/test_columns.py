import csv
import json
import sys
from pathlib import Path
import numpy as np
import pytest
import tifffile
from PIL import Image

sys.path.insert(0, str(Path(__file__).parents[1]))
import columns
import lines
import score
import strip
import where

VOXEL_UM, STEP, LEAN, PITCH = 9.6, 20, 0.06, 70.0
CELL = VOXEL_UM * STEP / 1000


def fake_scroll(folder, pieces=2, width_mm=420, height_mm=150):
    """Write a rolled sheet with leaning text columns, cut into pieces, and return the gap places."""
    h, w = int(height_mm / CELL), int(width_mm / CELL)
    x = np.arange(w) * CELL
    r = 30 - x / width_mm * 10
    turn = np.cumsum(CELL / r)
    y = (np.arange(h) - (h - 1) / 2) * CELL
    pts = np.stack([np.broadcast_to(50 + r * np.cos(turn), (h, w)), np.broadcast_to(50 + r * np.sin(turn), (h, w)),
                    np.broadcast_to((np.arange(h) * CELL + 5)[:, None], (h, w))]) / VOXEL_UM * 1000
    rng, k = np.random.default_rng(0), 4
    yy, xx = np.arange(h * k) * CELL / k, np.arange(w * k) * CELL / k
    ink = np.full((h * k, w * k), 35, "u1")
    for i, top in enumerate(np.arange(8, height_mm - 10, 6.5)):
        lean = LEAN * (top - height_mm / 2)
        for a in np.arange(0, width_mm, 3.6):
            if (a + 1.3 - lean - 20) % PITCH > 14 and rng.random() < 0.9:
                q = (yy >= top) & (yy < top + 2.6), (xx >= a) & (xx < a + 2.4)
                ink[np.ix_(*q)] = 230
    gaps = np.arange(27, width_mm, PITCH)
    rows = []
    for p, (a, b) in enumerate(zip(np.linspace(0, w, pieces + 1).astype(int)[:-1], np.linspace(0, w, pieces + 1).astype(int)[1:])):
        d = folder / f"piece{p}"
        d.mkdir()
        for c, v in zip("xyz", pts[:, :, a:b]):
            tifffile.imwrite(d / f"{c}.tif", v.astype("f4"))
        (d / "meta.json").write_text(json.dumps(dict(format="tifxyz", type="seg", uuid=d.name, scale=[1 / STEP] * 2)))
        Image.fromarray(ink[:, a * k: b * k]).save(folder / f"piece{p}.png")
        rows.append(f"{d.name},piece{p}.png")
    (folder / "list.csv").write_text("\n".join(rows))
    return pts, gaps


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("scroll")
    pts, gaps = fake_scroll(folder)
    columns.main([str(folder / "list.csv"), str(folder / "out"), "--voxel-um", str(VOXEL_UM), "--workers", "2"])
    return folder, pts, gaps


def test_gaps_are_found_where_the_text_stops(run):
    folder, _, gaps = run
    found = np.load(folder / "out/strip.npz")["gaps"]
    assert len(found) == len(gaps)
    assert np.abs(found[:, 0] - gaps).max() < 3
    assert np.abs(found[1:-1, 1] - LEAN).max() < 0.03


def test_every_cell_lands_in_exactly_one_column(run):
    folder, pts, _ = run
    got = []
    for m in sorted((folder / "out/meshes").iterdir()):
        a, step = strip.read_mesh(m)
        assert round(step) == STEP
        got.append(a[:, np.isfinite(a[0])].T)
    got = np.concatenate(got)
    want = pts.reshape(3, -1).T
    assert len(got) == len(want)
    assert np.allclose(got[np.lexsort(got.T)], want[np.lexsort(want.T)].astype("f4"), atol=0.01)


def test_meshes_and_images_share_numbered_names(run):
    folder, _, gaps = run
    names = [m.name for m in sorted((folder / "out/meshes").iterdir())]
    assert names == [f"column_{i:02d}.tifxyz" for i in range(1, len(gaps) + 2)]
    assert [p.stem for p in sorted((folder / "out/images").iterdir())] == [n[:-7] for n in names]
    assert (folder / "out/banner.png").is_file()
    table = list(csv.DictReader((folder / "out/columns.csv").open()))
    assert [r["column"] + ".tifxyz" for r in table] == names


def test_lines_are_counted_from_the_top(run):
    folder, _, gaps = run
    rows = list(csv.DictReader((folder / "out/lines.csv").open()))
    want = len(np.arange(8, 140, 6.5))
    for c in range(1, len(gaps) + 2):
        z = [float(r["middle_z"]) * VOXEL_UM / 1000 - 5 for r in rows if r["column"] == str(c)]
        assert len(z) == want
        assert np.abs(np.array(z) - np.arange(8, 140, 6.5) - 1.3).max() < 1


def test_an_address_leads_to_the_scan_and_back(run):
    folder, *_ = run
    rows = list(csv.DictReader((folder / "out/lines.csv").open()))
    for r in rows[5::40]:
        c, n, d = where.address(folder / "out", np.array([float(r["middle_" + k]) for k in "xyz"]))
        assert (c, n) == (int(r["column"]), int(r["line"]))
        assert d < 1


def test_a_full_output_folder_is_kept(run):
    folder, *_ = run
    with pytest.raises(SystemExit, match="already holds files"):
        columns.main([str(folder / "list.csv"), str(folder / "out"), "--voxel-um", "9.6"])


def test_a_missing_ink_map_is_named(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "list.csv").write_text("a,b.png")
    with pytest.raises(SystemExit, match="b.png does not exist"):
        columns.main([str(tmp_path / "list.csv"), str(tmp_path / "out"), "--voxel-um", "9.6"])


def test_score_counts_letters_in_the_right_column():
    rows = np.array([[1, 10, 12, 50, 52], [1, 30, 32, 50, 52], [2, 60, 62, 50, 52], [2, 44, 46, 50, 52.0]])
    assert score.score(rows, [(45, 0)], 100) == (3, 1, 4)
    assert score.score(rows, [(40, 0)], 100) == (4, 0, 4)


def test_score_counts_letters_with_the_right_line():
    rows = np.array([[1, 10, 12, 20, 22], [1, 20, 22, 20, 22], [1, 10, 12, 30, 32.0]])
    edges = [((0.0, 0.0), (50.0, 0.0))]
    found = [(0.0, [(21.0, 1.0), (31.0, 1.0)])]
    assert score.address(rows, np.array([2, 2, 3]), edges, found, 10, 100) == (3, 1, 0, 3)
    assert score.address(rows, np.array([1, 3, 2]), edges, found, 10, 100) == (2, 1, 1, 3)
