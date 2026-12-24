# Rectangular corner experiment

Based on 7d50cd0. From this checkout in PowerShell, with the original uv environment available, run

```powershell
$root = "$HOME\Documents\puzzles\Helix_Nebula"
$env:UV_PROJECT_ENVIRONMENT = "$root\Solver\.venv"
$db = "$root\Solver\resources\helix_pieces.db"
uv run --no-sync python -m Scan.rectangular $db --stored
uv run --no-sync python -m Scan.rectangular $db --raw
uv run --no-sync python -m Scan.rectangular $db
uv run --no-sync python -m Scan.inspect_rectangles "$root\Chat-Scans"
```

SQLite opens read-only. Each search overwrites its own CSVs in the working directory.
The main CSV gives ten candidates per edge. Edge numbers are local to each run.
Start is the sample index on the 512-point contour. Lower RMS in pixels is better.
Mutual first means reciprocal nearest neighbors, without any claim of physical fit.
The corrected score subtracts the pointwise median difference between tabs and
reversed, rotated blanks before comparing 64 corresponding samples.

| Detector and score | T03 top 5 / 40 | P23–26 top 5 / 456 |
|---|---:|---:|
| Stored corners, corrected | 4 | 54 |
| Experimental corners, raw | 3 | 11 |
| Experimental corners, corrected | 17 | 115 |

All columns use the entire 803-piece candidate pool. Each adjacent pair counts twice.
Stored corners were uniquely reconstructed from ordered chord lengths within 0.001 px.
This compares corner choices with a common scoring method, not the original Scan.match.
T03 was used in development. The block uses the documented sheet offsets and assumes
grid neighbors share facing edges. Its 12 unrankable pairs count as misses. Inspect
these before relying on the block as ground truth. Median ranks exclude unrankable
pairs. The joins and block CSVs give global and region-only ranks in both directions.
Block coordinates use A1 as the upper left of the composite grid.

The preview script writes small annotated JPGs one directory above the checkout.
Yellow quadrilaterals show body corners. Red outlines flag oversized components.
The unnumbered and -2 PNG pairs contain different sets of 15 pieces. No correspondence
is inferred across sets or to database labels. The first magenta threshold is
scan-specific. Green.png has a merged component. JPEGs are inspected separately.
Center.png is an assembly and is skipped. These previews do not measure corner accuracy.
