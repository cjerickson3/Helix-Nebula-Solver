"""Reference assembly in working coordinates. Gaps omit pieces outside the study."""
from pathlib import Path
import csv
from .geometry_study import OFFSETS

# Clockwise quarter turns relative to scan A.
TURNS = {'P23-A3':1, 'P25-B3':2, 'P25-C5':2, 'P25-D2':2, 'P24-B5':3}


def position(label):
    dx,dy = OFFSETS[label[:3]]
    x,y = ord(label[4])-65+dx, int(label[5:])-1+dy
    if label.startswith('P24-') and y == 8:
        x += 1
    if label in ('P24-A5','P24-B5'):
        x = 1-x
    return x,y


def build(labels):
    grid = {}
    for l in labels:
        if l[:3] not in OFFSETS:
            continue
        group = 'teal' if l.startswith('T') else 'center'
        x,y = position(l)
        assert (group,x,y) not in grid
        grid[group,x,y] = l
    pairs = []
    for (group,x,y),l in sorted(grid.items()):
        for dx,dy,d,e in [(1,0,'E','W'),(0,1,'S','N')]:
            m = grid.get((group,x+dx,y+dy))
            if m:
                pairs.append(((l,d),(m,e)))
    assert len(grid)==145 and len(set(pairs))==len(pairs)==249
    return grid,pairs


def reference():
    """Canonical corrected joins. Keep historical rectangular CSVs for replay."""
    with Path(__file__).with_name('aligned_joins.csv').open(newline='') as stream:
        return [((x['first'],x['side']),(x['second'],x['opposite']))
                for x in csv.DictReader(stream)]
