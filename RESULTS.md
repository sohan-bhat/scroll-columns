# Results

The [2027 Grand Prize](https://scrollprize.org/prizes#2027-grand-prize) takes at most one tifxyz mesh per text column, numbered in winding order, with an image named after each mesh and one numbered banner of the whole scroll. This tool finds the columns in the ink map and writes that folder from any set of unrolled pieces, without a GPU and without hand marked cuts.

## Method

1. The pieces join into one strip, because the edge of one turn lies beside the edge of the next turn in the scan.
2. A filter keeps letter sized ink and measures how strong the horizontal text lines are at every place.
3. Every place and lean gets a score for how much less text a gap holds than the text on both sides.
4. The column spacing comes from the whole strip, and dynamic programming picks the best row of gaps near that spacing.
5. The same search runs three times on rows shifted by random amounts, which gives the noise level. Gaps above the level are solid lines in the banner and `yes` in `columns.csv`, and all other gaps are dashed and marked `check`.
6. Every mesh cell goes to exactly one column, so the columns together hold the whole surface except cells beside a join wider than three cells.

## Letters in the right column

I set all parameters on PHerc. Paris 4 and then scored PHerc. 1667, where [nerln](https://github.com/nerln/pherc1667-letters) placed 1,682 certain or uncertain letters of the published edition with the column number of every letter. After the first score of 98.6 % I changed how a line is centered, because a made-up test scroll showed a wrong lean, and the table holds the scores of the final code.

| Cuts | 2.4 um scan | 1.1 um scan, other ink model |
|---|---:|---:|
| scroll-columns | 1,650 of 1,682, 98.1 % | 1,651 of 1,682, 98.2 % |
| Same search, upright lines only | 1,651 of 1,682, 98.2 % | 1,650 of 1,682, 98.1 % |
| Equal spacing | 1,287 of 1,682, 76.5 % | 1,335 of 1,682, 79.4 % |

All misses in the 2.4 um scan lie on two of 14 segments, w032 and w037. The columns of PHerc. 1667 barely lean, so leaning lines bring no gain there.

## Whole scrolls

| | PHerc. Paris 4 | PHerc. 139 |
|---|---:|---:|
| Pieces joined | 28 | 118 |
| Length | 11.1 m | 9.8 m |
| Column spacing found | 79 mm | 75 mm |
| Columns | 143 | 132 |
| Gaps above the noise level | 55 of 142 | 46 of 131 |
| Ink crossed per cut at equal spacing | 20.1 mm | 13.9 mm |
| Ink crossed per cut, all gaps | 9.9 mm | 5.2 mm |
| Same places, upright | 12.7 mm | 7.2 mm |
| Ink crossed per cut, sure gaps only | 6.1 mm | 3.2 mm |
| Same places, upright | 9.6 mm | 5.2 mm |

Paris 4 takes about 3 minutes on a 2018 laptop with 6 cores. The reader in the `vesuvius` 0.2.4 package opens all 275 meshes and counts the same cells as `columns.csv`.

The picture shows equal spacing on the left and this tool on the right at 1/8, 3/8, 5/8 and 7/8 of both scrolls, so the places were not chosen for looks.

![Cuts at four fixed places of two scrolls](figures/cuts.jpg)

![PHerc. 139 with 132 numbered columns](figures/pherc139-banner.jpg)

## Limits

- Most gaps of the torn outer turns do not beat the noise level, so 87 of 142 lines on Paris 4 and 85 of 131 on PHerc. 139 need a look before use. On Paris 4, 30 of the 35 innermost gaps are sure.
- A wrong or missing gap shifts every number after that place, and I know of no edition to check the numbers of the two whole scrolls.
- The spacing needs a long strip. On the 37 separate wraps of PHerc. 139 the search gave 55 mm with one ink model and 51 mm with the other, while the joined strip gave a clear 75 mm.
- On PHerc. 332 the ink map is sparse, and 14 of 32 gaps did not beat the noise level.
- I have not opened the meshes in VC3D.
- The Paris 4 meshes in the release hold every fourth cell of the published meshes. The tool accepts the full meshes too.
- The letter places of PHerc. 1667 come from the project of nerln, and no papyrologist has checked the boxes.

## Earlier work

- phippsrtyler wrote [gp_submission](https://github.com/ScrollPrize/villa/pull/2799), which cuts a surface at places given by hand and checks a Grand Prize folder. jo-tud reported there that columns lean and that a straight cut goes through letters, which led me to leaning lines.
- jo-tud wrote [vesuvius-gpchain](https://github.com/jo-tud/vesuvius-gpchain), which goes from a fitted surface to a Grand Prize folder with a numbered banner and no hand work. That tool cuts pieces of equal length and does not look for the text columns.
- [ink-same-winding](https://github.com/kimdooo-a/ink-same-winding), [column-paths](https://github.com/ravehorn/column-paths), [vesuvius-layout-constraints](https://github.com/stantheman0128/vesuvius-layout-constraints) and [sheetlock-unwrap](https://github.com/stantheman0128/sheetlock-unwrap) find gaps in single segments and turn gaps into constraints for the spiral fit.

As of December 27, 2026 I found no other public tool that finds the column gaps along a whole scroll and cuts there. I did not run a comparison with the tools above.

## Data and licences

The code is under the MIT licence. Figures and released columns come from the data below and are under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

- Scans, Paris 4 and PHerc. 1667 meshes and ink maps are from the [Vesuvius Challenge](https://scrollprize.org/data) and EduceLab.
- The turns and ink of PHerc. 139 are from [VOLUTA](https://github.com/AndreasHad04/pherc139-unrolled) by AndreasHad04, with the Studio ink model by Priyank Aranke.
- The letters of PHerc. 1667 are from [nerln](https://github.com/nerln/pherc1667-letters), after the edition in [Angelotti et al. 2026](https://arxiv.org/abs/2606.29085).
