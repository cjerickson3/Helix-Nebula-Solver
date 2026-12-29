"""Unweighted fine contour and width benchmark. Build native files with
Scan.midpoint862.build(output/'native',save_native=True) first.
"""
from pathlib import Path
import sys
import numpy as np
from Scan.hybrid236 import g,scan,descriptor,describe,corners,reference,openings,zone,position,DIR,credit,read,write
from Scan.width_study import profile,widths

dest=Path(sys.argv[1])
src=dest/'native'
smooth=dict(np.load(src/'smooth.npz'))
labels=sorted(smooth)
index={l:i for i,l in enumerate(labels)}
pairs=reference()[1]
cases=list(openings(pairs))
old=read(Path('../midpoint-862/results/outline.csv'))
assert len(labels)==862 and len(pairs)==236 and len(cases)==len(old)==1370
for (l,ds,ms,f),r in zip(cases,old):
    assert (l,''.join(DIR[d] for d in ds),f)==(r['label'],r['sides'],r['fold'])
native={l:np.load(src/(l+'.npy')).astype(float) for l in labels}
fixed={}
tab=np.zeros((len(labels),4),bool)
for l,p in smooth.items():
    ids=sorted(corners(p))
    order=describe(p)
    for i,e in enumerate(g.split_edges(p,ids)):
        k,_,xy=descriptor(e,g.area_centroid(p))
        d=next(j for j,t in enumerate(order) if np.array_equal(t[2],xy))
        tab[index[l],d]=k=='TAB'
        fixed[l,d]=ids[i],ids[(i+1)%4],e
assert len(fixed)==3448
def training(fold):
    def train(l):
        if fold=='seam':return l.startswith('T') or position(l)[0] not in (4,5,6,7)
        return zone(l)!=fold
    cal=[((index[l],DIR.index(d)),(index[m],DIR.index(e))) for (l,d),(m,e) in pairs if train(l) and train(m)]
    assert len(cal)==dict(primary=103,reverse=122,seam=149)[fold]
    return cal,sorted({i for pair in cal for i,d in pair})
folds={f:training(f) for f in ('primary','reverse','seam')}

def contours(n,sigma):
    arcs=[];values=[];flags=[]
    for l in labels:
        c=native[l]
        if n:
            p=g.smooth_closed(g.resample_closed(c,n),sigma)
        else:
            p=c
            cum=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.vstack([c,c[0]]),axis=0),axis=1))]
        q=scan.correct_anisotropy(p-g.area_centroid(p))
        for d in range(4):
            a,b,e=fixed[l,d]
            if n:
                a,b=a*n//512,b*n//512
                line=q[np.arange(a,a+(b-a)%n+1)%n]
            else:
                # Retain every original vertex between the fixed fractional endpoints.
                start,end=cum[-1]*np.array([a,b])/512
                ends=np.column_stack([np.interp([start,end],cum,np.r_[z,z[0]]) for z in q.T])
                j=np.flatnonzero((cum[:-1]>start)&(cum[:-1]<(end if end>start else cum[-1])))
                if end<start:j=np.r_[j,np.flatnonzero(cum[:-1]<end)]
                line=np.vstack([ends[0],q[j],ends[1]])
            u=e[-1]-e[0]
            x,y=u/np.linalg.norm(u)
            arcs.append((line-(e[0]+e[-1])/2)@[[x,-y],[y,x]])
            w=widths(profile(line,e))
            values.append([w['neck_px'],w['head_px']])
            flags.append((l,DIR[d],*w.values()))
    return arcs,np.array(values).reshape(-1,4,2),flags

def costs(arcs,n,folds=folds,cases=cases):
    xy=np.stack([g.resample_open(p,n) for p in arcs]).reshape(-1,4,n,2)
    mat=xy.reshape(-1,2*n)
    sq=(mat*mat).sum(1)
    cache={}
    for fold,(_,ids) in folds.items():
        z=xy[ids]
        bias=np.median(z[tab[ids]],axis=0)+np.median(z[~tab[ids]],axis=0)[::-1]
        keys=sorted({(d,index[m]) for l,ds,ms,f in cases if f==fold for d,m in zip(ds,ms)})
        # Squared Euclidean distance is identical to the existing summed outline cost.
        rhs=[]
        for d,j in keys:
            e=(d+2)%4
            rhs.append((bias[::-1] if tab[j,e] else bias)-xy[j,e,::-1])
        rhs=np.stack(rhs).reshape(-1,2*n)
        vals=(sq[None,:]+(rhs*rhs).sum(1)[:,None]-2*(rhs@mat.T)).reshape(len(keys),-1,4)
        for (d,j),v in zip(keys,vals):
            v[tab==tab[j,(d+2)%4]]=np.inf
            cache[fold,d,j]=v[:,(d-np.arange(4))%4]
    return cache

def filters(values,tag):
    cache={};limits=[]
    for fold,(cal,ids) in folds.items():
        delta=np.array([(values[a]-values[b])*(1 if tab[a] else -1) for a,b in cal])
        bias=np.median(delta,axis=0)
        maxerr=np.max(abs(delta-bias),axis=0)
        limits.append(dict(contour=tag,fold=fold,n=len(cal),neck_bias=bias[0],head_bias=bias[1],
                           neck_limit=maxerr[0],head_limit=maxerr[1]))
        for l,ds,ms,f in cases:
            if f!=fold:continue
            for d,m in zip(ds,ms):
                j=index[m];e=(d+2)%4
                if (f,d,j) in cache:continue
                diff=(values[:,(d-np.arange(4))%4]-values[j,e])*(-1 if tab[j,e] else 1)
                cache[f,d,j]=np.abs(diff-bias)/maxerr
    return cache,limits

def benchmark(tag,n,sigma):
    arcs,values,flags=contours(n,sigma)
    filt,limits=filters(values,tag)
    records=[];stats=[];gates=[]
    for samples in (64,128,256):
        cache=costs(arcs,samples)
        for case,(l,ds,ms,f) in enumerate(cases):
            t=index[l]
            assert not set(folds[f][1]).intersection([t,*map(index.get,ms)])
            score=sum(cache[f,d,index[m]] for d,m in zip(ds,ms))
            score[list(map(index.get,ms))]=np.inf
            assert np.isfinite(score[t,0])
            row=dict(case=case,label=l,fold=f,k=len(ds),sides=''.join(DIR[i] for i in ds),contour=tag,
                     samples=samples,**credit(score,t,0))
            records.append(row)
            if samples!=64:continue
            valid=np.isfinite(score)
            worst=np.maximum.reduce([filt[f,d,index[m]] for d,m in zip(ds,ms)])
            for test,ratio in [('neck',worst[:,:,0]),('head',worst[:,:,1]),('both',worst.max(2))]:
                for level in (1.,1.1,1.25,1.5,2.):
                    keep=valid&(ratio<=level+1e-9)
                    lost=int(not keep[t].any())
                    keys=np.where(keep,score,np.inf)
                    best=keys.min(1)
                    gates.append(dict(contour=tag,case=case,test=test,level=level,
                        lost_id=lost,lost_pose=int(not keep[t,0]),wrong_removed=int(valid.any(1).sum()-keep.any(1).sum()-lost),
                        poses_removed=int(valid.sum()-keep.sum()),top1=int(not lost and np.argmin(best)==t),
                        top5=int(not lost and (best<best[t]).sum()<5)))
        del cache
    write(dest/(tag+'-ranks.csv'),records)
    write(dest/(tag+'-gates.csv'),gates)
    write(dest/(tag+'-limits.csv'),limits)
    for samples in [64,128,256]:
        rs=[r for r in records if r['samples']==samples]
        for group in ['all','primary','reverse','seam','1','2','3']:
            a=[r for r in rs if group in ('all',r['fold'],str(r['k']))]
            stats.append(dict(contour=tag,samples=samples,group=group,n=len(a),
                first=sum(r['top1'] for r in a),five=sum(r['top5'] for r in a),
                oriented5=sum(r['top5']*r['orientation'] for r in a),median=np.median([r['rank'] for r in a])))
        print(tag,samples,stats[-7],flush=True)
    return stats


def exploratory():
    from collections import defaultdict
    combined=[]
    for tag in ['fine2048','fine4096','matched4096','native']:
        groups=defaultdict(list)
        for r in read(dest/(tag+'-gates.csv')):
            groups[r['test'],r['level']].append(r)
        for (test,level),items in groups.items():
            assert len(items)==1370
            combined.append(dict(contour=tag,test=test,level=level,
                **{k:sum(int(r[k]) for r in items) for k in ['lost_id','lost_pose','wrong_removed','poses_removed','top1','top5']}))
    write(dest/'width_summary.csv',combined)
    arcs,w,_=contours(2048,2)
    length=np.array([[np.linalg.norm(fixed[l,d][2][-1]-fixed[l,d][2][0]) for d in range(4)] for l in labels])
    v=np.dstack([w,length])
    cache=costs(arcs,64)
    ref=read(dest/'fine2048-ranks.csv')
    metrics=defaultdict(list)
    for fold,(cal,ids) in folds.items():
        delta=np.array([(v[a]-v[b])*(1 if tab[a] else -1) for a,b in cal])
        center=np.median(delta,0)
        span=np.max(abs(delta-center),axis=0)
        upper=np.max(delta-center,axis=0)
        for ci,(l,ds,ms,f) in enumerate(cases):
            if fold!=f:continue
            score=sum(cache[f,d,index[m]] for d,m in zip(ds,ms))
            score[list(map(index.get,ms))]=np.inf
            valid=np.isfinite(score);t=index[l]
            assert float(ref[ci]['rank'])==credit(score,t,0)['rank']
            residuals=[]
            for d,m in zip(ds,ms):
                j=index[m];e=(d+2)%4
                residuals.append((v[:,(d-np.arange(4))%4]-v[j,e])*(-1 if tab[j,e] else 1)-center)
            ratio=np.max(np.abs(residuals),axis=0)/span
            size=np.max(residuals,axis=0)/upper
            chord=ratio[:,:,2]<=1.10
            widths_ok=(ratio[:,:,0]<=1.25)&(ratio[:,:,1]<=1.50)
            tests={'length':chord,'separate_limits':widths_ok,'length_plus_widths':chord&widths_ok}
            for threshold in (1.0,1.1,1.25,1.5,2.0):
                tests['oversize_'+str(threshold)]=(size[:,:,:2]<=threshold+1e-9).all(2)
            for name,ok in tests.items():
                keep=valid&ok
                lost=int(not keep[t].any())
                best=np.where(keep,score,np.inf).min(1)
                metrics[name].append([lost,int(not keep[t,0]),valid.any(1).sum()-keep.any(1).sum()-lost,
                                      valid.sum()-keep.sum(),int(not lost and np.argmin(best)==t),
                                      int(not lost and (best<best[t]).sum()<5)])
    rows=[]
    for name,arr in metrics.items():
        assert len(arr)==1370
        rows.append(dict(test=name,**dict(zip(['lost_ids','lost_poses','removed_wrong','removed_poses','top1','top5'],np.sum(arr,0)))))
        print(name,*np.sum(arr,0))
    write(dest/'compatibility.csv',rows)

if __name__=='__main__' and not (dest/'ranking.csv').exists():
    stats=[]
    for tag,n,sigma in [('fine2048',2048,2),('fine4096',4096,2),('matched4096',4096,4),('native',0,0)]:
        stats.extend(benchmark(tag,n,sigma))
    write(dest/'ranking.csv',stats)

if __name__=='__main__':
    exploratory()
