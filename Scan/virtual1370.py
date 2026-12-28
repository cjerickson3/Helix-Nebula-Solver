"""Run python -m Scan.virtual1370 ../resolution-1370 ../virtual-1370
Keep physical arcs separate from the endpoint frame, including for width tests.
"""
import sys
from pathlib import Path
import numpy as np
from Scan import resolution1370 as res, elimination as el
from Scan.resolution1370 import (g, smooth, labels, index, tab, cases, pairs, folds,
    profile, widths, corners, credit, read, write, DIR)
fine=dict(np.load(res.src/'fine.npz'))
dest=Path(sys.argv[2])

def propose(p,q,ids):
    # Estimate the frame from all four chords, then find the rounded bend
    # by its diagonal support near each original smooth corner.
    v=p[ids]
    e=np.roll(v,-1,axis=0)-v
    L=np.median(np.linalg.norm(e,axis=1))
    dirs=e/np.linalg.norm(e,axis=1)[:,None]
    arc=g.perimeter(q)/len(q)
    for i,id0 in enumerate(ids):
        diag=dirs[i-1]-dirs[i]
        indexes=(id0+np.arange(-49,50))%len(p)
        start=indexes[np.argmax(p[indexes]@diag)]
        offsets=np.arange(round(.125*L/arc),round(.235*L/arc))
        segments=[];lines=[]
        for sign in [-1,1]:
            pts=q[(start*4+sign*offsets)%len(q)]
            segments.append(pts)
            x=pts.mean(0)
            t=np.linalg.svd(pts-x,full_matrices=False)[2][0]
            if np.dot(t,pts[-1]-pts[0])<0:t=-t
            lines.append((x,t))
        (a,u),(b,w)=lines
        if abs(u@w)>.65:continue
        tu,tw=np.linalg.solve(np.column_stack([u,-w]),a-b)
        if not (.03*L<min(tu,tw) and max(tu,tw)<.36*L):continue
        virtual=a-tu*u
        near=(start+np.arange(-14,15))%len(p)
        cut=int(near[np.argmin(np.linalg.norm(p[near]-virtual,axis=1))])
        gap=np.min(np.linalg.norm(q-virtual,axis=1))
        shift=np.linalg.norm(p[id0]-virtual)
        yield i,cut,virtual,segments,gap,shift,L
def make_edges(p,q,mode,allowed=None):
    ids=sorted(corners(p))
    v=p[ids].copy()
    cuts=np.array(ids)
    log=[]
    for i,cut,virtual,segments,gap,shift,L in propose(p,q,ids):
        if mode=='baseline' or (allowed is not None and i not in allowed):continue
        flag=shift>.15*L
        # A false corner on the side of a feature can jump to a tab tip.
        # Allow a large move only if opposite side vectors close much better.
        if flag:
            miss=v[i]+v[(i+2)%4]-v[(i-1)%4]-v[(i+1)%4]
            if np.linalg.norm(miss)<.18*L or np.linalg.norm(miss+virtual-v[i])>.65*np.linalg.norm(miss):continue
        if mode=='displaced' and not flag:continue
        if mode=='rounded' and not (flag or gap>.04*L):continue
        if shift>.5*L or gap>.13*L:continue
        cuts[i]=cut
        v[i]=virtual if allowed is None else p[cut]
        log.append((i,ids[i],cut,gap,shift))
    def measure():
        edges=[]
        for i in range(4):
            a,b=cuts[i],cuts[(i+1)%4]
            length=(b-a)%512
            if not 72<=length<=180:raise ValueError('arc')
            line=q[(4*a+np.arange(4*length+1))%2048]
            e=p[(a+np.arange(length+1))%512].copy()
            e[0],e[-1]=v[i],v[(i+1)%4]
            u=e[-1]-e[0]
            size=np.linalg.norm(u)
            x,y=u/size
            points=(line-(e[0]+e[-1])/2)@[[x,-y],[y,x]]
            kind,_=g.classify_edge(e,g.area_centroid(p))
            vals=[size]
            normal=np.array([-y,x])
            h=(e-e[0])@normal
            normal*=np.sign(h[np.argmax(abs(h))])
            for arc in (p[(a+np.arange(length+1))%512],line):
                w=widths(profile(arc,e))
                neck,shoulders=el.measure(arc,e,kind=='BLANK')[3:]
                vals.extend([np.max((arc-e[0])@normal),el.measures(arc,e)['area_px2'],
                             w['neck_px'],w['head_px'],*neck,*shoulders])
            edges.append((points,kind,np.array(vals)))
        return edges
    reason=''
    try:edges=measure()
    except (ValueError,IndexError) as err:
        if not log:raise
        reason=str(err)
        log=[];cuts=np.array(ids);v=p[ids]
        edges=measure()
    return edges,log,reason

def study(mode,selection=None,uncertain=None):
    directory=dest/mode
    directory.mkdir(parents=True,exist_ok=True)
    arcs=[None]*3448
    risky=np.zeros_like(tab)
    records={}
    log=[]
    for l in labels:
        edges,changes,fallback=make_edges(smooth[l],fine[l],mode.replace('_split',''),None if selection is None else selection[l])
        ids=sorted(corners(smooth[l]))
        old=''.join('T' if res.fixed[l,d][0]>=0 and
                    g.classify_edge(res.fixed[l,d][2],g.area_centroid(smooth[l]))[0]=='TAB'
                    else 'B' for d in range(4))
        for i,(points,k,vals) in enumerate(edges):
            d=next(d for d in range(4) if res.fixed[l,d][0]==ids[i])
            # Diagnostic: retain the same cuts but use on-curve RMS anchors.
            # Length and width gates still use the virtual measurement frame.
            if mode.endswith('_split') and changes:
                cut=ids.copy()
                for ci,_,j,_,_ in changes:cut[ci]=j
                a,b=cut[i],cut[(i+1)%4]
                p=smooth[l]
                line=fine[l][(4*a+np.arange(4*((b-a)%512)+1))%2048]
                u=p[b]-p[a]
                x,y=u/np.linalg.norm(u)
                points=(line-(p[a]+p[b])/2)@[[x,-y],[y,x]]
            if uncertain is not None:
                risky[index[l],d]=bool({i,(i+1)%4} & uncertain[l])
            tab[index[l],d]=k=='TAB'
            arcs[index[l]*4+d]=points
            records[l,d]=k,vals
        log.append(dict(piece=l,old=old,new=''.join('T' if x else 'B' for x in tab[index[l]]),
                        count=len(changes),original=' '.join(str(c[1]) for c in changes),
                        splits=' '.join(str(c[2]) for c in changes),fallback=fallback))
    write(directory/'pieces.csv',log)
    print(mode,'moved',sum(r['count'] for r in log),'fallback',sum(bool(r['fallback']) for r in log),
          'changed',[(r['piece'],r['old'],r['new']) for r in log if r['old']!=r['new']],flush=True)
    prior=read(Path('../midpoint-862/combined/openings.csv'))
    assert len(prior)==1370
    rows=[];stats=[];gates=[]
    for samples in (64,128,256):
        cache=res.costs(arcs,samples)
        for ci,(l,ds,ms,f) in enumerate(cases):
            t=index[l]
            assert set(folds[f][1]).isdisjoint([t,*map(index.get,ms)])
            score=sum(cache[f,d,index[m]] for d,m in zip(ds,ms))
            score[list(map(index.get,ms))]=np.inf
            valid=np.isfinite(score)
            assert valid[t,0],(l,ds)
            rows.append(dict(case=ci,label=l,sides=prior[ci]['sides'],fold=f,k=len(ds),
                             samples=samples,**credit(score,t,0)))
            if samples==64:
                # Topology changes can affect eligibility. Verify all other columns in evaluate.
                prior[ci]['eligible']=str(valid.any(1).sum())
        del cache
        for group in ['all','primary','reverse','seam','1','2','3']:
            rs=[r for r in rows[-1370:] if group in ['all',r['fold'],str(r['k'])]]
            stats.append(dict(mode=mode,samples=samples,group=group,n=len(rs),
                first=sum(r['top1'] for r in rs),five=sum(r['top5'] for r in rs),
                oriented5=sum(r['top5']*r['orientation'] for r in rs),median=np.median([r['rank'] for r in rs])))
        print(stats[-7],flush=True)
    write(directory/'ranks.csv',rows)
    write(directory/'summary.csv',stats)
    if mode=='baseline':
        old=read(res.dest/'fine2048-ranks.csv')
        assert len(old)==len(rows)
        for r,q in zip(rows,old):assert all(str(r[k])==q[k] for k in ('label','sides','fold','samples','rank'))
    el.GROUPS.update(length_shoulders=[0,6,12],widths=[9,10])
    for flag in (() if mode.endswith('_split') else (False,True)):
        target=directory/('consensus' if flag else 'combined')
        result=el.evaluate(records,pairs,prior,flag)
        el.report(*result,target,flag)
    # Separate thresholds previously explored on the 2048-point outlines.
    from Scan.elimination import calibrate
    cal={f:calibrate(records,pairs,f,[]) for f in folds}
    vec=np.stack([records[l,d][1][[0,25,26]] for l in labels for d in range(4)]).reshape(-1,4,3)
    cache=res.costs(arcs,64)
    for ci,(l,ds,ms,f) in enumerate(cases):
        _,bias,limits=cal[f]
        cut=limits[list(el.LEVELS).index('max'),[0,9,10]]*[1.1,1.25,1.5]
        score=sum(cache[f,d,index[m]] for d,m in zip(ds,ms))
        score[list(map(index.get,ms))]=np.inf
        valid=np.isfinite(score)
        protected=np.ones_like(valid)
        ok=np.ones_like(vec,dtype=bool)
        for d,m in zip(ds,ms):
            j=index[m];e=(d+2)%4
            diff=(vec[:,(d-np.arange(4))%4]-vec[j,e])*(-1 if tab[j,e] else 1)
            passes=abs(diff-bias[[0,25,26]])<=cut+1e-9
            ok &= passes
            protected &= passes.all(2) | risky[:,(d-np.arange(4))%4] | risky[j,e]
        t=index[l]
        for name,passed in [('length',ok[:,:,0]),('widths',ok[:,:,1:].all(2)),('combined',ok.all(2))]+([('protected',protected)] if uncertain is not None else []):
            keep=valid & passed
            lost=int(not keep[t].any())
            best=np.where(keep,score,np.inf).min(1)
            gates.append(dict(case=ci,test=name,lost_id=lost,lost_pose=int(not keep[t,0]),
                wrong_removed=valid.any(1).sum()-keep.any(1).sum()-lost,poses_removed=valid.sum()-keep.sum(),
                top1=int(not lost and np.argmin(best)==t),top5=int(not lost and (best<best[t]).sum()<5)))
    write(directory/'gates.csv',gates)

if __name__=='__main__':
    for mode in ('baseline','displaced','rounded','all','rounded_split','all_split'):
        if not (dest/mode/'gates.csv').exists():study(mode)
