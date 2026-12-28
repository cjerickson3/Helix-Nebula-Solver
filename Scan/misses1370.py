"""uv run python -m Scan.misses1370 ../resolution-1370 ../confidence-862 ../misses-1370"""
from pathlib import Path
import sys
import numpy as np
from Scan import combined1370 as c
from Scan import resolution1370 as r


def references():
    arcs,_,_ = r.contours(2048,2)
    xy = np.stack([r.g.resample_open(p,64) for p in arcs]).reshape(-1,4,64,2)
    result = {}
    for f,(pairs,ids) in r.folds.items():
        z = xy[ids]
        bias = np.median(z[r.tab[ids]],0)+np.median(z[~r.tab[ids]],0)[::-1]
        costs = []
        for a,b in pairs:
            if not r.tab[a]:
                a,b = b,a
            costs.append(np.sum((xy[a]+xy[b][::-1]-bias)**2))
        result[f] = np.array(costs)
    return result


def main():
    ref = references()
    old = r.read(Path('../combined-1370/openings.csv'))
    rows = []
    lists = {}
    def inspect(ci,mode,filtered,cache,selected):
        l,ds,ms,f = r.cases[ci]
        t = r.index[l]
        p = old[len(rows)]
        best = filtered.min(1)
        assert (int(p['case']),p['mode'],p['label']) == (ci,mode,l)
        assert r.credit(filtered,t,0)['rank'] == float(p['rank'])
        costs = np.array([cache[f,d,r.index[m]][t,0] for d,m in zip(ds,ms)])
        assert np.isclose(costs.sum(),filtered[t,0])
        def flagged(label,d):
            ids = sorted(r.corners(r.smooth[label]))
            return any(ids.index(i) in selected[label] for i in r.fixed[label,d][:2])
        flags = [flagged(l,d) or flagged(m,(d+2)%4) for d,m in zip(ds,ms)]
        w = int(costs.argmax())
        assert (best<=np.partition(best,4)[4]).sum()==5
        lists[mode,l,p['sides']] = set(np.argsort(best)[:5])
        fifth = np.partition(best,4)[4]
        rank = int(p['rank'].split('.')[0])
        assert rank == float(p['rank'])
        rows.append(dict(case=ci,mode=mode,label=l,fold=f,k=len(ds),sides=p['sides'],
            neighbors=p['neighbors'],rank=rank,miss=int(rank>5),
            wrong_rotation=int(best[t]<filtered[t,0]),true_pose_rank=1+int((best<filtered[t,0]).sum())-int(best[t]<filtered[t,0]),
            rms_px=np.sqrt(costs.mean()/64),fifth_px=np.sqrt(fifth/64/len(ds)),
            gap_pct=100*(np.sqrt(best[t]/fifth)-1),review=int(any(flags)),
            worst_join=' '.join(sorted([l,ms[w]])),worst_side=p['sides'][w],
            worst_share=costs[w]/costs.sum(),worst_review=int(flags[w]),
            above90=int(costs[w]>np.percentile(ref[f],90)),
            below_median=int(costs[w]<=np.median(ref[f])),
            side_rms_px=' '.join(f'{x:.4f}' for x in np.sqrt(costs/64)),
            calibration_percentiles=' '.join(f'{100*np.mean(ref[f]<x):.2f}' for x in costs)))
    c.experiment(inspect)
    assert len(rows)==2740
    lookup = {(a['mode'],a['label'],a['sides']):a for a in rows}
    assert len(lookup)==len(rows)
    for a in rows:
        sides = a['sides']
        a['drop_worst_rank'] = ''
        a['best_subset_rank'] = ''
        key = a['mode'],a['label'],sides
        extra = set()
        if len(sides)>1:
            sub = {s:lookup[a['mode'],a['label'],sides.replace(s,'')] for s in sides}
            a['drop_worst_rank'] = sub[a['worst_side']]['rank']
            a['best_subset_rank'] = min(b['rank'] for b in sub.values())
            extra = set.union(*(lists[key[:2]+(sides.replace(s,''),)] for s in sides))-lists[key]
        a['extra_ids'] = len(extra)
        assert (r.index[a['label']] in extra)==bool(a['miss'] and len(sides)>1 and a['best_subset_rank']<=5)
    summary = []
    for mode in ('strict','bypass'):
        for group in ('all','1','2','3','primary','reverse','seam'):
            group_rows = [a for a in rows if a['mode']==mode and group in ('all',str(a['k']),a['fold'])]
            misses = [a for a in group_rows if a['miss']]
            summary.append(dict(mode=mode,group=group,n=len(group_rows),miss=len(misses),
                extras=sum(a['extra_ids'] for a in group_rows),pieces=len(set(a['label'] for a in misses)),median=np.median([a['rank'] for a in misses]),
                **{key:sum(a[key] for a in misses) for key in ('wrong_rotation','above90','below_median','review')},
                **{'through'+str(k):sum(a['rank']<=k for a in misses) for k in (10,20,50,100)},
                close=sum(a['gap_pct']<=5 for a in misses),
                drop=sum(a['k']>1 and a['drop_worst_rank']<=5 for a in misses),
                any_drop=sum(a['k']>1 and a['best_subset_rank']<=5 for a in misses)))
    single = [a for a in rows if a['mode']=='strict' and a['k']==1]
    joins = []
    for pair in sorted(set(a['worst_join'] for a in single)):
        ab,ba = sorted([a for a in single if a['worst_join']==pair],key=lambda a:a['label'])
        related = [a for a in rows if a['mode']=='strict' and a['worst_join']==pair]
        joins.append(dict(pair=pair,rank_a=ab['rank'],rank_b=ba['rank'],misses=ab['miss']+ba['miss'],
            worst_in=len(related),worst_in_misses=sum(a['miss'] for a in related),review=ab['review']))
    assert len(joins)==236
    out = Path(sys.argv[3])
    out.mkdir()
    r.write(out/'summary.csv',summary)
    r.write(out/'all.csv',rows)
    r.write(out/'misses.csv',[a for a in rows if a['mode']=='strict' and a['miss']])
    r.write(out/'joins.csv',sorted(joins,key=lambda j:-j['worst_in_misses']))


if __name__=='__main__':
    main()
