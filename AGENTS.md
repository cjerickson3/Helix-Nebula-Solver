# Helix Nebula experimental solver

Work on experiment/rectangular-edges. Keep the original Solver checkout and database intact.
This is a manually maintained project summary. Use Git history for code changes.

## Current baseline after P24 alignment

Use Scan/aligned_reference.py and Scan/aligned_joins.csv for corrected studies.
The older rectangular CSVs, geometry_study.reference and physical CLI remain
historical. No changes to databases, weights or physical placements. The new
study checks the corrected CSV against the assembly graph at startup.
Keep the existing working coordinates and original scan IDs.

    uv run --no-sync python -m Scan.aligned_study ../resolution-1370 ../confidence-862 ../aligned-study

Use a fresh output folder for a repeat. The inputs are the existing local
native contour cache and confidence reports. See ../aligned-study/grid.csv,
P24-grid.png, changes.csv, training.csv, folds.csv, limits.csv, joins.csv
(directed), openings.csv and summary.csv. The scan IDs in top lists carry
absolute clockwise degrees from scan A. Do not apply corrections twice.

P24 rows 1-3 and 6-7 align normally. Row 4 occupies B9 through F9. A10 is
P24-B5 turned 270 degrees clockwise and B10 is P24-A5 at zero. The other
row 5 pieces retain their columns. Retain the four prior turns. The P24
boundaries have six joins to P23 and seven to P26. The original reference
population excludes later physical finds, so gaps do not imply open slots.
20 joins added, 7 removed, 249 total
including 20 unchanged T03 joins. Both P24-D3/C4 and P24-E3/D4 are vertical.
The former D3/D4 pairing was false. Historical findings below are superseded.

Same split rules, recalibrated. Primary 114 training joins / 688 cases,
reverse 123 / 671, seam 151 / 154. Disjoint calibration and validation IDs
per fold. 1513 openings from 145 reference pieces against 862 records.
Fine RMS first 894, top five 1197. Both filters first 896, top five 1201,
1200 correct rotations. P24-C5 north only has the wrong best rotation.
Strict removed 365391/985367 wrong IDs and 803593/1734050 poses with zero
truth losses. Bypass removed 364164 wrong IDs and 802182 poses. One shortlist
had only two survivors. Keep a full RMS fallback for independent physical
tests. Three sides 372/372 top five, two sides 610/643, one side 219/498.
Reused joins limit generalization. Next step is opt-in physical integration.

## Earlier orientation audit and return to physical solving

Use Scan/orientation236.py for the corrected experiment. The older counts below
predate these corrections. Working grid unchanged. Clockwise from scan A,
P25-B3, P25-C5 and P25-D2 each turn 180 degrees, P23-A3 turns 90 degrees.
Only apply these once. They are in the experimental edge mapping, not SQLite
or the physical CLI. Returned top lists already use absolute scan A degrees.

    uv run --no-sync python -m Scan.orientation236 ../resolution-1370 ../confidence-862 ../orientation-final

Choose a new output folder for reruns. The 236 joins have 145 participating
IDs. All 16 rotation combinations were evaluated per join with topology checks.
The per-piece test holds neighbors fixed. The four corrections affect 13 joins.
Compare resources/inspection/P25-assembled.jpg and Assembled-Nebula.png
(rotated clockwise). Approximate photo centers in the JPEG are B3 (719,185),
A3 (138,177). In the clockwise assembly at quarter resolution C5 is near
(1110,575) and D2 near (1224,207). C5 and D2 here are P25. Also checked
31 artwork transforms from landmarks44.npz for P28 and T03. No claim of
complete photo coverage. P24-C5 stayed unchanged, one of two joins improves
but the assembly favors the original orientation.

Same 103/122/149 training joins, 682/564/124 validation cases. Recalibrated.
In ../orientation-final/summary.csv fine RMS gives 766 first, 1046 top five
with correct orientation (207/472, 526/579, 313/319). Subset lists add
13 two-side and 3 three-side hits. Reused joins and repeated openings limit
generalization. No scoring weights. Both hard filters lose 10 correct IDs
and 11 poses, all P24-D3/D4. Do not deploy these exclusions. The circled P24 photo resolves
the apparent D4 identity discrepancy. The old comparison used C4 for D4.
Row 4 starts one column to the right of row 3 in the assembly. Keep scan IDs.
From upper to lower the evidence supports B3/A4, C3/B4, D3/C4, E3/D4,
F3/E4 (reverse bias RMS 9.03, 14.21, 9.23, 9.87, 11.52 px).
C4/D4 horizontal measures 7.12. The reference includes false vertical pairs
A3/A4, C3/C4 and D3/D4. The 11 rejections involve that last false pair.
See resources/inspection/P24-row-alignment.png. These findings are recorded
only. Reconcile adjacent rows, working placement records and opening definitions
before rerunning. Treat the 236/1370 results as historical pending correction.

Next step is an opt-in fine RMS physical list with placed IDs excluded and
absolute scan A rotation, tested against known fits. Start with three sides,
then two. Use subsets as backup. No further broad studies required first.

## Earlier session — midpoint geometry and 388 top-five misses

Paused after diagnostics. Keep the working coordinates, measured geometry and
scoring policy separate. No scoring weights changed. These results supersede
older benchmark counts only. The physical shortlist and databases have not
been updated with these experiments. Preserve the P24 identity corrections below.

Chris supplied an [assembled P25 reference photo](resources/inspection/P25-assembled.jpg).
He believes it includes all questionable P25 pieces. Verify P25-B3 and its four
neighbors against the artwork before assigning IDs or recording joins.

### Next investigation

1. Inspect P25-B3 against P25-A3, P25-B2, P25-B4 and P25-C3. These four joins
   supplied the largest true-edge error in 24 multi-side misses. Also inspect
   P24-D3/D4 (one-side ranks 683 and 481) and P24-C3/C4 (7 multi-side misses).
   Overlay both passes, fine and smooth outlines, corners, necks and shoulders
   before deciding on a rescan. No extraction defect has been confirmed here.
2. Test smaller supplementary lists for three known sides. Preserve the first
   five and verify rotations. Study single-side discrimination separately.
   Keep the same splits and avoid tuning weights.

### Experimental baseline

Scan/hybrid236.py and midpoint862.py led to five-fiducial registration and
local midpoint extraction across 862 records. Scan/resolution1370.py,
virtual1370.py and confidence862.py tested sampling and ambiguous corners
(including T01-C2). The broad review changes 124 corners on 116 pieces.
Using review geometry for ranking and filtering gave 967 top-five hits.
Keep the original midpoint fine RMS (2,048 contour points, 64 samples per
edge) for ranking. Use review geometry only for elimination by length, fine
neck and head widths at 1.10, 1.25 and 1.50 times their calibration maxima
after bias correction. These are experimental cutoffs.

236 known joins. Primary, reverse and seam use 103/122/149 calibration joins
and 682/564/124 validation openings respectively. Each case excludes target
and neighbors from calibration. Openings share pieces and the splits have been
reused. Confirm on independent joins before deployment.

| Known sides | Openings | Original RMS top 5 | Filtered top 5 | Misses | Recovered by subsets |
|---|---:|---:|---:|---:|---:|
| 1 | 472 | 200 | 200 | 272 | — |
| 2 | 579 | 493 | 494 | 85 | 27 |
| 3 | 319 | 287 | 288 | 31 | 26 |
| Total | 1,370 | 980 | 982 | 388 | 53 |

Strict filtering removed 248,992/898,065 wrong IDs and 568,389/1,585,477
poses across openings. All correct poses survived. First place rose from
710 to 711 and correctly oriented top-five hits from 946 to 948. Bypassing
topology disagreements (P21-E4 and T01-C2) removed 247,904 wrong IDs with
the same aggregate success. Prefer testing this conservative option.

### Failure analysis and local files

388 strict misses across 130 targets, median rank 24. Only 32 preferred
a wrong rotation. Flagged corners showed no higher miss rate by side count.
62 single-side misses fit at least as well as the calibration median.
63/85 two-side and 31/31 three-side misses had a true edge above the
fold's 90th percentile for error. This is diagnostic, not a rejection rule.

Union the top five from each opening with one side omitted, excluding IDs
already in the full top five. This added 8.2/9.1 IDs on average for two/three
sides and recovered 27/26 misses versus 29/11 by extending RMS equally per
case. Three-side coverage reached 314/319 IDs. Rotation remains unverified.

Read ../combined-1370/summary.csv and ../misses-subsets/{summary,misses,joins,all}.csv.
The earlier ../misses-1370 run lacks subset list sizes. Local scripts are
uncommitted at pause. From this checkout use fresh output directories.
The diagnostic reads ../combined-1370/openings.csv as its reference.

    uv run --no-sync python -m Scan.combined1370 ../resolution-1370 ../confidence-862 ../combined-repeat
    uv run --no-sync python -m Scan.misses1370 ../resolution-1370 ../confidence-862 ../misses-repeat

## Current correction — P24 identities and two-pass test

This supersedes earlier F1/E2 diagnostics, the old overlay, shortlist counts and
zero-loss length/shoulder claims below. All 21 P27/P28 database replacements
were checked against original P23–P26 artwork and both replacement passes.
Only P24-F1 and P24-E2 were exchanged. F1 is now piece 954 (P28 indices 5,11),
E2 is 953 (4,17). Keep the reviewed mask repair with the three-star piece E2.
The experimental database, three working contour bundles and audit.csv are
corrected. Original solver untouched. Pre-change backups are under
../backups/pre-identity-20261227-205827. Historical reports predate this swap.
Use ../identity-corrected/combined, refreshed ../opening-862/results and
../supplement-1370. The 1,370 physical lists passed (506 RMS top-five misses).
All-feature max200 lost zero IDs/poses. Length plus shoulders max110 lost
7 IDs and 14 poses. Do not deploy that cutoff. No scoring weights changed.

Run uv run --no-sync python -m Scan.two_pass44 ../two-pass-new with a fresh
output folder. Scan/landmarks44.npz holds fixed rigid artwork registrations
and guided seam traces from assembled P28 and T03 (24 + 20 joins).
The experimental marks path uses four corners and the fifth off-center dot.
Art uses independent interior registration. Colors and geometry in the working
inventory remain unchanged by this test. Positive gap means the outlines fall short.
Results in ../identity-corrected/two-pass/methods44plus.csv are diagnostic only.
Mean absolute offset in pixels, equal weight per join, excluding 20 px at ends:
contour ICP 5.69, five marks with directional selection 9.68, five marks with
local midpoint and averaging 5.33, artwork with local midpoint and averaging
4.92 (improved 43/44 vs ICP). The last method needs independent validation.
The comparison uses standard channel masks, not the reviewed repair list.

## Reproduce from PowerShell in this checkout

    $root = "$HOME\Documents\puzzles\Helix_Nebula"
    $env:UV_PROJECT_ENVIRONMENT = "$root\Solver\.venv"
    $db = ".\resources\helix_pieces.db"
    uv run --no-sync python -m Scan.check_fits $db
    uv run --no-sync python -m Scan.three $db "$root\Chat-Scans\center.png"

## Physical progress through 2026-12-25

- Confirmed P14-C3 in P24-D5 and P04-C5 in P25-E3. Both are regression cases.
- A9 and D1 use the combined center grid. Angles are clockwise from the original A scans.
- A9 has sockets north and south and a tab east. P24-A5 disagrees with the photo.
  Use the assembled scan for the south side. The east neighbor is P24-A4.
- D1 has tabs east and west and a socket south. North is unconstrained.
- D1 physically filled. P05-D2 at 180 appears consistent with the new photo, ID pending confirmation.
- A9 confirmed P03-A3 at 0 degrees. The rejected darker piece beside it appears to be P20-A6, ID pending confirmation.
  The Dec 25 photo is center.png in the parent project folder. Keep the original Dec 23
  Chat-Scans/center.png for Scan.three. Chris ruled out P22-D2, P01-B5, P01-D4
  and P01-A4. The circled A9 suggests opposing horizontal tabs. P03 is now included.
- T03 is now physically connected through I12.

## P03 import and A9 search, December 25

After P03 the experimental database had 832 records on 28 sheets. Git ignores the SQLite file.
To rebuild from the original 803-piece archive in a fresh checkout, first copy the
original database to the local resources directory, then run from the checkout

    uv run --no-sync python -m Scan.pipeline P03 ..\P03a.png ..\p03b.png --db .\resources\helix_pieces.db

The scans live in the parent workspace. All 29 paired, D6 empty, E6 retained.
P03-A3 at 0 degrees ranked first for A9 by whole opening fit (7.51 px RMS),
fourth by two archived neighbors, and first on P03 by artwork correlation.
Chris confirmed the fit. Both four-edge regressions passed.

## Earlier checkpoint, December 25 (before the H through N placements)

Chris prefers session-end updates. Latest photo is ../our-progress.png. Its left edge
is cropped, so use ../our-center.png for the rest of the center. The physical fit
supersedes the earlier tentative T03 overlay. T03 is rotated 180 degrees from its scan.

- 153 connected pieces, excluding the separate border and loose pieces.
  Center before bridge = 137. Rows 1-4 have 13 each, 5-8 have 12 each,
  rows 9-12 have 11, 10, 9, 7 respectively before adding I12 and T03.
  Add I12 and 15 T03 pieces. Combined rows 12-14 now have 13, 7, 3 pieces.
- A1 fit after P20-A1 at 180. I11 and K9 fit with P18-E4 and P05-D3 at 90 each.
- Confirmed I12 = P04-C2 at 270 clockwise. Two stars near the bottom.
  It connects I11 above to T03-G2 below. The east and west sides are sockets.
- H12 is now a three-sided search with H11, G12 and I12. P02-E5 at 0 failed.
- J11 is OPEN. Chris corrected the earlier report. P20-D3 did not fit.
  J12 now has three neighbors, I12, T03-E3 and T03-F2. No J11 constraint.
- K10 remains open after the previous trial. P15-E3 was first choice and P04-B6
  second. K11 is also open. The two-edge searches were run interactively.

## Session close, December 25, 2026

This supersedes the earlier open-slot notes. The 153 count and our-progress.png
predate these additions. Do not use 153 as the current physical count.

- H12 and J12 both fit. Chris confirmed P02-E5 worked after all. I11 is
  P05-A2 (corrects the earlier note). K9 and K10 both fit, as did L9 through L11.
  Keep J11 open pending physical confirmation. P20-D3 failed there.
- M11 remains open. Chris identified four tabs and a distinctive blue streak
  through the middle. Set it aside for now. No verified match or confirmed loss.
- Working placements below use clockwise degrees from the A scan. N6 corrects
  the earlier M7 suggestion. Use the final M8 placement, not the dark near-fit.

| Slot | Piece | Degrees |
| --- | --- | --- |
| M7 | P02-D2 | 0 |
| M8 | P13-E4 | 0 |
| M9 | P02-C4 | 270 |
| M10 | P20-C2 | 270 |
| N6 | P13-C2 | 180 |
| N7 | P20-C5 | 180 |
| N8 | T01-A5 | 180 |
| N9 | P20-D1 | 270 |
| N10 | P15-A4 | 0 |

### Database and regression

After the P03 rebuild step above, import T01 into the experimental copy only.
Skip this step if T01 is present.

    uv run --no-sync python -m Scan.pipeline T01 "$root\Nebula_Eye\T01a.tiff" "$root\Nebula_Eye\T01b.tiff" --db $db

Both passes paired 30/30. SQLite integrity check passed. 862 records on 29 sheets.
T02 already has all 30 records. Its rows 1-3 correspond to the assembled T03
block by color matching and Chris's account. Avoid suggesting them again.
Keep rows 4-6 eligible. Record counts include duplicate scans.
N8 ranked first at 180 degrees using N7 above, M8 left and N9 below.
Use this as a three-edge regression. Dave's blue highlights helped identify N10.

### Proposed next session

Explore a bridge from the center to the top border, then expand sideways.
Chris estimates 4-5 missing rows. Verify the gap and column alignment first
using the top border stars and center landmarks in ../Daves progress.png and
our photos. Choose a short route with distinctive stars and multiple known
edges. In dark areas prioritize tab/socket patterns, edge profiles and
agreement across adjoining pieces. Use faint stars to distinguish near-fits.
Treat the photo as a guide until Chris confirms each physical fit.

## Geometry checkpoint before testing three-way combinations

Use the combined center coordinates and A-scan rotations until the physical border origin
is confirmed. The experimental inventory contains 862 records including duplicate scans.
SQLite and scoring policy are unchanged. The proposed add_scoring.sql has not been run.
Keep all generated caches and reports outside Git. The pre-geometry-experiments tag
points to 7cfdf5d. Database copies and hashes are in ../backups/pre-geometry-20261227-152352.

- Frozen benchmark from rectangular.block.csv and rectangular.joins.csv includes 216
  rankable center joins and 20 T03 joins. Twelve unrankable adjacencies are excluded.
- A partial P25-A4 detection took A3's partner. The experimental recovery uses reciprocal
  nearest matches for A1, A3, B1, B2, B3, D1 and F1 and checks their archived provenance.
  The corrections live only in the exported contours. T02 pass B requires a 180 degree
  image rotation before standard pairing. All 862 smooth and fine outlines are available.
- Smooth corners anchor both outlines. The fine outline uses 2048 samples and sigma 2.
  Area and endpoint offsets improved slightly on fine outlines. Width compensation
  reduced dimensional error without consistent discrimination gains. Neck position from
  both corners and calibrated shoulder samples provided complementary evidence.
- Single-edge joint median rank was 2 on the regional pools. Whole-opening searches
  use the 862 records, exclude shown neighbors and require compatible topology and
  one rotation across all known sides. Ties share credit. Top-k is record identification.
  The orientation-aware metrics also require the correct rotation.
- Primary calibration uses 103 P23/P24 joins, testing P25/P26 and T03. Reverse uses 122
  calibration joins. The opening seam fold excludes columns E through H from center
  calibration, leaving 149 joins. Multiple openings share targets. Use spatial blocks
  for uncertainty and report pooled results descriptively.

| Known sides | Cases | Smooth outline top 1 / 5 | Smooth neck + shoulders | Fine neck + shoulders |
| --- | ---: | ---: | ---: | ---: |
| 1 | 472 | 10.6% / 30.1% | 6.1% / 18.9% | 5.0% / 16.9% |
| 2 | 579 | 48.4% / 75.0% | 29.2% / 56.5% | 27.5% / 50.4% |
| 3 | 319 | 71.5% / 85.6% | 53.6% / 79.0% | 48.4% / 72.4% |

Reproduction from the experimental checkout after the environment setup above.
These commands show the existing report paths. Choose fresh output directories on reruns
and update subsequent input paths accordingly. The source scans must be locally available.

    uv run --no-sync python -m Scan.validate_geometry "$root\Nebula_Eye" ../geometry-236
    uv run --no-sync python -m Scan.width_study ../geometry-236 ../widths-236/complete
    uv run --no-sync python -m Scan.width_offsets ../widths-236/complete/primary ../width-offsets-236
    uv run --no-sync python -m Scan.relationships ../geometry-236 ../width-offsets-236/joins.csv ../relationships-236
    uv run --no-sync python -m Scan.joint_geometry ../relationships-236 ../joint-236
    uv run --no-sync python -m Scan.opening_cache ../opening-862/cache
    uv run --no-sync python -m Scan.opening_study ../geometry-236 ../opening-862/cache ../opening-862/results
    uv run --no-sync python -m Scan.opening_control ../geometry-236 ../opening-862

## Checkpoint before physical shortlist implementation

The paired benchmark reproduced the previous RMS and geometry rankings for the same
1,370 openings. Source modules and reports use the earlier center coordinates. Run
from this checkout with the same uv environment and new output folders when rerunning.

    uv run --no-sync python -m Scan.opening_fusion ../geometry-236 ../opening-862 ../fusion-1370
    uv run --no-sync python -m Scan.opening_supplement ../geometry-236 ../opening-862 ../supplement-1370

Worst-rank, median-rank and rank-product fusion of smooth outline RMS with neck and
shoulder measurements from either contour did not improve pooled top-five recall.
RMS alone retained 849/1,370. Preserve those first five distinct records. For a second
tier, take turns from the next RMS, smooth product and fine product lists, skipping
already-listed records. Rank rotations jointly across sides before collapsing to IDs.

| Sides | Cases | RMS misses after five | Recovered by five extras | Recovered by RMS 6-10 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 472 | 330 | 55 | 55 |
| 2 | 579 | 145 | 38 | 31 |
| 3 | 319 | 46 | 13 | 10 |

Five extras recovered 106/521 misses compared with 96 by extending RMS. Net gains were
+9 primary, +4 reverse and -3 seam. No significant advantage after multiple testing.
The list strategy was selected on these data. Results count inventory IDs, including
duplicate scans, and do not guarantee the correct rotation or a physical fit.
No production scoring weights, database changes or coordinate shifts were made.

## Experimental checkpoint — inventory audit and combined elimination

Resume on experiment/rectangular-edges. No scoring weights, live filters, database
writes or coordinate changes. Physical shortlist instructions are in docs/physical.md.
The original solver stays untouched. Generated geometry and scans stay local.

- Scan.join_audit reproduced and repaired P24-D3 and P25-F4. Scan.inventory_audit
  matched both passes for 862 records. Reviewed 65 deviations of at least 24 px,
  accepted 35 total including those two. Mean agreement error 4.57 to 3.07 px.
  The backing-relative mask can shift ordinary boundaries. Keep the reviewed list.
- Local snapshot ../inventory-audit-862/geometry contains BOTH complete 862-record
  bundles and audit.csv. Never overlay the old 717-record cache on this snapshot.
  Rebuild with uv run --no-sync python -m Scan.inventory_audit into a fresh
  ../inventory-audit-862-reproduction using local scans and the original study inputs.
  Run uv run --no-sync python -m Scan.combined ../inventory-audit-862
  with the snapshot root (or reproduction root) and a fresh combined output directory.
- All-feature max200 retained IDs but lost four correct rotations in seam cases.
  All involve P24-F1 south against P24-F2 north. Local-only P28 pass A overlay in
  docs/p24-f1-f2.png shows no clear new segmentation failure. Fine depths from
  the corner chord are 171.85 and 73.97 px. Bias-adjusted difference 72.49 px
  exceeds seam limit 68.69 but passes reverse 82.20. The shoulders curve away
  from the two chords in opposite directions. As a diagnostic only, subtract
  the mean of median signed heights within 10 px of projected positions 100
  and 340 px from the first corner, with south positive. Local depths then
  approximate 130 and 119 px. No geometry edits. Test a local shoulder baseline
  on all joins next session before considering any policy change.
- Scan.combined requires the same rotation to pass length and both shoulder
  tests on every known side. At 110% of each calibration maximum, 0 lost IDs
  and 0 lost rotations across 682 primary, 564 reverse and 124 seam openings.
  Calibration uses 103, 122 and 149 joins respectively, excluding validation
  pieces per opening. Openings and threshold CSVs matched the prior audit byte for byte.

| Known sides | Openings | Incorrect records removed / eligible | Rotations removed |
|---|---:|---:|---:|
| 1 | 472 | 35,283 / 401,932 | 143,888 |
| 2 | 579 | 87,112 / 365,271 | 167,698 |
| 3 | 319 | 41,751 / 130,906 | 71,070 |
| Total | 1,370 | 164,146 / 898,109 | 382,656 / 1,585,562 |

Length alone removed 160,882, shoulders alone 103,999. Combined gain over length
is 3,264 records and 7,575 rotations. At 100% the combination loses 13 IDs and
25 rotations. Repeated openings share pieces and the threshold has been explored
on this dataset. Confirm on independent joins before deployment.
