"""Read-only Helix edge search. Run from repository root with -m Scan.rectangular."""
import argparse
import csv
import sqlite3
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.ndimage import minimum_filter1d
from scipy.spatial.distance import cdist

from . import db, geometry as g


def corners(p):
    """Score convex turns jointly, allowing unequal width and height."""
    p = np.asarray(p, float)
    n = len(p)
    w = n // 48
    back, front = p - np.roll(p, w, 0), np.roll(p, -w, 0) - p
    cross = back[:, 0]*front[:, 1] - back[:, 1]*front[:, 0]
    convex = cross * g._signed_area(p) > 0
    score = abs(np.arctan2(abs(cross), (back*front).sum(1)) - np.pi/2)
    for step in (w//2, w):
        u = np.roll(p, step, 0) - p
        v = np.roll(p, -step, 0) - p
        cosine = (u*v).sum(1) / np.maximum(np.linalg.norm(u, axis=1)*np.linalg.norm(v, axis=1), 1e-8)
        score += .1*abs(cosine)
        score += .05 * (2 - (np.linalg.norm(u, axis=1) + np.linalg.norm(v, axis=1)) / (step*g.perimeter(p)/n))
    score += .1 * abs(np.linalg.norm(p-g.area_centroid(p), axis=1)/np.sqrt(g.polygon_area(p)) - .71)
    score[~convex] = np.inf
    minima = np.flatnonzero(np.isfinite(score) & (score == minimum_filter1d(
        score, n // 18 + 1, mode='wrap')))
    ids = np.sort(minima[np.argsort(score[minima])[:16]])
    if len(ids) < 4:
        return g.find_corners(p)
    q = np.array(list(combinations(ids, 4)))
    gaps = np.diff(np.column_stack((q, q[:, 0] + n)), axis=1) / n
    q = q[(gaps.min(1) > .17) & (gaps.max(1) < .33)]
    if not len(q):
        return g.find_corners(p)
    v = p[q]
    sides = np.roll(v, -1, axis=1) - v
    lengths = np.linalg.norm(sides, axis=2)
    unit = sides / np.maximum(lengths[..., None], 1e-8)
    angles = (unit * np.roll(unit, 1, axis=1)).sum(2)
    closure = np.linalg.norm(sides[:, 0] + sides[:, 2], axis=1)
    area = np.abs((v[:, :, 0] * sides[:, :, 1] -
                   v[:, :, 1] * sides[:, :, 0]).sum(1)) / 2
    # True corners have straight shoulders along both adjacent chords.
    # A rectangle through four tab tips lacks this support.
    support = np.zeros(len(q))
    for offset in (n//40, n//20):
        for sign in (-1, 1):
            arm = p[(q + sign*offset) % n] - v
            target = unit if sign == 1 else -np.roll(unit, 1, axis=1)
            projection = (arm*target).sum(2)
            support += np.mean(projection, axis=1) / (offset*g.perimeter(p)/n)
    cost = (.3*score[q].mean(1) - 2*support + 2 * np.abs(angles).mean(1)
            + closure / lengths.mean(1)
            + abs(area / abs(g.polygon_area(p)) - 1))
    return q[cost.argmin()].tolist()


def descriptor(e, center):
    kind, _ = g.classify_edge(e, center)
    chord = e[-1] - e[0]
    x, y = chord / np.linalg.norm(chord)
    # Keep physical size. Both outlines traverse the join in opposite directions.
    xy = (g.resample_open(e, 64) - (e[0] + e[-1]) / 2) @ [[x, -y], [y, x]]
    d = (e[0] + e[-1]) / 2 - center
    direction = 'ESWN'[round(np.arctan2(d[1], d[0]) * 2 / np.pi) % 4]
    return kind, direction, xy


def stored_indices(p, lengths):
    """Recover original corner indices from the four ordered DB chords."""
    distances = cdist(p, p)
    starts, ends = np.where(np.triu(abs(distances-lengths[0]) < .001, 1))
    found = []
    for i, j in zip(starts, ends):
        for k in np.flatnonzero(abs(distances[j]-lengths[1]) < .001):
            for last in np.flatnonzero(abs(distances[k]-lengths[2]) < .001):
                if j < k < last and abs(distances[last, i]-lengths[3]) < .001:
                    found.append([i, j, k, last])
    if len(found) != 1:
        raise ValueError(f'Expected unique corner reconstruction, found {len(found)}')
    return found[0]


def search(rows, detector, out, correct=True):
    edges = []
    for label, p in rows:
        center = g.area_centroid(p)
        idx = detector(label, p)
        for i, e in enumerate(g.split_edges(p, idx)):
            edges.append((label, i, idx[i], *descriptor(e, center)))
    labels, indices, starts, kinds, dirs, curves = map(np.asarray, zip(*edges))
    t, b = [np.flatnonzero(kinds == k) for k in ('TAB', 'BLANK')]
    print(out.stem, len(rows), len(t), 'tabs', len(b), 'blanks')
    # Remove systematic class offset (scanner shadows expand tabs and shrink blanks).
    bias = np.median(curves[t], axis=0) + np.median(curves[b, ::-1], axis=0)
    if not correct:
        bias = 0
    dist = cdist((curves[t]-bias).reshape(len(t), -1),
                 -curves[b, ::-1].reshape(len(b), -1)) / 8
    dist[labels[t, None] == labels[b]] = np.inf
    print(np.isfinite(dist).sum(), 'eligible pairs')
    orders = {}
    for a, z, matrix in [(t, b, dist), (b, t, dist.T)]:
        for i, row in zip(a, matrix):
            order = np.argsort(row)
            orders[i] = (z[order[np.isfinite(row[order])]], row[order])
    with out.open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow('piece edge start type rank mate mate_edge mate_start rms_px mutual_first'.split())
        for i, (order, errors) in orders.items():
            for rank, j in enumerate(order[:10], 1):
                w.writerow([labels[i], indices[i], starts[i], kinds[i], rank,
                            labels[j], indices[j], starts[j], round(errors[rank-1], 3),
                            rank == 1 and orders[j][0][0] == i])
    validate(labels, dirs, orders, out, {"T03": (0, 0)})
    validate(labels, dirs, orders, out, {"P23": (0, 0), "P24": (0, 5), "P25": (6, 0), "P26": (6, 5)})


def validate(labels, dirs, orders, out, offsets):
    grid = {}
    for i, label in enumerate(labels):
        if label[:3] in offsets:
            dx, dy = offsets[label[:3]]
            grid.setdefault((ord(label[4])+dx, int(label[5:])+dy), {}).setdefault(dirs[i], []).append(i)
    ranks = []
    for (x, y), piece in grid.items():
        for key, a, b in [((x+1, y), 'E', 'W'), ((x, y+1), 'S', 'N')]:
            if key not in grid:
                continue
            left, right = piece.get(a, []), grid[key].get(b, [])
            r = []
            if len(left) == len(right) == 1:
                for i, j in [(left[0], right[0]), (right[0], left[0])]:
                    order = orders.get(i, (np.array([], int),))[0]
                    hit = np.flatnonzero(order == j)
                    if hit.size:
                        r.extend([hit[0]+1, sum(s[:3] in offsets for s in labels[order[:hit[0]+1]])])
            ranks.append([chr(x)+str(y), chr(key[0])+str(key[1]), *(r or [None]*4)])
    with out.with_suffix('.joins.csv' if 'T03' in offsets else '.block.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow('first second global_forward local_forward global_reverse local_reverse'.split())
        w.writerows(ranks)
    for k in (2, 3):
        vals = [row[j] for row in ranks for j in (k, k+2) if row[j]]
        print(next(iter(offsets)), 'global' if k == 2 else 'local', len(vals), 'of', 2*len(ranks),
              'top5', sum(v <= 5 for v in vals), 'median', np.median(vals) if vals else '-')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database', type=Path)
    parser.add_argument('--stored', action='store_true', help='Use archived corners')
    parser.add_argument('--raw', action='store_true', help='Disable class correction')
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + '?mode=ro', uri=True) as conn:
        data = [(l, db.unpack(p)) for l, p in conn.execute(
            'select piece_label, contour from pieces order by piece_label')]
        if args.stored:
            chords = {}
            for label, length in conn.execute(
                    'select piece_label, chord_px from edges join pieces using(piece_id) '
                    'order by piece_label, edge_index'):
                chords.setdefault(label, []).append(length)

    def detect(label, p):
        return stored_indices(p, chords[label]) if args.stored else corners(p)

    name = 'stored' if args.stored else 'rectangular'
    search(data, detect, Path(name + ('-raw' if args.raw else '') + '.csv'), not args.raw)
