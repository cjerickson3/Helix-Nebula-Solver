"""Two-tier physical test list. Run from the experimental checkout. See docs/physical.md."""
import argparse
import csv
from itertools import cycle, islice
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from .holes import correction, describe
from .opening_study import DIR, calibration, features, load, reference
from .opening_supplement import PLANS

ORDER = PLANS['alternate_product']
SOURCES = dict(zip(ORDER, ('RMS', 'Smooth product', 'Fine product')))
PLACED = ('P23-', 'P24-', 'P25-', 'P26-', 'T03-')


def parse_neighbor(value):
    try:
        side, pose = value.upper().split('=')
        label, angle = pose.split('@')
        if len(side) != 1 or side not in DIR or angle not in ('0','90','180','270') or not label:
            raise ValueError
        return side, (label, int(angle))
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use N=P20-C5@180, with clockwise degrees from scan A') from exc


def shortlist(labels, scores, slot, extra):
    # One entry per inventory ID, using the best pose for its nominating method.
    rms = scores['outline']
    minimum = rms.min(axis=1)
    eligible = np.flatnonzero(np.isfinite(minimum))
    streams = {}
    for key in ORDER:
        best = scores[key].min(axis=1)
        order = np.lexsort((eligible, minimum[eligible], best[eligible]))
        streams[key] = iter(eligible[order])
    seen = set()
    rows = []
    plan = ['outline']*5 + list(islice(cycle(ORDER), extra))
    for key in plan:
        if len(seen) == len(eligible):
            break
        i = next(j for j in streams[key] if j not in seen)
        seen.add(i)
        rotations = np.lexsort((np.arange(4), rms[i], scores[key][i]))
        best = int(rotations[0])
        others = [str(90*j) for j in rotations[1:] if np.isfinite(rms[i,j])]
        rows.append(dict(slot=slot, tier='Primary' if len(rows)<5 else 'Supplement',
                         rank=len(rows)+1, piece=labels[i], clockwise=90*best,
                         source=SOURCES[key], rms_clockwise=90*int(rms[i].argmin()),
                         other_compatible_cw='/'.join(others), result='', notes=''))
    return rows


class Inventory:
    def __init__(self, geometry, cache):
        smooth, fine = load(geometry, cache)
        self.labels = sorted(smooth)
        self.index = {label:i for i,label in enumerate(self.labels)}
        self.edges = {l:describe(smooth[l]) for l in self.labels}
        self.records = features(smooth, fine)
        _, self.pairs = reference()
        self.kind = np.array([[k for k,_,_ in self.edges[l]] for l in self.labels])
        self.xy = np.array([[xy for _,_,xy in self.edges[l]] for l in self.labels])
        self.vec = np.array([[np.concatenate(self.records[l,d][1]) for d in range(4)]
                             for l in self.labels])
        if not np.isfinite(self.vec).all():
            raise ValueError('Incomplete geometry. Check the contour exports.')
        self.calibrations = {}

    def offsets(self, fold):
        if fold not in self.calibrations:
            # Live openings use the complete reference. Folds are for regression replay.
            if fold is None:
                train, diffs = set(), []
                for (a,d),(b,e) in self.pairs:
                    train.update([a,b])
                    k,x = self.records[a,DIR.index(d)]
                    other,y = self.records[b,DIR.index(e)]
                    if k == other:
                        raise ValueError('Reference join has incompatible types')
                    diffs.append((np.concatenate(x)-np.concatenate(y))*(1 if k=='TAB' else -1))
                offset = np.median(diffs,axis=0)
            else:
                train,offset = calibration(self.pairs,self.records,fold)
            # Preserve Scan.holes' full-inventory RMS baseline in physical mode.
            bias = correction(self.edges if fold is None else
                              {l:self.edges[l] for l in sorted(train)})
            self.calibrations[fold] = bias,offset
        return self.calibrations[fold]

    def search(self, slot, neighbors, exclude=(), extra=5, pattern='????', fold=None):
        if not neighbors or len({p for p,_ in neighbors.values()}) != len(neighbors):
            raise ValueError('Supply one to four distinct neighbors')
        if len(pattern)!=4 or set(pattern)-set('TB?'):
            raise ValueError('Pattern must have four NESW entries from T, B, ?')
        if not 0 <= extra <= len(self.labels):
            raise ValueError('Invalid number of supplementary records')
        missing = (set(exclude) | {p for p,_ in neighbors.values()}) - self.index.keys()
        if missing:
            raise ValueError('Unknown piece IDs: '+', '.join(sorted(missing)))
        bias,offset = self.offsets(fold)
        ok = np.ones((len(self.labels),4),bool)
        for label in exclude:
            ok[self.index[label]]=False
        errors = np.zeros((5,len(self.labels),4))
        for d,side in enumerate(DIR):
            # At clockwise rotation r the original edge d-r now faces d.
            original = (d-np.arange(4))%4
            if pattern[d]!='?':
                ok &= self.kind[:,original] == ('TAB' if pattern[d]=='T' else 'BLANK')
            if side not in neighbors:
                continue
            label,angle = neighbors[side]
            j = self.index[label]
            facing = (d+2-angle//90)%4
            k = self.kind[j,facing]
            ok[j]=False
            ok &= self.kind[:,original]!=k
            diff = self.xy+self.xy[j,facing,::-1]-(bias if k=='BLANK' else bias[::-1])
            delta = (self.vec-self.vec[j,facing])*(1 if k=='BLANK' else -1)-offset
            fields = [np.sum(v*v,axis=2) for v in np.split(delta,[2,18,20],axis=2)]
            errors += np.stack([np.sum(diff**2,axis=(2,3)),*fields])[:,:,original]
        if not ok.any():
            return []
        rms,sn,ss,fn,fs = [rankdata(v[ok]) for v in errors]
        scores = {}
        for name,rank in zip(ORDER,(rms,rms*sn*ss,rms*fn*fs)):
            scores[name]=np.full(ok.shape,np.inf)
            scores[name][ok]=rank
        return shortlist(self.labels,scores,slot,extra)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('slot',help='Working grid label for this test')
    parser.add_argument('--neighbor',action='append',type=parse_neighbor,required=True,
                        help='Repeat for each neighbor, e.g. N=P20-C5@180')
    parser.add_argument('--exclude',action='append',default=[],help='Repeat for tried IDs')
    parser.add_argument('--placed',type=Path,default=Path('docs/placed.txt'))
    parser.add_argument('--pattern',default='????',help='Optional target NESW e.g. T?B?')
    parser.add_argument('--extra',type=int,default=5)
    parser.add_argument('--geometry',type=Path,default=Path('../geometry-236'))
    parser.add_argument('--cache',type=Path,default=Path('../opening-862/cache'))
    parser.add_argument('--csv',type=Path,help='Create a new test sheet, never overwrite')
    parser.add_argument('--replay',action='store_true',help='Allow placed IDs for known-fit checks')
    args=parser.parse_args()
    neighbors=dict(args.neighbor)
    if len(neighbors)!=len(args.neighbor):
        parser.error('Each direction may be supplied once')
    try:
        book=Inventory(args.geometry,args.cache)
        excluded={p.upper() for p in args.exclude}
        if not args.replay:
            excluded.update(l for l in book.labels if l.startswith(PLACED)
                            or (l.startswith('T02-') and int(l[5:])<=3))
            excluded.update(line.split('#')[0].strip().upper()
                            for line in args.placed.read_text(encoding='utf-8-sig').splitlines()
                            if line.split('#')[0].strip())
        rows=book.search(args.slot,neighbors,excluded,args.extra,args.pattern.upper())
        if not rows:
            parser.error('No compatible records. Check sides, pattern, rotations and exclusions.')
        print(f'{args.slot} | clockwise degrees from scan A | {len(excluded)} exclusions plus neighbors')
        for row in rows:
            if row['rank'] in (1,6):
                print(row['tier'])
            flag = (f" (RMS suggests {row['rms_clockwise']} CW)"
                    if row['clockwise']!=row['rms_clockwise'] else '')
            print(f"{row['rank']:2}  {row['piece']:8} {row['clockwise']:3} CW  {row['source']}{flag}")
        if args.csv:
            with args.csv.open('x',encoding='utf-8-sig',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
    except (OSError,ValueError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
