"""Run uv run --no-sync python -m Scan.orientation236 ../resolution-1370 ../confidence-862 OUTPUT.
Quarter turns affect the experimental working frame only. Reports use scan A degrees.
"""
import sys
import numpy as np
from pathlib import Path
from Scan import resolution1370 as r

def audit():
    arcs=r.contours(2048,2)[0]
    xy=np.stack([r.g.resample_open(a,64) for a in arcs]).reshape(-1,4,64,2)
    biases={}
    for f,(_,ids) in r.folds.items():
        z=xy[ids]
        biases[f]=np.median(z[r.tab[ids]],0)+np.median(z[~r.tab[ids]],0)[::-1]
    folds={(l,ms[0]):f for l,ds,ms,f in r.cases if len(ds)==1}
    rows=[]
    groups={}
    for (l,d),(m,e) in r.pairs:
        i,j=r.index[l],r.index[m]
        a=(r.DIR.index(d)-np.arange(4))%4
        b=(r.DIR.index(e)-np.arange(4))%4
        delta=xy[i,a,None]+xy[j,b][None,:,::-1]
        bias=biases[folds[l,m]]
        delta-=np.where(r.tab[i,a,None,None,None],bias,bias[::-1])
        rms=np.sqrt((delta**2).sum(-1).mean(-1))
        rms[r.tab[i,a,None]==r.tab[j,b][None,:]]=np.inf
        assert np.isfinite(rms[0,0])
        groups.setdefault(l,[]).append(rms[:,0])
        groups.setdefault(m,[]).append(rms[0])
        rows.append(dict(first=l,side=d,second=m,**{f'r{x*90}_{y*90}':rms[x,y] for x,y in np.ndindex(4,4)}))
    tests=[]
    for l,vals in groups.items():
        costs=np.sqrt(np.mean(np.square(vals),axis=0))
        k=costs.argmin()
        tests.append(dict(label=l,n=len(vals),before=costs[0],best=costs[k],degrees=k*90,better=sum(v[k]<v[0] for v in vals)))
    return rows,tests

# Clockwise turns from stored scan to working grid. Do not rotate scan images.
TURNS={'P23-A3':1,'P25-B3':2,'P25-C5':2,'P25-D2':2}

def apply_turns(turns=TURNS):
    for l,k in turns.items():
        old=[r.fixed[l,d] for d in range(4)]
        for d in range(4):
            r.fixed[l,d]=old[(d-k)%4]
        i=r.index[l]
        r.tab[i]=np.roll(r.tab[i],k)


def main():
    from Scan import combined1370 as c
    out=Path(sys.argv[3])
    before,tests=audit()
    apply_turns()
    after,recheck=audit()
    assert len(before)==len(after)==236
    for a,b in zip(before,after):
        l,m=a['first'],a['second']
        k,h=TURNS.get(l,0)*90,TURNS.get(m,0)*90
        assert abs(a[f'r{k}_{h}']-b['r0_0'])<1e-6
        a.update(first_cw=k,second_cw=h,corrected=b['r0_0'])
    cases=[]
    previous=r.read(Path('../combined-1370/openings.csv'))
    def inspect(ci,mode,filtered,cache,selected):
        l,ds,ms,f=r.cases[ci]
        t=r.index[l]
        score=sum(cache[f,d,r.index[m]] for d,m in zip(ds,ms))
        score[list(map(r.index.get,ms))]=np.inf
        assert np.isfinite(score[t,0])
        p=previous[2*ci+int(mode=='bypass')]
        assert (ci,mode,l,f)==(int(p['case']),p['mode'] if mode!='fine' else 'fine',p['label'],p['fold'])
        best=filtered.min(1)
        order=np.argsort(best,kind='stable')[:5]
        assert np.isfinite(best[order]).all() and (best<=best[order[-1]]).sum()==5
        ids=[r.labels[i] for i in order]
        poses=[(filtered[i].argmin()+TURNS.get(label,0))%4*90 for i,label in zip(order,ids)]
        base=r.credit(score,t,0)
        result=r.credit(filtered,t,0) if np.isfinite(best[t]) else dict(rank=np.inf,top1=0,top5=0,orientation=0)
        valid=np.isfinite(score)
        keep=np.isfinite(filtered)
        cases.append(dict(case=ci,mode=mode,label=l,sides=p['sides'],k=len(ds),fold=f,
            neighbors=p['neighbors'],prior=int(float(p['five'])),raw=base['top5'],
            first=result['top1'],five=result['top5'],oriented=result['orientation']*result['top5'],
            lost_id=int(not keep[t].any()),lost_pose=int(not keep[t,0]),wrong=valid.any(1).sum()-1,
            removed=valid.any(1).sum()-keep.any(1).sum()-int(not keep[t].any()),poses=valid.sum(),
            excluded=valid.sum()-keep.sum(),rank=result['rank'],
            top=' '.join(f'{name}@{angle}' for name,angle in zip(ids,poses))))
    c.experiment(inspect,corrected=True)
    assert len(cases)==4110
    lists={(a['mode'],a['label'],a['sides']):a['top'].split() for a in cases}
    for a in cases:
        sides=a['sides']
        extra={}
        if len(sides)>1:
            for side in sides:
                for pose in lists[a['mode'],a['label'],sides.replace(side,'')]:
                    label,deg=pose.split('@')
                    if label not in [x.split('@')[0] for x in a['top'].split()]:
                        extra.setdefault(label,set()).add(deg)
        a['extra_ids']=len(extra)
        a['gain']=int(a['label'] in extra)
        a['extra_pose']=int(str(90*TURNS.get(a['label'],0)) in extra.get(a['label'],set()))
    stats=[]
    for mode in ('fine','strict','bypass'):
        for group in ('all','1','2','3','primary','reverse','seam'):
            rows=[a for a in cases if a['mode']==mode and group in ('all',str(a['k']),a['fold'])]
            keys='prior raw first five oriented lost_id lost_pose wrong removed poses excluded extra_ids gain extra_pose'.split()
            stats.append(dict(mode=mode,group=group,n=len(rows),
                **{k:sum(a[k] for a in rows) for k in keys},
                newly_found=sum(a['five']>a['prior'] for a in rows),
                dropped=sum(a['five']<a['prior'] for a in rows)))
    marks=np.load(Path(__file__).with_name('landmarks44.npz'))
    angles=[dict(label=k[:-1],degrees=np.degrees(np.arctan2(*marks[k][0,::-1]))) for k in marks if k.endswith('a')]
    assert len(angles)==31 and max(abs(a['degrees']) for a in angles)<45
    out.mkdir()
    r.write(out/'assembly_angles.csv',angles)
    for name,data in [('joins',before),('pieces',tests),('recheck',recheck),('openings',cases),('summary',stats)]:
        r.write(out/(name+'.csv'),data)

if __name__=='__main__':
    main()
