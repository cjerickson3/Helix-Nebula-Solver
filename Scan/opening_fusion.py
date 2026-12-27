"""Offline pose-rank comparison. Run with
uv run --no-sync python -m Scan.opening_fusion ../geometry-236 ../opening-862 ../fusion-1370
"""
import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from .holes import correction, describe
from .opening_study import load, reference, features, openings, calibration, credit, position, DIR
from .width_offsets import read, write

MODES = ('smooth','fine')
RULES = ('worst','median','product')


def combine(ranks):
    # Integer ranks doubled to preserve midranks. Base encodes lexicographic
    # comparisons exactly, with no exchange rate between ranking criteria.
    lo,mid,hi = np.sort(np.rint(2*np.stack(ranks)).astype(np.int64),axis=0)
    base = 2*len(lo)+1
    return {'worst':(hi*base+mid)*base+lo,
            'median':(mid*base+hi)*base+lo,
            'product':lo*mid*hi}


def run(source,folder,observer=None):
    smooth,fine=load(source,folder/'cache')
    records=features(smooth,fine)
    _,pairs=reference()
    labels=sorted(smooth)
    idx={l:i for i,l in enumerate(labels)}
    poses=[records[l,d] for l in labels for d in range(4)]
    vec=np.stack([np.concatenate(v) for _,v in poses]).reshape(len(labels),4,-1)
    assert np.isfinite(vec).all()
    edges={l:describe(smooth[l]) for l in labels}
    kind=np.array([[k for k,d,x in edges[l]] for l in labels])
    xy=np.array([[x for k,d,x in edges[l]] for l in labels])
    cal={fold:calibration(pairs,records,fold) for fold in ('primary','reverse','seam')}
    bias={fold:correction({l:edges[l] for l in sorted(train)}) for fold,(train,_) in cal.items()}
    past=read(folder/'results/outline.csv')
    prior=[r for r in read(folder/'results/openings.csv') if r['pool']=='full']
    cache={}
    rows=[]
    for i,(label,sides,neighbors,fold) in enumerate(openings(pairs)):
        train,offset=cal[fold]
        assert not train.intersection([label,*neighbors])
        target=idx[label]
        err=np.zeros((5,len(labels),4))
        for d,m in zip(sides,neighbors):
            key=fold,d,m
            if key not in cache:
                j,e=idx[m],(d+2)%4
                k=kind[j,e]
                diff=xy+xy[j,e,::-1]-(bias[fold] if k=='BLANK' else bias[fold][::-1])
                rms=np.sum(diff**2,axis=(2,3))
                rms[kind==k]=np.inf
                delta=(vec-vec[j,e])*(1 if k=='BLANK' else -1)-offset
                fields=[np.sum(v*v,axis=2) for v in np.split(delta,[2,18,20],axis=2)]
                cache[key]=np.stack([rms,*fields])[:,:,(d-np.arange(4))%4]
            err+=cache[key]
            err[0,idx[m]]=np.inf
        mask=np.isfinite(err[0])
        assert mask[target,0]
        side_text=''.join(DIR[d] for d in sides)
        row=dict(label=label,k=len(sides),sides=side_text,neighbors=' '.join(neighbors),
                 fold=fold,eligible=mask.any(axis=1).sum())
        pose_scores={}
        def save(name,values,check=None,prefix=''):
            matrix=np.full(mask.shape,np.inf)
            matrix[mask]=values
            if observer is not None:
                pose_scores[name]=matrix
            result=credit(matrix,target,0)
            for field,value in result.items():
                row[name+'_'+field]=value
                if check is not None:
                    assert float(check[prefix+field])==value,(i,name,field)
        ranks=[rankdata(v[mask]) for v in err]
        assert all(str(row[k])==past[i][k] for k in ('label','sides','k','fold'))
        save('outline',ranks[0],past[i])
        for j,mode in enumerate(MODES):
            prev=prior[2*i+j]
            assert prev['mode']==mode and all(str(row[k])==prev[k] for k in row if k in prev)
            a,b=ranks[1+2*j:3+2*j]
            save(mode+'_neck',a,prev,'neck_')
            save(mode+'_shoulders',b,prev,'shoulder_')
            save(mode+'_two',np.maximum(a,b)*(2*len(a)+2)+np.minimum(a,b),prev,'joint_')
            for rule,values in combine([ranks[0],a,b]).items():
                save(mode+'_'+rule,values)
        if observer is not None:
            observer(row,labels,pose_scores)
        rows.append(row)
    assert len(past)==len(rows)==1370 and len(prior)==2740
    assert len({(r['label'],r['sides']) for r in rows})==1370
    return rows


def report(rows,out):
    summary,tests=[],[]
    rng=np.random.default_rng(236)
    methods=[m+'_'+rule for m in MODES for rule in RULES]
    for group in ('all','primary','reverse','seam','T03','center'):
        for k in (1,2,3):
            subset=[r for r in rows if r['k']==k and
                    group in ('all',r['fold'],'T03' if r['label'].startswith('T') else 'center')]
            if not subset:
                continue
            def col(key):
                return np.array([r[key] for r in subset])
            for method in ['outline',*methods]:
                one,five,rot,rank=[col(method+'_'+f) for f in ('top1','top5','orientation','rank')]
                diff=five-col('outline_top5')
                summary.append(dict(group=group,k=k,method=method,n=len(subset),
                    top1=one.mean(),top5=five.mean(),median_rank=np.median(rank),
                    oriented1=np.mean(one*rot),oriented5=np.mean(five*rot),
                    recovered=np.maximum(diff,0).sum(),lost=np.maximum(-diff,0).sum()))
            if group not in ('primary','reverse'):
                continue
            names=[(m,f) for m in methods for f in ('top1','top5')]
            blocks=defaultdict(list)
            for r in subset:
                x,y=position(r['label'])
                blocks[r['label'][0],x//3,y//3].append(
                    [r[m+'_'+f]-r['outline_'+f] for m,f in names])
            n=len(blocks)
            totals=np.array([np.sum(v,axis=0) for v in blocks.values()])
            counts=np.array([len(v) for v in blocks.values()])
            draws=rng.multinomial(n,np.full(n,1/n),20000)
            lo,hi=np.quantile((draws@totals)/(draws@counts)[:,None],[.025,.975],axis=0)
            assert n<=16
            signs=2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
            p=(abs(signs@totals)>=abs(totals.sum(0))-1e-10).mean(0)
            for j,(method,metric) in enumerate(names):
                tests.append(dict(group=group,k=k,blocks=n,method=method,metric=metric,
                    delta=totals[:,j].sum()/counts.sum(),low=lo[j],high=hi[j],p=p[j]))
        if group in ('primary','reverse'):
            family=[r for r in tests if r['group']==group]
            assert len(family)==36
            ps=np.array([r['p'] for r in family])
            order=ps.argsort()
            holm=np.minimum(1,np.maximum.accumulate(ps[order]*np.arange(len(ps),0,-1)))[order.argsort()]
            for r,v in zip(family,holm):
                r['holm']=v
    out.mkdir(parents=True)
    write(out/'openings.csv',rows)
    write(out/'summary.csv',summary)
    write(out/'tests.csv',tests)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('source','folder','out'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    report(run(args.source,args.folder),args.out)
