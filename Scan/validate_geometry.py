"""Recover P25 in memory and validate paired geometry on the frozen 236-join set."""
import csv
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from . import geometry as g, scan
from .geometry_study import OFFSETS, compare, extract, measurements, reference, study
import cv2
from scipy.spatial.distance import cdist
from types import SimpleNamespace

P25 = ['P25-'+x for x in 'A1 A3 B1 B2 B3 D1 F1'.split()]

def recover(root,curves,fine):
    def read(side):
        im=scan.load_scan(next(root.glob('P25'+side+'*.png')))
        ch=im[:,:,0]
        cc=cv2.findContours(scan.piece_mask(ch),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
        return [SimpleNamespace(contour=q[:,0].astype(float),centroid=g.area_centroid(q[:,0])) for q in cc if cv2.contourArea(q)>=50000],scan.detect_fiducials(im),im.shape
    aa,fa,shape=read('a')
    bb,fb,_=read('b')
    H=scan.sheet_homography(fb,fa)
    old={i:j for i,j,_ in scan.pair_passes(aa,bb,shape,H=H)}
    a,b=[np.array([q.centroid for q in qs]) for qs in (aa,bb)]
    D=cdist(a,cv2.perspectiveTransform(b[:,None],H)[:,0] if H is not None else np.array(shape[1::-1])-b)
    audit=[]
    used=set()
    for label in P25:
        col,row=ord(label[4])-65,int(label[5])-1
        i=np.linalg.norm(a-[530+650*col,740+760*row],axis=1).argmin()
        j=D[i].argmin()
        first,second=aa[i].contour,bb[j].contour
        assert j not in used and D[:,j].argmin()==i and D[i,j]<100
        used.add(j)
        if i in old:
            archived=g.average_contours(first,bb[old[i]].contour)[0]
        else:
            archived=g.smooth_closed(g.resample_closed(first))
        assert np.max(abs(scan.correct_anisotropy(archived)-curves[label]))<.01, label
        smooth,r=g.average_contours(first,second)
        A,B=[g.smooth_closed(g.resample_closed(p,2048),2) for p in (first,second)]
        Q,_,_=g.icp_register(A,B,initial_angles=(180.,))
        A-=g.area_centroid(A)
        dist,idx=cKDTree(Q).query(A)
        curves[label]=scan.correct_anisotropy(smooth)
        fine[label]=scan.correct_anisotropy((A+Q[idx])/2)
        assert r<12 and dist.mean()<12
        audit.append(dict(piece=label,a_index=i,old_b=old.get(i),new_b=j,
                          old_distance=D[i,old[i]] if i in old else None,
                          new_distance=D[i,j],smooth_error=r,fine_error=dist.mean()))
    return audit

def validation(edges,pairs,directory,fields=None,compare_fn=compare):
    """Paired diagnostic with a fixed candidate pool. No fitted weights."""
    from collections import defaultdict
    fields=fields or ['area_px2','start_px','end_px']
    n=len(fields)
    names=['corner_gap_px']+[mode+'_'+field for mode in ('smooth','fine') for field in fields]
    def vector(a,b):
        row=compare_fn(a,b)
        return np.array([abs(row[k]) for k in names])
    def position(label):
        dx,dy=OFFSETS[label[:3]]
        return np.array([ord(label[4])-65+dx,int(label[5:])-1+dy])
    rows=[]
    for x,y in pairs:
        if edges[x]['kind']=='BLANK':
            x,y=y,x
        a,b=edges[x],edges[y]
        assert a['kind']=='TAB' and b['kind']=='BLANK'
        err=vector(a,b)
        alt=np.array([vector(a,e) for (l,d),e in edges.items()
                      if d==y[1] and e['kind']=='BLANK' and l not in (x[0],y[0])
                      and l[0]==x[0][0]])
        win=((alt>err)+.5*(alt==err)).mean(axis=0)
        mid=(position(x[0])+position(y[0]))/2
        rows.append(dict(tab=x[0],side=x[1],blank=y[0],alternatives=len(alt),
                         mx=mid[0],my=mid[1],**dict(zip(names,win))))
    def save(name,data):
        with (directory/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=data[0].keys())
            w.writeheader()
            w.writerows(data)
    save('fractions.csv',rows)
    rng=np.random.default_rng(236)
    summary=[]
    for subset,size in [('all',3),('all',2),('all',4),('original217',3),('block',3),('T03',3)]:
        blocks=defaultdict(list)
        for r in rows:
            region=r['tab'][0]
            if subset=='original217' and (r['tab'] in P25 or r['blank'] in P25):
                continue
            if subset in ('T03','block') and (subset=='T03')!=(region=='T'):
                continue
            blocks[region,r['mx']//size,r['my']//size].append([r[k] for k in names])
        mean=np.vstack(list(blocks.values())).mean(axis=0)
        counts=np.array([len(v) for v in blocks.values()])
        sums=np.array([np.sum(v,axis=0) for v in blocks.values()])
        diff=sums[:,1+n:]-sums[:,1:1+n]
        delta=mean[1+n:]-mean[1:1+n]
        print(subset,size,counts.sum(),len(blocks),mean.round(4),delta.round(4))
        # Spatial blocks keep nearby joins together. Conditional on these candidate pools.
        if len(blocks)<8:
            continue
        weights=rng.multinomial(len(blocks),np.full(len(blocks),1/len(blocks)),20000)
        boot=(weights@diff)/(weights@counts)[:,None]
        lo,hi=np.quantile(boot,[.025,.975],axis=0)
        signs=rng.choice([-1,1],(50000,len(blocks)))
        p=(1+(np.abs(signs@diff)>=np.abs(diff.sum(axis=0))-1e-10).sum(axis=0))/50001
        order=p.argsort()
        adj=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(n,0,-1)))[order.argsort()]
        print('CI',lo.round(4),hi.round(4),'Holm p',adj.round(4))
        for i,key in enumerate(fields):
            summary.append(dict(subset=subset,block_size=size,blocks=len(blocks),n=counts.sum(),
                                feature=key,smooth=mean[i+1],fine=mean[i+1+n],delta=delta[i],
                                low=lo[i],high=hi[i],p=p[i],holm_p=adj[i]))
    save('validation.csv',summary)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--cache',type=Path,help='Previously extracted fine.npz for this benchmark')
    args=parser.parse_args()
    c,p=reference()
    f=dict(np.load(args.cache)) if args.cache else extract(args.root,c)
    audit=recover(args.root,c,f)
    assert set(f)==set(c) and len(f)==145
    edges=measurements(c,f)
    assert len(edges)==580
    args.output.mkdir(parents=True)
    study(edges,p,args.output)
    validation(edges,p,args.output)
    with (args.output/'recovery.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=audit[0].keys())
        writer.writeheader()
        writer.writerows(audit)
    np.savez_compressed(args.output/'fine.npz',**f)
    np.savez_compressed(args.output/'smooth.npz',**c)
