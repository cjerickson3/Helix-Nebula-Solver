"""Offline study of neck position and shoulder agreement.
uv run --no-sync python -m Scan.joint_geometry ../relationships-236 ../joint-236
"""
import argparse
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import rankdata
from .width_offsets import read, write, OPP, position

MODES = ('smooth','fine')
METHODS = ('neck','shoulder','joint')


def vector(row, mode):
    def value(key,n):
        return np.array([float(row[f'{mode}_{key}_{i}']) for i in range(n)])
    return value('neck_location',2),value('shoulders',16)


def metrics(keys):
    # First candidate is the true mate. No outcome-dependent tie breaking.
    a = sum(k < keys[0] for k in keys)
    t = sum(k == keys[0] for k in keys)
    rank = 1+a+(t-1)/2
    return dict(rank=rank,win=1-(rank-1)/(len(keys)-1),
                top1=np.clip((1-a)/t,0,1),top5=np.clip((5-a)/t,0,1),ties=t)


def evaluate(source):
    edges={(r['piece'],r['side']):r for r in read(source/'measurements.csv')}
    prior=read(source/'joins.csv')
    assert len(edges)==580 and len({(r['tab'],r['side']) for r in prior})==len(prior)==236
    labels={l for l,d in edges}
    left={l for l in labels if l[:3] in ('P23','P24')}
    seam={l for l in labels if l[0]=='P' and position(l)[0] in (5,6)}
    plans=[('primary',left,labels-left),('reverse',labels-left,left),('seam',labels-seam,seam)]
    rows=[]
    for fold,train,hold in plans:
        assert train.isdisjoint(hold)
        cal=[r for r in prior if {r['tab'],r['blank']}<=train]
        for mode in MODES:
            vals={k:vector(r,mode) for k,r in edges.items()}
            def diff(r,j):
                return vals[r['tab'],r['side']][j]-vals[r['blank'],OPP[r['side']]][j]
            bias=[np.median([diff(r,j) for r in cal],axis=0) for j in range(2)]
            for r in prior:
                if r['fold']!=fold:
                    continue
                a,d,b=r['tab'],r['side'],r['blank']
                assert {a,b}<=hold
                pool=[b]+[l for (l,s),e in edges.items() if s==OPP[d] and e['kind']=='BLANK'
                          and l in hold and l[0]==a[0] and l not in (a,b)]
                n=len(pool)-1
                assert n==int(r['alternatives'])
                row=dict(fold=fold,calibration=len(cal),mode=mode,tab=a,side=d,blank=b,
                         x=float(r['x']),y=float(r['y']),alternatives=n)
                ranks=[]
                for j,field in enumerate(('neck_location','shoulders')):
                    err=np.linalg.norm(vals[a,d][j]-np.stack([vals[l,OPP[d]][j] for l in pool])-bias[j],axis=1)
                    assert len(np.unique(err))==len(err)
                    rank=rankdata(err)
                    assert abs((1-(rank[0]-1)/n)-float(r['adj_'+mode+'_'+field]))<1e-10
                    ranks.append(rank)
                u,v=ranks
                joint=[(max(i,j),min(i,j)) for i,j in zip(u,v)]
                for name,keys in zip(METHODS,(u,v,joint)):
                    row.update({name+'_'+k:w for k,w in metrics(keys).items()})
                # Null expectation keeps the two wrong-candidate counts fixed for each query.
                p,q=u[1:]<u[0],v[1:]<v[0]
                row.update(both_wrong=int((p&q).sum()),expected_wrong=p.mean()*q.mean()*n,
                           neck_only_wrong=int((p&~q).sum()),shoulder_only_wrong=int((q&~p).sum()),
                           excess=(p&q).mean()-p.mean()*q.mean(),
                           impostor_rho=np.corrcoef(rankdata(u[1:]),rankdata(v[1:]))[0,1])
                rows.append(row)
    assert len(rows)==472 and sum(r['alternatives'] for r in rows)==13828
    return rows


def report(rows,out):
    summary,overlap,tests=[],[],[]
    rng=np.random.default_rng(236)
    for group in ('primary','reverse','seam','pooled','T03','right_center'):
        subset=[r for r in rows if group=='pooled' or group==r['fold'] or
                (r['fold']=='primary' and group==('T03' if r['tab'][0]=='T' else 'right_center'))]
        contrasts={}
        for mode in MODES:
            rr=[r for r in subset if r['mode']==mode]
            def col(key):
                return np.array([r[key] for r in rr])
            base=dict(group=group,mode=mode,n=len(rr),alternatives=col('alternatives').sum())
            for name in METHODS:
                summary.append(dict(**base,method=name,win=col(name+'_win').mean(),
                    top1=col(name+'_top1').sum(),top5=col(name+'_top5').sum(),
                    median_rank=np.median(col(name+'_rank')),ties=(col(name+'_ties')>1).sum()))
            both=col('both_wrong').sum()
            neck=col('neck_only_wrong').sum()
            shoulder=col('shoulder_only_wrong').sum()
            overlap.append(dict(**base,both=both,independent=col('expected_wrong').sum(),
                neck_only=neck,shoulder_only=shoulder,mean_rho=col('impostor_rho').mean(),
                mean_excess=col('excess').mean(),either_top5=np.maximum(col('neck_top5'),col('shoulder_top5')).sum(),
                both_top5=np.minimum(col('neck_top5'),col('shoulder_top5')).sum()))
            contrasts[mode+'_excess']=col('excess')
            for name in METHODS[:2]:
                contrasts[mode+'_joint_minus_'+name]=col('joint_win')-col(name+'_win')
        if group not in ('primary','reverse'):
            continue
        for size in (3,2,4):
            blocks=defaultdict(list)
            for r,v in zip(rr,np.stack(list(contrasts.values()),axis=1)):
                blocks[r['tab'][0],r['x']//size,r['y']//size].append(v)
            n=len(blocks)
            totals=np.array([np.sum(v,axis=0) for v in blocks.values()])
            weights=rng.multinomial(n,np.full(n,1/n),20000)
            boot=weights@totals/(weights@np.array(list(map(len,blocks.values()))))[:,None]
            lo,hi=np.quantile(boot,[.025,.975],axis=0)
            if n<=16:
                signs=2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
                extra=0
            else:
                signs=rng.choice([-1,1],(50000,n))
                extra=1
            p=(extra+(abs(signs@totals)>=abs(totals.sum(0))-1e-10).sum(0))/(extra+len(signs))
            order=p.argsort()
            adj=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(len(p),0,-1)))[order.argsort()]
            for i,key in enumerate(contrasts):
                tests.append(dict(group=group,size=size,blocks=n,contrast=key,
                    effect=contrasts[key].mean(),low=lo[i],high=hi[i],p=p[i],holm=adj[i]))
    out.mkdir(parents=True)
    for file,values in [('summary',summary),('overlap',overlap),('tests',tests),('joins',rows)]:
        write(out/(file+'.csv'),values)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    report(evaluate(args.source),args.output)
