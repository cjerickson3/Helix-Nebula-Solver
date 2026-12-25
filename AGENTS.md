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
- T03 bridging remains unresolved. No loose-scan connector was confirmed.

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

Chris prefers session-end updates to this file. Start next time with his ideas.
The aim is to extend the lower right toward T03. The December 25 photo predates
the latest placements. Do not treat those filled positions as open.

- A1 fit after the P20-A1 at 180 suggestion. H12 remains open after P02-E5 at 0 failed.
- I11 and K9 both fit with P18-E4 and P05-D3 respectively, each at 90 degrees.
- J11 fit. P20-D3 at 0 was first choice, P22-D2 at 0 second. Verify which before
  depending on the piece ID for K11 or J12.
- K10 remains open. P15-E3 at 270 was first choice and P04-B6 at 0 second.
  Chris reported no fit, without specifying whether both were tried.
  Its north neighbor is K9 and its west neighbor is J10 (P26-D5).
- K11 currently has J11 to its west. Filling K10 would give K11 a second constraint.
- Two-edge searches were run interactively. The committed Scan.three targets A9 and D1.
