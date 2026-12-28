"""Preserve RMS top five and evaluate distinct additions. Run from Solver:
uv run --no-sync python -m Scan.opening_supplement ../geometry-236 ../opening-862 ../supplement-1370
"""
import argparse
from pathlib import Path
from collections import defaultdict
import numpy as np
from .opening_fusion import run, write, position

# Geometry-only lists use the earlier two-feature minimax rule. Product uses
# three pose ranks (RMS, neck and shoulders). Multi-list strategies take turns.
PLANS = {
    'rms': ('outline',),
    'smooth': ('smooth_two',),
    'fine': ('fine_two',),
    'both': ('smooth_two','fine_two'),
    'separate': ('smooth_neck','smooth_shoulders','fine_neck','fine_shoulders'),
    'smooth_product': ('smooth_product',),
    'fine_product': ('fine_product',),
    'alternate': ('outline','smooth_two','fine_two'),
    'alternate_product': ('outline','smooth_product','fine_product'),
}
BUDGETS = [1,2,3,4,5,6,7,8,9,10,15,20,25,30,40,50,75,100,150,200,300,400,500,600,700,800,857]


def first_hit(orders,plan,base,target):
    seen=set(base)
    if target in seen:
        return 0
    streams=[iter(orders[name]) for name in plan]
    while True:
        for stream in streams:
            record=next(i for i in stream if i not in seen)
            seen.add(record)
            if record==target:
                return len(seen)-5


def collect(rows,lists,row,labels,scores):
    target=labels.index(row['label'])
    rms=scores['outline'].min(1)
    eligible=np.flatnonzero(np.isfinite(rms))
    orders={}
    for name in {x for plan in PLANS.values() for x in plan}:
        v=scores[name].min(1)
        assert np.array_equal(np.isfinite(v),np.isfinite(rms))
        # Resolve equal geometry ranks by RMS, then stable label order.
        orders[name]=eligible[np.lexsort((eligible,rms[eligible],v[eligible]))].tolist()
    prefix=orders['outline'][:5]
    assert len(set(prefix))==5 and (target in prefix)==bool(row['outline_top5'])
    info={k:row[k] for k in ('label','k','fold','sides','neighbors','eligible')}
    extra={name:first_hit(orders,plan,prefix,target) for name,plan in PLANS.items()}
    assert extra['rms']==max(0,row['outline_rank']-5)
    assert all(0<=x<=len(eligible)-5 for x in extra.values())
    rows.append(dict(**info,**extra))
    lists.append(dict(**info,**{name:' '.join(labels[i] for i in order[:25])
                               for name,order in orders.items()}))


def report(rows,lists,out):
    summaries,quantiles,tests=[],[],[]
    rng=np.random.default_rng(236)
    for group in ('all','primary','reverse','seam'):
        for k in (0,1,2,3):
            rr=[r for r in rows if (group=='all' or r['fold']==group) and (not k or r['k']==k)]
            misses=[r for r in rr if r['rms']>0]
            if not misses:
                continue
            base=np.array([r['rms'] for r in misses])
            cap=np.array([r['eligible']-5 for r in misses])
            for name in PLANS:
                x=np.array([r[name] for r in misses])
                quantiles.append(dict(group=group,k=k,plan=name,misses=len(x),
                    **{'p'+str(q):np.percentile(x,q,method='inverted_cdf') for q in (10,25,50,75,90,95,100)}))
                for budget in BUDGETS:
                    hits=x<=budget
                    gained=(hits & (base>budget)).sum()
                    lost=(~hits & (base<=budget)).sum()
                    trials=np.minimum(x,budget).sum()
                    summaries.append(dict(group=group,k=k,plan=name,budget=budget,
                        openings=len(rr),misses=len(x),recovered=hits.sum(),
                        missed_fraction_recovered=hits.mean(),recall=1-(~hits).sum()/len(rr),
                        gained_vs_rms=gained,lost_vs_rms=lost,net=gained-lost,
                        trials=trials,mean_trials=trials/len(x),offered=np.minimum(cap,budget).sum()))
            if k==0 or group not in ('primary','reverse'):
                continue
            # Conditional on RMS missing the top five. Paired block tests at +5.
            methods=list(PLANS)[1:]
            blocks=defaultdict(list)
            for r in misses:
                x,y=position(r['label'])
                blocks[r['label'][0],x//3,y//3].append(
                    [int(r[m]<=5)-int(r['rms']<=5) for m in methods])
            n=len(blocks)
            sums=np.array([np.sum(b,axis=0) for b in blocks.values()])
            counts=np.array([len(b) for b in blocks.values()])
            draws=rng.multinomial(n,np.full(n,1/n),20000)
            lo,hi=np.quantile((draws@sums)/(draws@counts)[:,None],[.025,.975],axis=0)
            assert n<=16
            signs=2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
            p=(abs(signs@sums)>=abs(sums.sum(0))).mean(0)
            for i,m in enumerate(methods):
                tests.append(dict(group=group,k=k,plan=m,blocks=n,misses=len(base),
                    delta=sums[:,i].sum()/len(base),low=lo[i],high=hi[i],p=p[i]))
        family=[t for t in tests if t['group']==group]
        if family:
            ps=np.array([t['p'] for t in family])
            order=ps.argsort()
            adj=np.minimum(1,np.maximum.accumulate(ps[order]*np.arange(len(ps),0,-1)))[order.argsort()]
            for t,v in zip(family,adj):
                t['holm']=v
    out.mkdir(parents=True)
    for file,data in [('summary',summaries),('quantiles',quantiles),('tests',tests),
                      ('extra_to_hit',rows),('source_lists',lists)]:
        write(out/(file+'.csv'),data)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('source','folder','out'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    rows,lists=[],[]
    run(args.source,args.folder,observer=lambda *v:collect(rows,lists,*v))
    assert len(rows)==1370 and sum(r['rms']>0 for r in rows)==506
    report(rows,lists,args.out)
