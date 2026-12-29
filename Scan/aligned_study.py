"""uv run --no-sync python -m Scan.aligned_study ../resolution-1370 ../confidence-862 OUTPUT"""
from pathlib import Path
import sys
import numpy as np
from Scan import aligned_reference as ref, orientation236 as orientation, combined1370
from Scan import resolution1370 as r


def main():
    out = Path(sys.argv[3])
    grid,pairs = ref.build(r.labels)
    assert pairs == ref.reference()
    assert set(l for pair in pairs for l,d in pair)==set(l for pair in r.pairs for l,d in pair)
    assert {p for p in pairs if p[0][0].startswith('T')}=={p for p in r.pairs if p[0][0].startswith('T')}
    orientation.apply_turns(ref.TURNS)
    cases = list(r.openings(pairs))
    assert len(cases)==len({(l,ds) for l,ds,ms,f in cases})
    assert len([1 for _,ds,_,_ in cases if len(ds)==1]) == 2*len(pairs)
    folds, training, report, log = {}, [], [], []
    for fold in ('primary','reverse','seam'):
        def train(l):
            if fold=='seam':
                return l.startswith('T') or ref.position(l)[0] not in (4,5,6,7)
            return r.zone(l)!=fold
        cal = []
        for (l,d),(m,e) in pairs:
            a,b = (r.index[l],r.DIR.index(d)),(r.index[m],r.DIR.index(e))
            assert r.tab[a]!=r.tab[b],(l,m)
            if train(l) and train(m):
                cal.append((a,b))
                training.append(dict(fold=fold,first=l,side=d,second=m,opposite=e))
        ids = sorted({i for pair in cal for i,_ in pair})
        validation = {r.index[l] for label,ds,ms,f in cases if f==fold for l in [label,*ms]}
        assert validation.isdisjoint(ids)
        folds[fold] = cal,ids
        report.append(dict(fold=fold,training_joins=len(cal),training_ids=len(ids),
            validation_ids=len(validation),openings=sum(f==fold for *_,f in cases)))
    rows,joins = [],[]
    def inspect(ci,mode,filtered,cache,selected):
        l,ds,ms,f = cases[ci]
        t = r.index[l]
        score = sum(cache[f,d,r.index[m]] for d,m in zip(ds,ms))
        score[list(map(r.index.get,ms))] = np.inf
        assert np.isfinite(score[t,0])
        if mode=='fine' and len(ds)==1:
            joins.append(dict(label=l,side=r.DIR[ds[0]],neighbor=ms[0],fold=f,rms=np.sqrt(score[t,0]/64)))
        best = filtered.min(axis=1)
        order = np.argsort(best,kind='stable')[:5]
        order = order[np.isfinite(best[order])]
        assert len(order)<5 or (best<=best[order[-1]]).sum()==5
        def pose(i):
            label = r.labels[i]
            return label+'@'+str(90*((filtered[i].argmin()+ref.TURNS.get(label,0))%4))
        result = r.credit(filtered,t,0) if np.isfinite(best[t]) else dict(rank=np.inf,top1=0,top5=0,orientation=0)
        valid,keep = np.isfinite(score),np.isfinite(filtered)
        lost = int(not keep[t].any())
        rows.append(dict(case=ci,mode=mode,label=l,sides=''.join(r.DIR[d] for d in ds),k=len(ds),
            neighbors=' '.join(ms),fold=f,rank=result['rank'],first=result['top1'],five=result['top5'],
            oriented=result['top5']*result['orientation'],lost_id=lost,lost_pose=int(not keep[t,0]),
            wrong=valid.any(1).sum()-1,removed=valid.any(1).sum()-keep.any(1).sum()-lost,
            surviving=len(order),poses=valid.sum(),excluded=valid.sum()-keep.sum(),top=' '.join(map(pose,order))))
    combined1370.experiment(inspect,corrected=True,study=(cases,folds,pairs,log))
    assert len(rows)==3*len(cases)
    lists={(a['mode'],a['label'],a['sides']):a['top'].split() for a in rows}
    for a in rows:
        sides=a['sides']
        extra={}
        primary={pose.split('@')[0] for pose in a['top'].split()}
        if len(sides)>1:
            for side in sides:
                for pose in lists[a['mode'],a['label'],sides.replace(side,'')]:
                    label,deg=pose.split('@')
                    if label not in primary:
                        extra.setdefault(label,set()).add(deg)
        a['extra_ids']=len(extra)
        a['gain']=int(a['label'] in extra)
        a['extra_pose']=int(str(90*ref.TURNS.get(a['label'],0)) in extra.get(a['label'],set()))
    stats=[]
    for mode in ('fine','strict','bypass'):
        for group in ('all','1','2','3','primary','reverse','seam'):
            subset=[a for a in rows if a['mode']==mode and group in ('all',str(a['k']),a['fold'])]
            keys='first five oriented lost_id lost_pose wrong removed poses excluded extra_ids gain extra_pose'.split()
            stats.append(dict(mode=mode,group=group,n=len(subset),
                **{k:int(sum(a[k] for a in subset)) for k in keys}))
    changes=[dict(change=tag,first=l,side=d,second=m) for tag,delta in
             [('removed',set(r.pairs)-set(pairs)),('added',set(pairs)-set(r.pairs))]
             for (l,d),(m,e) in sorted(delta)]
    locations=[dict(group=g,cell=chr(65+x)+str(y+1),label=l,clockwise=90*ref.TURNS.get(l,0))
               for (g,x,y),l in sorted(grid.items())]
    out.mkdir()
    for name,data in [('grid',locations),('changes',changes),('training',training),('folds',report),
                      ('limits',log),('joins',joins),('openings',rows),('summary',stats)]:
        r.write(out/(name+'.csv'),data)

if __name__=='__main__':
    main()
