# Helix Nebula experimental solver

Work on experiment/rectangular-edges. Keep the original Solver checkout and database intact.
This is a manually maintained project summary. Use Git history for code changes.

## Reproduce from PowerShell in this checkout

    $root = "$HOME\Documents\puzzles\Helix_Nebula"
    $env:UV_PROJECT_ENVIRONMENT = "$root\Solver\.venv"
    $db = "$root\Solver\resources\helix_pieces.db"
    uv run --no-sync python -m Scan.check_fits $db
    uv run --no-sync python -m Scan.three $db "$root\Chat-Scans\center.png"

## Physical progress through 2026-12-25

- Confirmed P14-C3 in P24-D5 and P04-C5 in P25-E3. Both are regression cases.
- A9 and D1 use the combined center grid. Angles are clockwise from the original A scans.
- A9 has sockets north and south and a tab east. P24-A5 disagrees with the photo.
  Use the assembled scan for the south side. The east neighbor is P24-A4.
- D1 has tabs east and west and a socket south. North is unconstrained.
- D1 physically filled. P05-D2 at 180 appears consistent with the new photo, ID pending confirmation.
- A9 remains open. The rejected darker piece beside it appears to be P20-A6, ID pending confirmation.
  The Dec 25 photo is center.png in the parent project folder. Keep the original Dec 23
  Chat-Scans/center.png for Scan.three. Chris ruled out P22-D2, P01-B5, P01-D4
  and P01-A4. The circled A9 suggests opposing horizontal tabs. Check whether P03 exists.
- T03 bridging remains unresolved. No loose-scan connector was confirmed.
