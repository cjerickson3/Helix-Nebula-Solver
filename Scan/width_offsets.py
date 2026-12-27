"""Offline width-offset experiment. Reads only the width study CSVs."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import numpy as np
from .geometry_study import OFFSETS

FIELDS = ['smooth_neck_px','smooth_head_px','fine_neck_px','fine_head_px']
OPP = dict(zip('NESW','SWNE'))


def read(file):
    with file.open(newline='') as f:
        return list(csv.DictReader(f))


def write(file, rows):
    with file.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def position(label):
    dx, dy = OFFSETS[label[:3]]
    return np.array([ord(label[4])-65+dx, int(label[5:])-1+dy])


def widths(row):
    return np.array([float(row[f]) for f in FIELDS])


def test(data, output):
    pairs = read(data/'pairs.csv')
    edges = {(r['piece'],r['direction']):r for r in read(data/'edges.csv')}
    assert len(edges)==580 and len(pairs)==236
    assert len({(r['tab'],r['side']) for r in pairs})==236
    pieces = {k[0] for k in edges}
    left = {l for l in pieces if l[:3] in ('P23','P24')}
    right = pieces-left
    seam = {l for l in pieces if l.startswith('P') and position(l)[0] in (5,6)}
    def inside(r, pool):
        return r['tab'] in pool and r['blank'] in pool
    output.mkdir(parents=True)
    details, summary, offsets = [], [], []
    plans = [('primary',left,right), ('reverse',right,left), ('seam',pieces-seam,seam)]
    for fold,train,hold in plans:
        assert not train & hold
        cal = [r for r in pairs if inside(r,train)]
        valid = [r for r in pairs if inside(r,hold) and
                 (fold!='seam' or not inside(r,left) and not inside(r,right))]
        bias = np.median([widths(r) for r in cal],axis=0)
        offsets.append(dict(fold=fold,calibration=len(cal),validation=len(valid),
                            **dict(zip(FIELDS,bias))))
        print(fold,len(cal),len(valid),bias.round(3))
        for r in valid:
            tab,side,blank = r['tab'],r['side'],r['blank']
            a = edges[tab,side]
            b = edges[blank,OPP[side]]
            assert a['kind']=='TAB' and b['kind']=='BLANK'
            true = widths(a)-widths(b)
            np.testing.assert_allclose(true,widths(r),atol=1e-8)
            pool = [widths(e) for (l,d),e in edges.items() if l in hold and
                    l not in (tab,blank) and l[0]==tab[0] and d==OPP[side] and e['kind']=='BLANK']
            assert pool
            alt = widths(a)-np.array(pool)
            x,y = (position(tab)+position(blank))/2
            row = dict(fold=fold,tab=tab,side=side,blank=blank,x=x,y=y,alternatives=len(pool))
            for key,offset in [('raw',0),('adjusted',bias)]:
                err = abs(true-offset)
                others = abs(alt-offset)
                win = ((others>err)+.5*(others==err)).mean(axis=0)
                for field,v,w in zip(FIELDS,err,win):
                    row[key+'_error_'+field]=v
                    row[key+'_win_'+field]=w
            details.append(row)
    assert len(details)==len({(r['tab'],r['side']) for r in details})==236
    write(output/'offsets.csv',offsets)
    write(output/'joins.csv',details)
    rng = np.random.default_rng(236)
    for subset,size in [('primary',3),('primary',2),('primary',4),('reverse',3),
                        ('seam',3),('pooled',3),('right_center',3),('T03',3)]:
        rows = [r for r in details if subset=='pooled' or r['fold']==subset or
                (r['fold']=='primary' and subset==('T03' if r['tab'][0]=='T' else 'right_center'))]
        def values(prefix):
            return np.array([[r[prefix+'_'+f] for f in FIELDS] for r in rows])
        raw,adj = values('raw_win'),values('adjusted_win')
        dif = adj-raw
        blocks = defaultdict(list)
        for r,v in zip(rows,dif):
            blocks[r['tab'][0],r['x']//size,r['y']//size].append(v)
        n = len(blocks)
        print(subset,size,len(rows),n,sum(r['alternatives'] for r in rows),
              'raw',raw.mean(0).round(4),'adjusted',adj.mean(0).round(4))
        # Inference conditional on the fitted offsets and fixed validation pool.
        # Pooled results have overlapping training sets and are descriptive only.
        lo,hi,p,holm = np.full((4,4),np.nan)
        if n>=8 and subset in ('primary','reverse'):
            sums = np.array([np.sum(v,axis=0) for v in blocks.values()])
            counts = np.array([len(v) for v in blocks.values()])
            weights = rng.multinomial(n,np.full(n,1/n),20000)
            lo,hi = np.quantile((weights@sums)/(weights@counts)[:,None],[.025,.975],axis=0)
            if n<=16:
                signs = 2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
                extra=0
            else:
                signs = rng.choice([-1,1],(50000,n))
                extra=1
            p = (extra+(abs(signs@sums)>=abs(sums.sum(0))-1e-10).sum(0))/(extra+len(signs))
            order=p.argsort()
            holm=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(4,0,-1)))[order.argsort()]
            print('CI',lo.round(4),hi.round(4),'p',p.round(4),'Holm',holm.round(4))
        for i,field in enumerate(FIELDS):
            summary.append(dict(subset=subset,block_size=size,blocks=n,joins=len(rows),feature=field,
                raw=raw[:,i].mean(),adjusted=adj[:,i].mean(),change=dif[:,i].mean(),
                ci_low=lo[i],ci_high=hi[i],p=p[i],holm_p=holm[i],
                median_raw_px=np.median(values('raw_error')[:,i]),
                median_adjusted_px=np.median(values('adjusted_error')[:,i])))
    write(output/'summary.csv',summary)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    test(args.source,args.output)
