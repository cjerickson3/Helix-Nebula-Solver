# Helix Nebula experimental solver

Work on experiment/rectangular-edges. Keep the original Solver checkout and database intact.
This is a manually maintained project summary. Use Git history for code changes.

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

The experimental database has 832 pieces on 28 sheets. Git ignores the SQLite file.
To rebuild from the original 803-piece archive in a fresh checkout, first copy the
original database to the local resources directory, then run from the checkout

    uv run --no-sync python -m Scan.pipeline P03 ..\P03a.png ..\p03b.png --db .\resources\helix_pieces.db

The scans live in the parent workspace. All 29 paired, D6 empty, E6 retained.
P03-A3 at 0 degrees ranked first for A9 by whole opening fit (7.51 px RMS),
fourth by two archived neighbors, and first on P03 by artwork correlation.
Chris confirmed the fit. Both four-edge regressions passed.

## Session close, December 25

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
