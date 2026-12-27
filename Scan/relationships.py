"""Offline relationships study. Input is the recovered geometry-236 directory.
Run from the experimental checkout: uv run --no-sync python -m Scan.relationships
    ../geometry-236 ../width-offsets-236/joins.csv ../relationships-236
"""
import argparse
from pathlib import Path
from collections import defaultdict

import numpy as np
from .geometry_study import g, corners, descriptor, measures, reference
from .width_study import widths, profile
from .width_offsets import position, read, write, OPP

FEATURES = ('head_ratio','head_minus_neck','area_over_depth','neck_location','shoulders')
MODES = ('smooth','fine')


def measure(line, anchor, blank):
    """Return physical measurements in a common tab-facing frame."""
    w = widths(profile(line, anchor))
    chord = anchor[-1]-anchor[0]
    length = np.linalg.norm(chord)
    u = chord/length
    v = np.array([-u[1],u[0]])
    h = (anchor-anchor[0])@v
    v *= np.sign(h[np.argmax(abs(h))])
    xy = (line-anchor[0]) @ np.column_stack((u,v))
    k = xy[:,1].argmax()
    depth = xy[k,1]
    level = depth*w['neck_percent']/100

    def crossing(q):
        i = np.flatnonzero(q[:,1]<=level)[0]
        a,b = q[i-1],q[i]
        return a[0]+(level-a[1])*(b[0]-a[0])/(b[1]-a[1])

    left,right = crossing(xy[k::-1]), crossing(xy[k:])
    assert abs(right-left-w['neck_px']) < 1e-6
    center = (left+right)/2
    offsets = np.array([center,length-center])
    xy[:,0] -= length/2
    if blank:
        offsets = offsets[::-1]
        xy = xy[::-1].copy()
        xy[:,0] *= -1

    def shoulder(q):
        arc = np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
        return np.column_stack([np.interp([30,50,70,90],arc,z) for z in q.T])

    points = np.vstack([shoulder(xy),shoulder(xy[::-1])])
    head,neck = w['head_px'],w['neck_px']
    area = measures(line,anchor)['area_px2']
    return [np.array([head/neck]), np.array([head-neck]), np.array([area/depth]),
            offsets, points.ravel()]


def geometry(source):
    data, rows = {}, []
    with np.load(source/'smooth.npz') as smooth, np.load(source/'fine.npz') as fine:
        for label in smooth.files:
            p,q = smooth[label],fine[label]
            ids = sorted(corners(p))
            for i,e in enumerate(g.split_edges(p,ids)):
                kind,d,_ = descriptor(e,g.area_centroid(p))
                a,b = 4*ids[i],4*ids[(i+1)%4]
                line = q[np.arange(a,a+(b-a)%len(q)+1)%len(q)]
                vals = measure(e,e,kind=='BLANK')+measure(line,e,kind=='BLANK')
                vals.append(np.array([np.linalg.norm(e[-1]-e[0])/2]))
                data[label,d] = (kind,vals)
                row = dict(piece=label,side=d,kind=kind)
                for key,v in zip(NAMES,vals):
                    for j,value in enumerate(v):
                        row[f'{key}_{j}'] = value
                rows.append(row)
    assert len(data)==len(rows)==580
    return data,rows


NAMES = [m+'_'+f for m in MODES for f in FEATURES]+['half_chord']


def evaluate(data,prior,output):
    _, pairs = reference()
    joins=[]
    for x,y in pairs:
        if data[x][0]=='BLANK':
            x,y=y,x
        assert data[x][0]=='TAB' and data[y][0]=='BLANK' and OPP[x[1]]==y[1]
        joins.append((x,y))
    labels={l for l,d in data}
    left={l for l in labels if l[:3] in ('P23','P24')}
    seam={l for l in labels if l[0]=='P' and position(l)[0] in (5,6)}
    plans=[('primary',left,labels-left),('reverse',labels-left,left),('seam',labels-seam,seam)]
    expected={(r['tab'],r['side'],r['blank']):(r['fold'],int(r['alternatives'])) for r in read(prior)}
    results,calibration=[],[]
    for fold,train,hold in plans:
        assert train.isdisjoint(hold)
        cal=[(x,y) for x,y in joins if {x[0],y[0]}<=train]
        offsets=[]
        for i,name in enumerate(NAMES):
            diffs=np.stack([data[x][1][i]-data[y][1][i] for x,y in cal])
            # Preserve rigid endpoint coordinates. Shoulder correction accounts for
            # typical residuals at fixed samples, never a per-pair registration.
            bias=np.median(diffs,axis=0) if i<10 else np.zeros(1)
            offsets.append(bias)
            for j,v in enumerate(bias):
                calibration.append(dict(fold=fold,n=len(cal),feature=name,component=j,offset=v))
        for x,y in joins:
            if not {x[0],y[0]}<=hold or (fold=='seam' and (x[0] in left)==(y[0] in left)):
                continue
            alt=[z for z in data if z[0] in hold and z[1]==y[1] and data[z][0]=='BLANK'
                 and z[0] not in (x[0],y[0]) and z[0][0]==x[0][0]]
            assert expected[x[0],x[1],y[0]]==(fold,len(alt))
            mx,my=(position(x[0])+position(y[0]))/2
            row=dict(fold=fold,tab=x[0],side=x[1],blank=y[0],x=mx,y=my,alternatives=len(alt))
            for i,name in enumerate(NAMES):
                delta=data[x][1][i]-np.stack([data[z][1][i] for z in [y]+alt])
                for mode,offset in [('raw',0),('adj',offsets[i])]:
                    err=np.sqrt(np.sum((delta-offset)**2,axis=1)/(8 if i%5==4 else delta.shape[1]))
                    row[mode+'_err_'+name]=err[0]
                    row[mode+'_'+name]=np.mean((err[1:]>err[0])+.5*(err[1:]==err[0]))
            results.append(row)
    assert len(results)==len({(r['tab'],r['side']) for r in results})==236
    write(output/'calibration.csv',calibration)
    write(output/'joins.csv',results)
    return results


def inference(rows,size,rng):
    blocks=defaultdict(list)
    for r in rows:
        raw,adj=[np.array([r[m+'_'+k] for k in NAMES]) for m in ('raw','adj')]
        change=np.r_[adj[:10]-raw[:10],adj[5:10]-adj[:5],adj[[3,4,8,9]]-raw[10]]
        blocks[r['tab'][0],r['x']//size,r['y']//size].append(change)
    n=len(blocks)
    totals=np.array([np.sum(v,axis=0) for v in blocks.values()])
    weights=rng.multinomial(n,np.full(n,1/n),20000)
    boot=(weights@totals)/(weights@np.array(list(map(len,blocks.values()))))[:,None]
    lo,hi=np.quantile(boot,[.025,.975],axis=0)
    if n<=16:
        signs=2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
        extra=0
    else:
        signs=rng.choice([-1,1],(50000,n))
        extra=1
    p=(extra+(abs(signs@totals)>=abs(totals.sum(0))-1e-10).sum(0))/(len(signs)+extra)
    order=p.argsort()
    holm=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(len(p),0,-1)))[order.argsort()]
    return n,totals.sum(0)/len(rows),lo,hi,p,holm


def report(results,output):
    rng=np.random.default_rng(236)
    summary,tests=[],[]
    names=['offset_'+k for k in NAMES[:10]]+['fine_vs_smooth_'+k for k in FEATURES]+[
        'vs_corner_'+NAMES[i] for i in (3,4,8,9)]
    for group in ['primary','reverse','seam','pooled','right_center','T03']:
        rows=[r for r in results if group=='pooled' or group==r['fold'] or
              (r['fold']=='primary' and group==('T03' if r['tab'][0]=='T' else 'right_center'))]
        for k in NAMES:
            raw,adj=[np.mean([r[m+'_'+k] for r in rows]) for m in ('raw','adj')]
            summary.append(dict(group=group,n=len(rows),feature=k,raw=raw,adjusted=adj,gain=adj-raw))
        if group in ('primary','reverse'):
            for size in (3,2,4):
                n,delta,lo,hi,p,holm=inference(rows,size,rng)
                for i,key in enumerate(names):
                    tests.append(dict(group=group,size=size,blocks=n,contrast=key,delta=delta[i],
                                      low=lo[i],high=hi[i],p=p[i],holm=holm[i]))
    write(output/'summary.csv',summary)
    write(output/'tests.csv',tests)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('source','prior','output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    data,rows=geometry(args.source)
    args.output.mkdir(parents=True)
    write(args.output/'measurements.csv',rows)
    report(evaluate(data,args.prior,args.output),args.output)
