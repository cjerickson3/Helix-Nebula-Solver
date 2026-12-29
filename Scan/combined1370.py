"""uv run python -m Scan.combined1370 ../resolution-1370 ../confidence-862 ../combined-1370"""
import sys
from pathlib import Path
import numpy as np
from Scan import virtual1370 as v, resolution1370 as res, elimination as el


def experiment(inspect=None, corrected=False, study=None):
    if corrected and inspect is None:
        raise ValueError('Use Scan.orientation236 for corrected reporting')
    index = v.index
    selected = {l:set() for l in v.labels}
    for r in v.read(v.dest/'corners.csv'):
        if r['tier'] != 'stable':
            selected[r['piece']].add(int(r['idx']))
    records = {}
    broad = np.empty_like(v.tab)
    for l in v.labels:
        edges, _, _ = v.make_edges(v.smooth[l], v.fine[l], 'review', selected[l])
        ids = sorted(v.corners(v.smooth[l]))
        for i, (_, k, vals) in enumerate(edges):
            d = next(d for d in range(4) if res.fixed[l,d][0] == ids[i])
            broad[index[l],d] = k == 'TAB'
            records[l,d] = k, vals
    assert len(records) == 3448
    if study is None:
        cases, folds = v.cases, v.folds
        cal = {f:el.calibrate(records,v.pairs,f,[]) for f in folds}
    else:
        assert corrected
        cases, folds, pairs, log = study
        cal = {f:el.calibrate(records,pairs,f,log,{v.labels[i] for i in ids})
               for f,(_,ids) in folds.items()}
    vec = np.stack([records[l,d][1][[0,25,26]] for l in v.labels for d in range(4)]).reshape(-1,4,3)
    arcs, _, _ = res.contours(2048,2)
    cache = res.costs(arcs,64,folds,cases)
    prior = None if corrected else v.read(res.dest/'fine2048-ranks.csv')
    gates = None if corrected else [r for r in v.read(v.dest/'review/gates.csv') if r['test']=='combined']
    rows = []
    for ci,(l,ds,ms,f) in enumerate(cases):
        t = index[l]
        train,bias,limits = cal[f]
        assert train.isdisjoint([l,*ms])
        assert set(folds[f][1]).isdisjoint([t,*map(index.get,ms)])
        cut = limits[list(el.LEVELS).index('max'),[0,9,10]] * [1.1,1.25,1.5]
        compatible = np.ones_like(broad)
        passed = np.ones_like(broad)
        for d,m in zip(ds,ms):
            j,e = index[m],(d+2)%4
            col = (d-np.arange(4))%4
            compatible &= broad[:,col] != broad[j,e]
            compatible[j] = False
            diff = (vec[:,col]-vec[j,e])*(-1 if broad[j,e] else 1)
            passed &= (abs(diff-bias[[0,25,26]])<=cut+1e-9).all(2)
        gate = compatible & passed
        if not corrected:
            g = gates[ci]
            assert ci == int(g["case"]) and gate[t,0]
        if not corrected: assert compatible.sum()-gate.sum() == int(g['poses_removed'])
        if not corrected: assert compatible.any(1).sum()-gate.any(1).sum() == int(g['wrong_removed'])
        # Full reference matrix for paired comparisons. Only mask scores, never refit.
        score = sum(cache[f,d,index[m]] for d,m in zip(ds,ms))
        score[list(map(index.get,ms))] = np.inf
        valid = np.isfinite(score)
        base = v.credit(score,t,0)
        if not corrected:
            p = prior[ci]
            assert (l,f,ci,64)==(p['label'],p['fold'],int(p['case']),int(p['samples']))
        if not corrected: assert all(float(p[key])==base[key] for key in ('rank','top1','top5','orientation'))
        if corrected:
            inspect(ci,'fine',score,cache,selected)
        for mode,keep in [('strict',valid & gate),('bypass',valid & (~compatible | passed))]:
            if corrected:
                inspect(ci,mode,np.where(keep,score,np.inf),cache,selected)
                continue
            assert keep[t,0]
            result = v.credit(np.where(keep,score,np.inf),t,0)
            if inspect is not None:
                inspect(ci,mode,np.where(keep,score,np.inf),cache,selected)
            rows.append(dict(case=ci,mode=mode,label=l,fold=f,k=len(ds),sides=p['sides'],
                neighbors=' '.join(ms),wrong=valid.any(1).sum()-1,
                removed=valid.any(1).sum()-keep.any(1).sum(),poses=valid.sum(),
                excluded=valid.sum()-keep.sum(),comparisons=len(ds)*valid.sum(),
                saved=len(ds)*(valid.sum()-keep.sum()),lost=int(not keep[t,0]),
                before=base['rank'],rank=result['rank'],first0=base['top1'],first=result['top1'],
                five0=base['top5'],five=result['top5'],oriented0=base['top5']*base['orientation'],
                oriented=result['top5']*result['orientation']))
    if inspect is not None:
        return
    summary = []
    for mode in ('strict','bypass'):
        for group in ['all','primary','reverse','seam','1','2','3']:
            rs = [r for r in rows if mode==r['mode'] and group in ('all',r['fold'],str(r['k']))]
            totals = {key:sum(r[key] for r in rs) for key in list(rows[0])[7:] if key not in ('rank','before')}
            summary.append(dict(mode=mode,group=group,n=len(rs),**totals,
                improved=sum(r['rank']<r['before'] for r in rs),
                worse=sum(r['rank']>r['before'] for r in rs)))
    out = Path(sys.argv[3])
    out.mkdir()
    v.write(out/'openings.csv',rows)
    v.write(out/'summary.csv',summary)
    v.write(out/'changes.csv',[r for r in rows if r['first0']!=r['first'] or r['five0']!=r['five'] or r['oriented0']!=r['oriented']])


if __name__ == '__main__':
    experiment()
