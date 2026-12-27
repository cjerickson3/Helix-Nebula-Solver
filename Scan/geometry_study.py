"""Read-only geometry study. Run from the experimental checkout with python -m Scan.geometry_study."""
import csv
import sqlite3
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from . import db, geometry as g, scan
from .rectangular import corners, descriptor

OFFSETS = {'P23': (0, 0), 'P24': (0, 5), 'P25': (6, 0), 'P26': (6, 5), 'T03': (0, 0)}


def reference():
    grid, curves = {}, {}
    with sqlite3.connect('file:resources/helix_pieces.db?mode=ro', uri=True) as c:
        for label, blob in c.execute('select piece_label,contour from pieces'):
            page = label[:3]
            if page not in OFFSETS:
                continue
            dx, dy = OFFSETS[page]
            key = ('joins' if page == 'T03' else 'block', chr(ord(label[4])+dx)+str(int(label[5:])+dy))
            assert key not in grid, key
            grid[key] = label
            curves[label] = db.unpack(blob).astype(float)
    pairs = []
    for group in ('block', 'joins'):
        with open(f'rectangular.{group}.csv', newline='') as f:
            for row in csv.DictReader(f):
                if not row['global_forward'] or not row['global_reverse']:
                    continue
                a, b = row['first'], row['second']
                d, e = 'EW' if a[0] != b[0] else 'SN'
                pairs.append(((grid[group,a],d), (grid[group,b],e)))
    assert len(set(pairs)) == len(pairs) == 236
    return curves, pairs


def extract(root, curves, pages=None):
    # Require reproduction of the stored smooth contour, including the sample order.
    labels = list(curves)
    stack = np.array(list(curves.values()))
    fine = {}
    for page in pages or [*OFFSETS, 'P27', 'P28']:
        for path in root.glob(page+'a*.png'):
            if 'assembled' in path.name.lower():
                continue
            other = path.with_name(page+'b'+path.name[4:])
            channel = int(page in ('P27','P28'))
            def read(file):
                im = scan.load_scan(file)
                return scan.extract_pieces(im, channel=channel)[0], scan.detect_fiducials(im, channel=channel), im.shape
            aa, fa, shape = read(path)
            bb, fb, _ = read(other)
            matches = scan.pair_passes(aa, bb, shape, H=scan.sheet_homography(fb, fa))
            before = len(fine)
            for i, j, _ in matches:
                a, b = aa[i].contour, bb[j].contour
                smooth, _ = g.average_contours(a, b)
                err = np.linalg.norm(stack-scan.correct_anisotropy(smooth), axis=2).max(axis=1)
                if err.min() > .01:
                    continue
                label = labels[err.argmin()]
                A, B = [g.smooth_closed(g.resample_closed(p, 2048), 2) for p in (a,b)]
                Q, _, _ = g.icp_register(A, B, initial_angles=(180.,))
                A -= g.area_centroid(A)
                dist, idx = cKDTree(Q).query(A)
                if dist.mean() > 12:
                    print('Large residual', label, dist.mean())
                    continue
                fine[label] = scan.correct_anisotropy((A+Q[idx])/2)
            print(path.name, len(matches), len(fine)-before, flush=True)
    return fine

def measures(edge, anchors):
    """Body of the tab/socket above 15% of smooth peak, measured in the smooth chord frame."""
    start, end = anchors[0], anchors[-1]
    length = np.linalg.norm(end-start)
    x, y = (end-start)/length
    basis = np.array([[x,-y],[y,x]])
    smooth = (anchors-start) @ basis
    peak = smooth[np.argmax(abs(smooth[:,1])),1]
    basis[:,1] *= np.sign(peak)
    xy = (edge-start) @ basis
    # Walk in arc order so an overhanging bulb contributes its actual polygon area.
    high = xy[:,1] > .15*abs(peak)
    k = np.argmax(xy[:,1])
    left = np.flatnonzero(~high[:k])
    right = np.flatnonzero(~high[k:])
    if not left.size or not right.size:
        raise ValueError('Missing shoulder')
    i, j = left[-1], k+right[0]
    def crossing(a,b):
        return a+(b-a)*((.15*abs(peak)-a[1])/(b[1]-a[1]))
    u, v = crossing(xy[i],xy[i+1]), crossing(xy[j],xy[j-1])
    body = np.vstack((u,xy[i+1:j],v))
    return dict(area_px2=g.polygon_area(body), start_px=u[0], end_px=length-v[0])


def measurements(curves, fine):
    out = {}
    for label, p in curves.items():
        ids = sorted(corners(p))
        for i, edge in enumerate(g.split_edges(p,ids)):
            kind, d, _ = descriptor(edge,g.area_centroid(p))
            base = dict(piece=label, direction=d, kind=kind,
                        chord_px=np.linalg.norm(edge[-1]-edge[0]))
            key = label,d
            if key in out:
                raise ValueError(key)
            out[key] = base
            for name, line in [('smooth',edge), ('fine',None)]:
                if name == 'fine':
                    if label not in fine:
                        continue
                    q = fine[label]
                    # Resampling precedes both smoothings. Both use pass A's arc origin.
                    a,b = 4*ids[i],4*ids[(i+1)%4]
                    line = q[np.arange(a,a+(b-a)%len(q)+1)%len(q)]
                base.update({name+'_'+k:v for k,v in measures(line,edge).items()})
    return out


def compare(a,b):
    # Reverse the opposing edge. With chord midpoints coincident and no sliding or
    # scaling, each endpoint misses by half the chord-length difference.
    delta = dict(corner_gap_px=abs(a['chord_px']-b['chord_px'])/2)
    for mode in ('smooth_', 'fine_'):
        if mode+'area_px2' in a and mode+'area_px2' in b:
            for x,y in [('area_px2','area_px2'),('start_px','end_px'),('end_px','start_px')]:
                delta[mode+x] = a[mode+x]-b[mode+y]
    return delta


def study(edges,pairs,directory):
    rows = []
    for x,y in pairs:
        if edges[x]['kind']=='BLANK':
            x,y = y,x
        a,b = edges[x],edges[y]
        assert (a['kind'],b['kind']) == ('TAB','BLANK'), (x,y)
        rows.append(dict(tab=x[0],side=x[1],blank=y[0],**compare(a,b)))
    directory.mkdir(parents=True,exist_ok=True)
    for file,data in [('edges',list(edges.values())),('pairs',rows)]:
        with (directory/(file+'.csv')).open('x',newline='') as stream:
            writer = csv.DictWriter(stream,fieldnames=list(max(data,key=len)))
            writer.writeheader()
            writer.writerows(data)
    # Descriptive discrimination only. Compare each real blank with other blanks
    # facing the same way in its region, fixing the tab. No learned parameters.
    print('All pairs',len(rows),'paired fine subset',sum('fine_area_px2' in r for r in rows))
    for field in list(max(rows,key=len))[3:]:
        gaps, wins = [], []
        for r in rows:
            if field not in r or ('fine_area_px2' not in r and field != 'corner_gap_px'):
                continue
            a = edges[r['tab'],r['side']]
            facing = dict(zip('NESW','SWNE'))[r['side']]
            others = [compare(a,e).get(field) for (l,d),e in edges.items()
                      if d==facing and e['kind']=='BLANK' and l not in (r['blank'],r['tab'])
                      and l[0]==r['tab'][0] and (field=='corner_gap_px' or 'fine_area_px2' in e)]
            errors = np.abs([v for v in others if v is not None])
            gaps.append(r[field])
            if errors.size:
                wins.append(np.mean((errors>abs(r[field]))+.5*(errors==abs(r[field]))))
        print(field, 'n',len(gaps),'median absolute difference',round(np.median(np.abs(gaps)),2),
              'comparison count',len(wins),'mean fraction beaten',round(np.mean(wins),3))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path,help='Nebula_Eye scan directory')
    parser.add_argument('output',type=Path,help='New output directory')
    args = parser.parse_args()
    curves, pairs = reference()
    fine = extract(args.root,curves)
    print('Missing fine contours:',sorted(curves.keys()-fine.keys()))
    study(measurements(curves,fine),pairs,args.output)
