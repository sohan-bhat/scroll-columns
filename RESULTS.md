# Results

The [2027 Grand Prize](https://scrollprize.org/prizes#2027-grand-prize) takes at most one tifxyz mesh per text column, numbered in winding order, with an image named after each mesh and one numbered banner of the whole scroll. This tool finds the columns in the ink map and writes that folder from any set of unrolled pieces, without a GPU and without hand marked cuts.

Papyrologists cite a text by column and line. The tool also numbers the lines in every column and links every number to the scan, so `134.7` leads to a place in the scan and any place on the surface leads back to a column and line.

![Numbered lines in eight columns at fixed places of two scrolls](figures/lines.jpg)

Every scroll has columns from 1/8, 3/8, 5/8 and 7/8 of the way along, so the columns were not chosen for looks. Bright numbers beat the noise level and grey numbers do not.

## Method

1. The pieces join into one strip, because the edge of one turn lies beside the edge of the next turn in the scan.
2. A filter keeps letter sized ink and measures how strong the horizontal text lines are at every place.
3. Every place and lean gets a score for how much less text a gap holds than the text on both sides.
4. The column spacing comes from the whole strip, and dynamic programming picks the best row of gaps near that spacing.
5. The same search runs three times on rows shifted by random amounts, which gives the noise level. Gaps above the level are solid lines in the banner and `yes` in `columns.csv`, and all other gaps are dashed and marked `check`.
6. Every mesh cell goes to exactly one column, so the columns together hold the whole surface except cells beside a join wider than three cells.
7. Inside a column the tool adds up the ink along rows at 25 tilts, and neighboring columns get similar tilts. Dynamic programming then picks evenly spaced lines, with one line spacing measured over the whole scroll.
8. `lines.csv` lists the scan position of the first, middle and last point of every line, and `lines/column_NN.tif` holds the line number of every mesh cell.

## Letters in the right column and line

I set all parameters on PHerc. Paris 4 and PHerc. 139 and then scored PHerc. 1667, where [nerln](https://github.com/nerln/pherc1667-letters) placed 1,682 certain or uncertain letters of the published edition with the column and line of every letter. The second scan covers only the lower part of the scroll, so letters outside a scan do not count. I had seen the 6.7 mm line spacing of PHerc. 1667 before I set the search range of 4 to 10 mm.

| Letters in the right column | 2.4 um scan | 1.1 um scan, other ink model |
|---|---:|---:|
| scroll-columns | 1,648 of 1,680, 98.1 % | 938 of 966, 97.1 % |
| Same search, upright gaps only | 1,649 of 1,680, 98.2 % | 938 of 966, 97.1 % |
| Equal spacing | 1,285 of 1,680, 76.5 % | 766 of 966, 79.3 % |

| Letters in the right column and line | 2.4 um scan | 1.1 um scan, other ink model |
|---|---:|---:|
| scroll-columns | 1,646 of 1,680, 98.0 % | 935 of 966, 96.8 % |
| Same columns, equal line spacing from the top edge | 1,393 of 1,680, 82.9 % | 897 of 966, 92.9 % |

The count starts at the first line found, so the score allows one fixed shift per column. On the 2.4 um scan 12 of 28 columns start at the same line as the edition, and on the 1.1 um scan none of 27 do, because the upper lines are missing there.

I made two changes after a first score. A made-up test scroll showed a wrong lean, so I changed how a gap line is centered, and the column score went from 98.6 % to 98.1 %. The second scan showed that a rule for weak lines at the top and bottom of a column removed real text, so I took that rule out, and the line score on the 2.4 um scan went from 1,645 to 1,648 of all 1,682 letters.

The columns of PHerc. 1667 barely lean, so leaning gaps bring no gain there.

## Whole scrolls

| | PHerc. Paris 4 | PHerc. 139 |
|---|---:|---:|
| Pieces joined | 28 | 118 |
| Length | 11.1 m | 9.8 m |
| Column spacing found | 79 mm | 75 mm |
| Columns | 143 | 132 |
| Gaps above the noise level | 55 of 142 | 46 of 131 |
| Line spacing found | 6.6 mm | 4.8 mm |
| Lines | 3,577 | 4,210 |
| Lines above the noise level | 833 | 596 |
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
- I know of no edition with line numbers for the two whole scrolls, so only PHerc. 1667 tests the line numbers. Most single lines on both scrolls do not beat the noise level and carry the mark `check` in `lines.csv`.
- The tool also numbers rows in blank margins below the text and in torn areas, because the search keeps an even spacing there.
- The spacing needs a long strip. On the 37 separate wraps of PHerc. 139 the search gave 55 mm with one ink model and 51 mm with the other, while the joined strip gave a clear 75 mm.
- On PHerc. 332 the ink map is sparse, and 14 of 32 gaps did not beat the noise level.
- I have not opened the meshes in VC3D.
- The Paris 4 meshes in the release hold every fourth cell of the published meshes. The tool accepts the full meshes too.
- The letter places of PHerc. 1667 come from the project of nerln, and no papyrologist has checked the boxes.

## Earlier work

- phippsrtyler wrote [gp_submission](https://github.com/ScrollPrize/villa/pull/2799), which cuts a surface at places given by hand and checks a Grand Prize folder. jo-tud reported there that columns lean and that a straight cut goes through letters, which led me to leaning lines.
- jo-tud wrote [vesuvius-gpchain](https://github.com/jo-tud/vesuvius-gpchain), which goes from a fitted surface to a Grand Prize folder with a numbered banner and no hand work. That tool cuts pieces of equal length and does not look for the text columns.
- [ink-same-winding](https://github.com/kimdooo-a/ink-same-winding), [column-paths](https://github.com/ravehorn/column-paths), [vesuvius-layout-constraints](https://github.com/stantheman0128/vesuvius-layout-constraints) and [sheetlock-unwrap](https://github.com/stantheman0128/sheetlock-unwrap) find gaps in single segments and turn gaps into constraints for the spiral fit.
- [windvote](https://github.com/Polymindefinitivo/windvote) finds text lines in an ink map and uses the lines to clean the map. nerln cut out the lines of PHerc. 1667 with help from the edition, and [scrollgt](https://github.com/jonmarrs/scrollgt) holds the column places of the same scroll.

As of December 27, 2026 I found no other public tool that cuts a whole scroll at the column gaps or that gives column and line numbers without an edition. I did not run a comparison with the tools above.

## Data and licences

The code is under the MIT licence. Figures and released columns come from the data below and are under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

- Scans, Paris 4 and PHerc. 1667 meshes and ink maps are from the [Vesuvius Challenge](https://scrollprize.org/data) and EduceLab.
- The turns and ink of PHerc. 139 are from [VOLUTA](https://github.com/AndreasHad04/pherc139-unrolled) by AndreasHad04, with the Studio ink model by Priyank Aranke.
- The letters of PHerc. 1667 are from [nerln](https://github.com/nerln/pherc1667-letters), after the edition in [Angelotti et al. 2026](https://arxiv.org/abs/2606.29085).
