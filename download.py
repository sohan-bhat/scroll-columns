"""Download the open Vesuvius Challenge data used in RESULTS.md."""
import argparse
import io
import json
import re
from multiprocessing.pool import ThreadPool
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
import tifffile

BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/"
LETTERS = "https://raw.githubusercontent.com/nerln/pherc1667-letters/main/data/letters.csv"
MODEL = {"2.4um": "20260417190342-new_canon", "1.1um": "20260709123958-mrg20736"}


def get(url):
    with urlopen(url, timeout=120) as r:
        return r.read()


def names(prefix):
    text = get(f"{BUCKET}?list-type=2&delimiter=/&max-keys=1000&prefix={quote(prefix)}").decode()
    return re.findall(r"<Prefix>([^<]+/)</Prefix>", text)[1:], re.findall(r"<Key>([^<]+)</Key>", text)


def ink(segment, model, out, t2=False):
    _, keys = names(segment + "ink-detection/downsampled/")
    keys = [k for k in keys if MODEL[model] in k and ("-t2-" in k) == t2]
    if keys and not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(get(BUCKET + quote(keys[0])))
    return bool(keys)


def mesh(segment, out, thin):
    """Save every fourth cell, which cuts 11.1 GB to 0.5 GB."""
    folder = next(p for p in names(segment + "mesh/")[0] if p.endswith("-on-20260411134726-2.4um.tifxyz/"))
    if (out / "meta.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    for k in "xyz":
        a = tifffile.imread(io.BytesIO(get(BUCKET + quote(folder) + f"{k}.tif")))
        tifffile.imwrite(out / f"{k}.tif", a[::thin, ::thin].copy(), compression="zlib")
    meta = json.loads(get(BUCKET + quote(folder) + "meta.json"))
    meta["scale"] = [s / thin for s in meta["scale"]]
    (out / "meta.json").write_text(json.dumps(meta))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scroll", choices=["paris4", "pherc1667"])
    p.add_argument("out", type=Path)
    a = p.parse_args()
    if a.scroll == "pherc1667":
        segments, _ = names("PHerc1667/segments/")

        def one(s):
            for m in MODEL:
                ink(s, m, a.out / m / f"PHerc1667_{s.split('/')[2]}.jpg", t2=True)

        ThreadPool(8).map(one, segments)
        (a.out / "letters.csv").write_bytes(get(LETTERS))
    else:
        segments = [s for s in names("PHercParis4/segments/")[0] if s.split("/")[2].startswith("20260701")]

        def one(s):
            n = s.split("/")[2]
            ink(s, "2.4um", a.out / f"{n}.jpg")
            mesh(s, a.out / n, 4)
            print(n, flush=True)

        ThreadPool(4).map(one, segments)
        rows = [s.split("/")[2] for s in sorted(segments, reverse=True)]
        (a.out / "pieces.csv").write_text("".join(f"{n},{n}.jpg\n" for n in rows))
    print(f"saved {len(segments)} segments in {a.out}")


if __name__ == "__main__":
    main()
