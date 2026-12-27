# Two-tier physical shortlist

Run from the December experimental Solver checkout in PowerShell. Keep the existing
center grid. The slot is a label for your notes. Supply the actual neighbors, since a
slot label alone does not tell the program which pieces you have placed.

    $env:Path = "$HOME/.local/bin;$env:Path"
    $env:UV_PROJECT_ENVIRONMENT = "$HOME/Documents/puzzles/Helix_Nebula/Solver/.venv"
    uv run --no-sync python -m Scan.physical --help

This example replays an already solved opening. For live use omit --replay, replace
the slot and neighbors, and choose a new CSV path.

    uv run --no-sync python -m Scan.physical N8 --neighbor N=P20-C5@180 --neighbor W=P13-E4@0 --neighbor S=P20-D1@270 --replay --csv ../N8-example.csv

- N, E, S and W locate each neighbor **relative to the opening**. Omit unknown sides.
  All rotations are clockwise from that piece's original A scan, including neighbors.
  The CSV shows the recommended angle, the RMS angle, and any other angles compatible
  with the known tab pattern. A compatible angle by itself does not establish a fit.
- Live searches omit P23 through P26, T03, duplicate T02 rows 1 through 3, all given
  neighbors, and the IDs in docs/placed.txt. That file is an editable partial list
  based on the session notes. Add new placements there. Use --placed FILE to replace
  that text list. --replay allows already placed IDs except neighbors.
- Repeat --exclude P01-A1 for pieces already tried in every plausible orientation.
  --pattern 'T?B?' optionally specifies the target's tabs and blanks in NESW order.
  Only specify confirmed features. These filters are hard exclusions. A misclassified
  edge, wrong rotation or erroneous placement can hide a true fit.
- Start with the five best distinct RMS IDs. Then try up to five new IDs, cycling
  through RMS, smooth rank product and fine rank product. --extra 10 adds up to ten
  instead. Each product uses one rotation across all known sides. Equal product
  scores use RMS for tie breaking. One ID appears once, even with several rotations.
- Record fit, near or no and notes in the CSV. It is never overwritten or imported
  automatically. CSV is optional. The SQLite database is opened read-only.
- Live RMS uses the full inventory correction from Scan.holes. Geometry offsets use
  all 236 reference joins. The benchmark uses disjoint calibration folds instead.
  The fixed local snapshot needs resources/helix_pieces.db and the geometry-236 and
  opening-862/cache outputs documented in AGENTS.md. Rebuild them if scans change.
  The tool scores the compatible poses without learned weights or early pruning.

Run the regressions with the saved supplementary benchmark available.

    uv run --no-sync python -m Scan.check_physical
