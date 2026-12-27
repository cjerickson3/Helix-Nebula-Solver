# Helix Nebula solver: what helped and what to do next

Dec 27, 2026 · @Chris

The ChatGPT work made real progress. By a count of the session notes, about 20 pieces have gone in since December 23, and T03 is now joined to the center. This review re-ran the key parts against the piece database on December 26 instead of relying on the notes. The project folder was only read, not changed.

The biggest open improvement is in the outlines. The pipeline smooths them so heavily that most of the hole-width detail is lost, and the existing scans are enough to recover it.

## What helped, in order

### 1. Dave’s photo as an answer key

Dave’s puzzle appears to be cut from the same die. That changes the question from “which pieces mate?” to “which piece is this cell?”

- ChatGPT checked 4 known cells, and all 4 ranked first. This review checked 8 more.
- In total, 10 of 12 came up first or second. Both second places were behind what looks like the T02 scan of the same piece.
- The two misses, I11 and N13, look like labeling or tracing errors, not bad matches.

### 2. Fixing the corner detection

ChatGPT’s benchmark on the known T03 joins went from 4 to 17 of 40 in the top five. Earlier Claude sessions blamed edge shadow and the die, but bad corners were a big part of it. Hold off on building the LED panel.

### 3. Matching the whole hole instead of one edge

The test hid each center-block piece and searched for it among about 700 others.

| Known sides | Ranked first | Top five |
| --- | --- | --- |
| 1 | 10% | 25% |
| 2 | 41% | 60% |
| 3 | 60% | 68% |

Work on holes with two or more known sides. T03 did better still, but it was used to tune the method.

These results used the heavily smoothed outlines described in the next section. They are the baseline to beat.

## Discovery: smoothing erases the hole widths

`SMOOTH_SIGMA = 6` in `Scan/config.py` blurs each outline by about 38 px (1.6 mm) before it is stored. Real tabs have a pinched neck and a wider head. In the stored outlines the two are almost the same width.

Both P03 scans were re-extracted at two settings and compared across all 116 edges. Signal is the variation between edges divided by the scan-to-scan noise, so higher is better.

| Measurement | Smoothing 6 (current) | Smoothing 0.5 |
| --- | --- | --- |
| Tab neck / head width, px | 99 / 102 | 86 / 115 |
| Socket neck / head width, px | 106 / 110 | 85 / 130 |
| Neck width signal | 2.7 | 5.3 |
| Head width signal | 2.1 | 5.7 |
| Depth signal | 2.6 | 1.6 |
| Center position signal | 10.4 | 5.4 |

Keep both outlines. Measure neck and head width on the light one, and depth and center position on the current one. Corner detection should also stay on the current one, because it is tuned to it.

**What is not proven yet:** this shows that the same piece measures consistently in two scans. It does not show that widths improve matching. On the current outlines, adding sizes to the score did not improve the ranking of known joins.

### Database changes

`add_scoring.sql` makes these changes. It ran cleanly on a copy of the 862-record database.

| Table | Status | What it holds |
| --- | --- | --- |
| `pieces` | 2 new columns | `contour_fine` and the smoothing used, `fine_sigma` |
| `edges` | 5 new columns | `depth_px`, `neck_px`, `head_px`, `center_px`, `type_confidence` |
| `fit_trials` | New | The score sheet: slot, piece, rotation, result (fit, near or no) and reason |
| `trial_sides` | New | Raw differences on each side of a trial |
| `score_weights` | New | Penalty settings, by version |

Today `chord_px` holds the edge length and `deviation` holds the depth relative to it. Width is not stored as a number. Don’t sort holes into size groups, because borderline pieces would land in the wrong one.

### Penalty formula

For each side with a known neighbor, add up:

`penalty = weight * min(((difference - expected) / spread)^2, cap)`

Differences are tab minus socket, in pixels at 600 dpi. Flip the sign of the socket’s center position before subtracting. Starting values come from 236 known joins:

| Component | Expected | Spread | Weight | Cap |
| --- | --- | --- | --- | --- |
| Edge length | -8.8 | 15.8 | 1 | 9 |
| Depth | 24.4 | 5.9 | 1 | 9 |
| Center position | -0.6 | 10.4 | 1 | 9 |
| Tab/socket mismatch | 0 | 1 | 6 | 1 |
| Neck and head width | Set after re-extraction | Set after re-extraction | 1 | 9 |

A mismatch costs 6 points, so it hurts a piece without ruling it out.

### Steps to implement

1. Back up `helix_pieces.db`, then run `add_scoring.sql` once.
2. Re-extract every sheet from its existing scans. Resample each outline to 2,048 points and smooth with a sigma of 2 points, which equals 0.5 on the current 512-point scale. Store the result in `contour_fine`.
3. Fill in the new `edges` columns, using the outline named above for each measurement.
4. Set the expected and spread values for neck and head width from the known joins.
5. Tune the weights on one half of the center block and test on the other half.
6. Keep the change only if it beats the baseline of 41% ranked first with two known sides.

## Things to check on the table

- [ ] **I11 and J11:** they may be swapped in the notes. The notes say I11 is P05-A2, but its tabs don’t match that cell in Dave’s photo. P18-E4 at 90° ranks first for I11, and P05-A2 at 90° ranks first for J11, which is still listed as open.
- [ ] **L11:** it is filled, but the notes don’t say with what. Dave’s photo predicts P20-A2 at 180°. If that’s right, it’s a good independent test.
- [ ] **M11:** it probably isn’t scanned. It needs four tabs, and the only unused four-tab piece found, T01-E2, is much too dark.

Angles are clockwise from the A scan.

## Weak spots

- **Work at risk:** the Dave code and latest notes aren’t committed, and GitHub appears to stop at December 23. The databases are excluded from Git, so back them up separately.
- **Missing script:** the December 26 star-matching results are in the folder, but the code that made them wasn’t found. The results look promising: P04-E2 scored 0.94 and the runner-up 0.59.
- **Strict tab/socket rule:** about 5% of block edges are misread, which eliminates the right piece entirely. A mismatch should cost points instead, as in the penalty formula above.

## What to do next

1. Commit the Dave code and notes, push to GitHub, and back up the databases.
2. Check I11, J11 and L11 on the table.
3. Re-extract the outlines with light smoothing, add the penalty scoring, and re-run the center-block test.
4. Extend the Dave map from its current 53 cells to everything he has assembled.
5. Rank pieces by his outline, the known neighbors and the stars together.
6. Try a few cells in the dark top rows before relying on the method there. Those rows are still unproven.
