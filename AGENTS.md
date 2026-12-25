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
- Pending physical tests for A9 are P20-A6 at 90 degrees and P01-A4 at 0.
  For D1 try P05-D2 at 180 and P04-A3 at 0. These combine the scan and neighbor rankings.
- T03 bridging remains unresolved. No loose-scan connector was confirmed.
