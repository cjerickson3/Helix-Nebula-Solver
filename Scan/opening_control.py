"""Compare the existing smooth outline RMS method on identical folds and candidate masks."""
from .opening_study import load,reference,openings,zone,position,describe,credit,write
from .holes import correction
from .width_offsets import read
from pathlib import Path
import numpy as np
import argparse


def evaluate(source,folder):
    smooth,_=load(source,folder/'cache')
    labels=sorted(smooth)
    es={l:describe(smooth[l]) for l in labels}
    kinds=np.array([[k for k,d,x in es[l]] for l in labels])
    xy=np.array([[x for k,d,x in es[l]] for l in labels])
    _,pairs=reference()
    biases={}
    for fold in ('primary','reverse','seam'):
        training={l for edge in pairs for l,_ in edge if
                  ((l.startswith('T') or position(l)[0] not in (4,5,6,7))
                   if fold=='seam' else zone(l)!=fold)}
        # Restrict to endpoints of calibration joins, as in the feature study.
        training={l for edge in pairs if all(z in training for z,_ in edge) for l,_ in edge}
        biases[fold]=correction({l:es[l] for l in sorted(training)})
    cache={}
    rows=[]
    prior=[r for r in read(folder/'results/openings.csv') if r['mode']=='smooth' and r['pool']=='full']
    for idx,(label,sides,neighbors,fold) in enumerate(openings(pairs)):
        errors=np.zeros((len(labels),4))
        for d,m in zip(sides,neighbors):
            key=(fold,d,m)
            if key not in cache:
                e=(d+2)%4
                k,_,y=es[m][e]
                bias=biases[fold]
                diff=xy+y[::-1]-(bias if k=='BLANK' else bias[::-1])
                cost=np.sum(diff**2,axis=(2,3))
                cost[kinds==k]=np.inf
                cache[key]=cost[:,(d-np.arange(4))%4]
            errors+=cache[key]
            errors[labels.index(m)]=np.inf
        r=prior[idx]
        assert r['label']==label and r['fold']==fold and int(r['eligible'])==np.isfinite(errors).any(1).sum()
        result=credit(errors,labels.index(label),0)
        rows.append(dict(label=label,sides=r['sides'],fold=fold,k=len(sides),**result))
    assert len(rows)==len(prior)==1370
    write(folder/'results/outline.csv',rows)
    for k in (1,2,3):
        group=[r for r in rows if r['k']==k]
        print(k,len(group),*[np.mean([r[f] for r in group]) for f in ('top1','top5')],
              np.median([r['rank'] for r in group]),np.mean([r['top1']*r['orientation'] for r in group]))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geometry',type=Path)
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    evaluate(args.geometry,args.folder)
