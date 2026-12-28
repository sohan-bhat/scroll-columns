# scroll-columns

Cuts an unrolled Herculaneum scroll into text columns and gives every line a column and line number tied to the scan

![PHerc. Paris 4 with 143 numbered columns](figures/paris4-banner.jpg)

## Install

```sh
git clone https://github.com/sohan-bhat/scroll-columns
cd scroll-columns
pip install -r requirements.txt
```

## Commands

```sh
python download.py paris4 data/paris4
python columns.py data/paris4/pieces.csv out/paris4 --voxel-um 2.4
python where.py out/paris4 134.7
python where.py out/paris4 --at 14735.8 18042.6 56352.4
python crossing.py out/paris4

python download.py pherc1667 data/pherc1667
python evaluate.py data/pherc1667/2.4um data/pherc1667/letters.csv

python -m pytest tests
```

For your own scroll, write a csv file with a tifxyz folder and an ink map per line, in reading order from the outer turn to the core.

[RESULTS.md](RESULTS.md) holds the tests, limits and credits, and the [release](https://github.com/sohan-bhat/scroll-columns/releases) holds the finished columns and lines of two scrolls.
