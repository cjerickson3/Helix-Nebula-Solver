"""Offline elimination study. Run from Solver:
uv run --no-sync python -m Scan.elimination ../geometry-236 ../opening-862 ../elimination-1370
"""
import argparse
from pathlib import Path
from collections import defaultdict
import numpy as np
from .opening_study import (load, reference, g, corners, describe, descriptor, DIR,
                            position, zone, openings, write)
from .relationships import measure, measures, profile, widths
from .width_offsets import read

MODES=('smooth','fine')
FEATURES=('depth','area','neck_width','head_width','neck_position','shoulders')
NAMES=['chord']+[m+'_'+f for m in MODES for f in FEATURES]
GROUPS={k:[i] for i,k in enumerate(NAMES)}
GROUPS.update(basic=[0,1,2,3,4,7,8,9,10],locations=[5,11],
              shoulders=[6,12],position_shoulders=[5,6,11,12],
              smooth=[*range(7)],fine=[0,*range(7,13)],all=list(range(13)))
LEVELS={'p95':.95,'p98':.98,'p99':.99,'p995':.995,'max':1.,
        'max110':1.1,'max125':1.25,'max150':1.5,'max200':2.}


def geometry(smooth,fine):
    rows={}
    for label,p in smooth.items():
        q=fine[label]
        ids=sorted(corners(p))
        ordered=describe(p)
        for i,e in enumerate(g.split_edges(p,ids)):
            kind,_,xy=descriptor(e,g.area_centroid(p))
            d=next(j for j,t in enumerate(ordered) if np.array_equal(t[2],xy))
            a,b=4*ids[i],4*ids[(i+1)%4]
            arc=q[np.arange(a,a+(b-a)%len(q)+1)%len(q)]
            u=e[-1]-e[0]
            length=np.linalg.norm(u)
            v=np.array([-u[1],u[0]])/length
            h=(e-e[0])@v
            v*=np.sign(h[np.argmax(abs(h))])
            values=[length]
            for line in [e,arc]:
                width=widths(profile(line,e))
                neck,shoulder=measure(line,e,kind=='BLANK')[3:]
                values.extend([np.max((line-e[0])@v),measures(line,e)['area_px2'],
                               width['neck_px'],width['head_px'],*neck,*shoulder])
            rows[label,d]=(kind,np.array(values))
    assert len(rows)==3448
    return rows


def residual(delta):
    # Keep units within each feature. No cross-feature sum or score.
    chunks=[np.abs(delta[...,:1])]
    for start in (1,23):
        chunks.append(np.abs(delta[...,start:start+4]))
        for offset,n in [(4,2),(6,16)]:
            v=delta[...,start+offset:start+offset+n]
            chunks.append(np.sqrt(np.sum(v*v,axis=-1,keepdims=True)/(2 if n==2 else 8)))
    return np.concatenate(chunks,axis=-1)


def calibrate(records,pairs,fold,log,training_labels=None):
    def train(l):
        if fold=='seam':
            return l[0]=='T' or position(l)[0] not in (4,5,6,7)
        return zone(l)!=fold
    diffs=[]
    labels=set()
    for (l,d),(m,e) in pairs:
        if training_labels is not None:
            if l not in training_labels or m not in training_labels:
                continue
        elif not train(l) or not train(m):
            continue
        k,a=records[l,DIR.index(d)]
        t,b=records[m,DIR.index(e)]
        assert k!=t
        diffs.append((a-b)*(1 if k=='TAB' else -1))
        labels.update([l,m])
    if training_labels is None:
        assert len(diffs)==dict(primary=103,reverse=122,seam=149)[fold]
    else:
        assert labels==training_labels
    bias=np.median(diffs,axis=0)
    err=residual(np.array(diffs)-bias)
    limits=np.stack([np.quantile(err,q,axis=0,method='inverted_cdf') if q<1
                     else q*err.max(0) for q in LEVELS.values()])
    assert np.all(limits>0)
    for i,feature in enumerate(NAMES):
        log.append(dict(fold=fold,n=len(diffs),feature=feature,**dict(zip(LEVELS,limits[:,i]))))
    return labels,bias,limits


def evaluate(records,pairs,prior,consensus=False):
    labels=sorted({l for l,d in records})
    idx={l:i for i,l in enumerate(labels)}
    poses=[records[l,d] for l in labels for d in range(4)]
    tab=np.array([k=='TAB' for k,_ in poses]).reshape(-1,4)
    vec=np.stack([v for _,v in poses]).reshape(len(labels),4,-1)
    assert vec.shape==(862,4,45) and np.isfinite(vec).all()
    log=[]
    cal={f:calibrate(records,pairs,f,log) for f in ('primary','reverse','seam')}
    cache={}
    meta=[]
    counts=[]
    for number,(l,sides,neighbors,fold) in enumerate(openings(pairs)):
        train,bias,limits=cal[fold]
        assert train.isdisjoint([l,*neighbors])
        t=idx[l]
        valid=np.ones_like(tab)
        # A pose must pass every known edge, with the same rotation.
        worst=np.zeros((len(NAMES),*tab.shape),dtype=np.uint8)
        for d,m in zip(sides,neighbors):
            key=fold,d,m
            if key not in cache:
                j,e=idx[m],(d+2)%4
                col=(d-np.arange(4))%4
                diff=(vec[:,col]-vec[j,e])*(-1 if tab[j,e] else 1)
                values=residual(diff-bias)
                cuts=np.stack([np.searchsorted(limits[:,i]+1e-9,values[:,:,i])
                               for i in range(len(NAMES))]).astype(np.uint8)
                # kth largest cutoff requires k disagreements on this same side.
                cache[key]=tab[:,col]!=tab[j,e],np.sort(cuts,axis=0)[::-1] if consensus else cuts
            ok,err=cache[key]
            valid &= ok
            valid[idx[m]]=False
            np.maximum(worst,err,out=worst)
        assert valid[t,0]
        row=dict(label=l,k=len(sides),sides=''.join(DIR[d] for d in sides),fold=fold,
                 neighbors=' '.join(neighbors),eligible=int(valid.any(1).sum()))
        assert all(str(value)==prior[number][k] for k,value in row.items())
        row.update(wrong_initial=len(labels)-len(sides)-1,wrong_eligible=row['eligible']-1,
                   poses=int(valid.sum()))
        meta.append(row)
        # Each cutoff index encodes the first threshold that accepts a pose.
        cut=worst
        cut[:,~valid]=len(LEVELS)
        result=[]
        for indexes in ([[i] for i in range(len(NAMES))] if consensus else GROUPS.values()):
            threshold=cut[indexes[0]] if len(indexes)==1 else cut[indexes].max(0)
            distinct=threshold.min(1)
            def hits(values):
                return np.bincount(values.ravel(),minlength=len(LEVELS)+1)[:-1].cumsum()
            levels=np.arange(len(LEVELS))
            lost=levels<distinct[t]
            lost_pose=levels<threshold[t,0]
            eliminated=row['wrong_eligible']-(hits(distinct)-(~lost).astype(int))
            removed=row['poses']-hits(threshold)
            result.append(np.stack([lost,lost_pose,eliminated,removed],axis=1))
        counts.append(result)
    assert len(meta)==len(prior)==1370
    return meta,np.array(counts),log


def report(meta,counts,log,out,consensus=False):
    methods=[f"fail_{k}" for k in range(1,len(NAMES)+1)] if consensus else list(GROUPS)
    summary=[]
    for group in ('all','primary','reverse','seam'):
        for k in range(4):
            ix=[i for i,r in enumerate(meta) if (not k or k==r['k']) and
                (group=='all' or group==r['fold'])]
            if not ix:
                continue
            base={key:sum(meta[i][key] for i in ix) for key in
                  ('wrong_initial','wrong_eligible','poses')}
            totals=counts[ix].sum(axis=0)
            for a,method in enumerate(methods):
                for b,level in enumerate(LEVELS):
                    lost,wrong_pose,eliminated,removed=totals[a,b]
                    summary.append(dict(group=group,k=k,n=len(ix),method=method,level=level,
                        **base,lost_ids=lost,lost_poses=wrong_pose,wrong_removed=eliminated,
                        wrong_fraction=eliminated/base['wrong_eligible'],poses_removed=removed,
                        pose_fraction=removed/base['poses'],
                        mean_remaining=(base['wrong_eligible']-eliminated+len(ix)-lost)/len(ix)))
    out.mkdir(parents=True)
    write(out/'thresholds.csv',log)
    write(out/'summary.csv',summary)
    write(out/'openings.csv',meta)
    np.savez_compressed(out/'counts.npz',counts=counts,methods=methods,levels=list(LEVELS),
                        fields=['lost_id','lost_pose','wrong_removed','poses_removed'])
    for r in summary:
        if r['group']=='all' and not r['k'] and (r['method']=='all' or r['level']=='max'):
            print(r['method'],r['level'],r['lost_ids'],r['lost_poses'],
                  round(r['wrong_fraction']*100,2),round(r['pose_fraction']*100,2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('geometry','folder','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--consensus',action='store_true',help='Test k simultaneous failures on a single side')
    args=parser.parse_args()
    records=geometry(*load(args.geometry,args.folder/'cache'))
    prior=[r for r in read(args.folder/'results/openings.csv')
           if r['pool']=='full' and r['mode']=='smooth']
    report(*evaluate(records,reference()[1],prior,args.consensus),args.output,args.consensus)
