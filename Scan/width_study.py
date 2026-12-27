"""Measure widths in the smooth corner frame from paired geometry exports."""
import argparse
import csv
from pathlib import Path

import numpy as np
from .geometry_study import corners, descriptor, g, reference
from .validate_geometry import validation


def profile(edge, anchors):
    """Peak-connected section parallel to chord at 15..85% of feature depth."""
    u = anchors[-1] - anchors[0]
    u /= np.linalg.norm(u)
    normal = np.array([-u[1], u[0]])
    y = (anchors - anchors[0]) @ normal
    normal *= np.sign(y[np.argmax(abs(y))])
    height = (edge - anchors[0]) @ normal
    k = height.argmax()
    levels = np.arange(15, 86) * height[k] / 100
    if not max(height[:k+1].min(), height[k:].min(), 0) < levels[0]:
        raise ValueError('Missing shoulder')
    x = (edge - anchors[0]) @ u

    def crossing(y, x):
        j = (y[:, None] <= levels).argmax(axis=0)
        t = (levels - y[j-1]) / (y[j] - y[j-1])
        return x[j-1] + t*(x[j] - x[j-1])

    widths = crossing(height[k:], x[k:]) - crossing(height[k::-1], x[k::-1])
    if not np.all(np.isfinite(widths) & (widths > 0)):
        raise ValueError('Invalid section')
    return widths


def profiles(source):
    with np.load(source/'smooth.npz') as smooth, np.load(source/'fine.npz') as fine:
        if set(smooth.files) != set(fine.files) or len(smooth.files) != 145:
            raise ValueError('Expected both outlines for 145 pieces')
        for label in smooth.files:
            p, q = smooth[label], fine[label]
            ids = sorted(corners(p))
            for i, edge in enumerate(g.split_edges(p, ids)):
                kind, d, _ = descriptor(edge, g.area_centroid(p))
                a, b = 4*ids[i], 4*ids[(i+1)%4]
                line = q[np.arange(a, a+(b-a)%len(q)+1) % len(q)]
                yield label, d, kind, profile(edge,edge), profile(line,edge)

FIELDS = ['neck_px', 'head_px']


def widths(w, low=15, split=55, high=85):
    # 1% depth samples. Constrain the head to lie at least as deep as the neck.
    neck = low + np.argmin(w[low-15:split-14])
    start = max(45, neck)
    head = start + np.argmax(w[start-15:high-14])
    return dict(neck_px=w[neck-15], head_px=w[head-15],
                neck_percent=neck, head_percent=head)


def differences(a,b):
    delta = {'corner_gap_px': abs(a['chord_px']-b['chord_px'])/2}
    for mode in ('smooth_', 'fine_'):
        for key in FIELDS:
            delta[mode+key] = a[mode+key]-b[mode+key]
    return delta


def save(path, rows):
    with path.open('x',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def run(source, output):
    _, pairs = reference()
    with (source/'edges.csv').open() as f:
        base = {(r['piece'],r['direction']): r for r in csv.DictReader(f)}
    data = list(profiles(source))
    assert len(data)==len(base)==580
    for name,limits in [('primary',(15,55,85)),('narrow',(20,50,80)),('wide',(15,60,85))]:
        directory = output/name
        directory.mkdir(parents=True)
        edges = {}
        for label,d,kind,s,f in data:
            orig = base[label,d]
            assert orig['kind']==kind
            row = dict(piece=label,direction=d,kind=kind,chord_px=float(orig['chord_px']))
            for mode, w in [('smooth_',s),('fine_',f)]:
                row.update({mode+k:v for k,v in widths(w,*limits).items()})
            edges[label,d] = row
        assert len(edges)==580
        save(directory/'edges.csv',list(edges.values()))
        joins = []
        for x,y in pairs:
            if edges[x]['kind']=='BLANK':
                x,y=y,x
            joins.append(dict(tab=x[0],side=x[1],blank=y[0],**differences(edges[x],edges[y])))
        save(directory/'pairs.csv',joins)
        print(name)
        for mode in ['smooth_', 'fine_']:
            for field in FIELDS:
                key=mode+field
                vals=np.array([r[key] for r in joins])
                print(key,'median tab,blank',*[round(np.median([r[key] for r in edges.values()
                      if r['kind']==kind]),2) for kind in ('TAB','BLANK')],
                      'median abs error',round(np.median(abs(vals)),2))
        validation(edges,pairs,directory,FIELDS,differences)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    run(args.source,args.output)
