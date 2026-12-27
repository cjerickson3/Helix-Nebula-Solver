-- Adds hole-size measurements, a trial log and tunable penalties.
-- Back up helix_pieces.db first. Run once. Existing data is not changed.
BEGIN;

-- 1. Lightly smoothed outline. Keep the old contour, because the corner
--    detector is tuned to it. Resample to 2048 points and smooth with a
--    sigma of 2 points (0.5 on the old 512-point scale).
ALTER TABLE pieces ADD COLUMN contour_fine BLOB;
ALTER TABLE pieces ADD COLUMN fine_sigma REAL;

-- 2. Hole or tab size, one set per edge, same columns for TAB and BLANK.
--    Measure neck and head on contour_fine. Measure depth and center on the
--    old contour, where they were more repeatable.
ALTER TABLE edges ADD COLUMN depth_px REAL;        -- height above the chord
ALTER TABLE edges ADD COLUMN neck_px REAL;         -- narrowest width
ALTER TABLE edges ADD COLUMN head_px REAL;         -- widest part of the bulb
ALTER TABLE edges ADD COLUMN center_px REAL;       -- offset from chord midpoint; flip sign for BLANK
ALTER TABLE edges ADD COLUMN type_confidence REAL; -- 0 to 1, low if tab/socket is doubtful

-- 3. The score sheet: one row per piece physically tried in a slot.
CREATE TABLE fit_trials (
    trial_id    INTEGER PRIMARY KEY,
    slot        TEXT NOT NULL,               -- center-grid cell, e.g. J11
    piece_id    INTEGER NOT NULL REFERENCES pieces(piece_id),
    clockwise   INTEGER NOT NULL CHECK (clockwise IN (0,90,180,270)),
    result      TEXT NOT NULL CHECK (result IN ('fit','near','no')),
    reason      TEXT,                        -- e.g. neck too tight, color wrong
    model_rank  INTEGER,                     -- where the software ranked it
    model_score REAL,
    weights_version INTEGER,
    tried_at    TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 4. Why it scored that way: one row per side with a known neighbor.
--    Differences are raw. Penalties are calculated, never stored here.
CREATE TABLE trial_sides (
    trial_id     INTEGER NOT NULL REFERENCES fit_trials(trial_id),
    side         TEXT NOT NULL CHECK (side IN ('N','E','S','W')),
    edge_id      INTEGER REFERENCES edges(edge_id),
    neighbor_edge_id INTEGER REFERENCES edges(edge_id),
    type_clash   INTEGER NOT NULL DEFAULT 0 CHECK (type_clash IN (0,1)),
    outline_rms  REAL,
    chord_diff   REAL,                       -- all diffs are TAB minus BLANK, px
    depth_diff   REAL,
    neck_diff    REAL,
    head_diff    REAL,
    center_diff  REAL,
    color_diff   REAL,
    PRIMARY KEY (trial_id, side)
);

-- 5. Tunable penalties. Add a new version instead of editing an old one.
--    penalty = weight * min(((diff - expected) / spread)^2, cap)
CREATE TABLE score_weights (
    version   INTEGER NOT NULL,
    component TEXT NOT NULL,                 -- matches a trial_sides column
    expected  REAL NOT NULL DEFAULT 0,       -- normal TAB minus BLANK difference
    spread    REAL NOT NULL DEFAULT 1,       -- normal variation in true joins
    weight    REAL NOT NULL DEFAULT 1,
    cap       REAL NOT NULL DEFAULT 9,
    PRIMARY KEY (version, component)
);

-- A clash costs 6 points instead of ruling the piece out. That is about
-- -2*ln(0.05/0.95), from the 5% misread rate. Chord, depth and center are
-- starting values from 236 known joins on the old outlines. Add neck_diff and
-- head_diff from the same joins once contour_fine is filled in.
INSERT INTO score_weights VALUES
    (1, 'type_clash',  0,    1,    6, 1),
    (1, 'chord_diff', -8.8, 15.8,  1, 9),
    (1, 'depth_diff', 24.4,  5.9,  1, 9),
    (1, 'center_diff',-0.6, 10.4,  1, 9);

CREATE INDEX idx_trials_slot ON fit_trials(slot);
COMMIT;
