"""Replay the two physical fits Chris confirmed on 2026-12-23.

Pass the archived 803-piece database to python -m Scan.check_fits.
Angles are the original predictions, clockwise from the A scans.
"""
import sys
from .holes import HOLES, correction, describe, inventory, rank

CONFIRMED = {
    "P24-D5": ("P14-C3", 180),
    "P25-E3": ("P04-C5", 90),
}


def check(path):
    edges = {label: describe(p) for label, (p, _) in inventory(path).items()}
    bias = correction(edges)
    for hole, expected in CONFIRMED.items():
        cells, pattern = HOLES[hole]
        neighbors = [hole[:4] + cell for cell in cells.split()]
        results = rank(edges, bias, neighbors, pattern)
        best = results[0][1:3] if results else None
        if best != expected:
            raise AssertionError(f"{hole} expected {expected}, got {best}")
        print(hole, best, "rank 1")


if __name__ == "__main__":
    check(sys.argv[1])
