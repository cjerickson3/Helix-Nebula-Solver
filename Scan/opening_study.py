"""Whole-opening study, read-only. Run from the experimental checkout."""
import argparse
from pathlib import Path
from itertools import combinations
from collections import defaultdict,Counter
import numpy as np
from scipy.stats import rankdata
from .relationships import measure
from .geometry_study import reference,g,corners,descriptor
from .holes import inventory,describe
from .width_offsets import write,position

DIR='NESW'


def load(source, cache):
    smooth={l:p.astype(float) for l,(p,_) in inventory('resources/helix_pieces.db').items()}
    smooth.update(dict(np.load(source/'smooth.npz')))
    fine=dict(np.load(source/'fine.npz'))
    for f in cache.glob('*.npz'):
        fine.update(dict(np.load(f)))
    assert set(smooth)==set(fine) and len(fine)==862
    return smooth,fine


def features(smooth,fine):
    records={}
    issues=[]
    for l,p in smooth.items():
        q=fine[l]
        ids=sorted(corners(p))
        edges=g.split_edges(p,ids)
        ordered=describe(p)
        center=g.area_centroid(p)
        for i,e in enumerate(edges):
            kind,_,xy=descriptor(e,center)
            d=next(j for j,t in enumerate(ordered) if np.array_equal(t[2],xy))
            a,b=4*ids[i],4*ids[(i+1)%4]
            line=q[np.arange(a,a+(b-a)%len(q)+1)%len(q)]
            vals=[]
            for name,arc in [('smooth',e),('fine',line)]:
                try:
                    vals.extend(measure(arc,e,kind=='BLANK')[3:])
                except (ValueError,IndexError,AssertionError) as error:
                    issues.append((l,d,kind,name,str(error)))
                    vals.extend([np.full(2,np.nan),np.full(16,np.nan)])
            records[l,d]=(kind,vals)
    print('edges',len(records),Counter(k for k,v in records.values()),'issues',len(issues),issues[:25])
    return records

def openings(pairs):
    graph=defaultdict(dict)
    for (l,d),(m,e) in pairs:
        graph[l][DIR.index(d)]=m
        graph[m][DIR.index(e)]=l
    for label,nb in sorted(graph.items()):
        for k in (1,2,3):
            for sides in combinations(sorted(nb),k):
                group={label,*[nb[d] for d in sides]}
                zones={zone(l) for l in group}
                fold=next(iter(zones)) if len(zones)==1 else 'seam'
                yield label,sides,[nb[d] for d in sides],fold


def zone(l):
    return 'reverse' if l[:3] in ('P23','P24') else 'primary'


def calibration(pairs,records,fold):
    def train(l):
        if fold=='seam':
            return l.startswith('T') or position(l)[0] not in (4,5,6,7)
        return zone(l)!=fold
    labels=set()
    diffs=[]
    for (l,d),(m,e) in pairs:
        if not train(l) or not train(m):
            continue
        labels.update([l,m])
        a,b=records[l,DIR.index(d)],records[m,DIR.index(e)]
        assert {a[0],b[0]}=={'TAB','BLANK'}
        if a[0]=='BLANK':
            a,b=b,a
        diffs.append(np.concatenate(a[1])-np.concatenate(b[1]))
    print(fold,'calibration joins',len(diffs))
    return labels,np.median(diffs,axis=0)


def credit(keys,true,rotation):
    # Each record has four entries. Equal scores split credit at each cutoff.
    best=keys.min(axis=1)
    v=best[true]
    if not np.isfinite(v):
        raise ValueError('Target incompatible')
    before=(best<v).sum()
    ties=(best==v).sum()
    rot=keys[true]==v
    orient=float(rot[rotation])/rot.sum()
    return dict(rank=before+(ties+1)/2,top1=float(before==0)/ties,
                top5=np.clip((5-before)/ties,0,1),orientation=orient)


def evaluate(records,pairs):
    labels=sorted({l for l,d in records})
    n=len(labels)
    keys=[(l,d) for l in labels for d in range(4)]
    kind=np.array([records[z][0]=='TAB' for z in keys]).reshape(n,4)
    vectors=np.stack([np.concatenate(records[z][1]) for z in keys]).reshape(n,4,-1)
    assert np.isfinite(vectors).all()
    cal={fold:calibration(pairs,records,fold) for fold in ['primary','reverse','seam']}
    blocked=np.array([l[:3] in ('P23','P24','P25','P26','T03') for l in labels])
    assert blocked.sum()==145
    indices={l:i for i,l in enumerate(labels)}
    cache={}
    def side_error(fold,d,neighbor):
        key=fold,d,neighbor
        if key not in cache:
            j=indices[neighbor]
            e=(d+2)%4
            side=(d-np.arange(4))%4
            valid=kind[:,side]!=kind[j,e]
            sign=-1 if kind[j,e] else 1
            diff=sign*(vectors[:,side]-vectors[j,e])-cal[fold][1]
            cache[key]=valid,np.stack([np.sum(x*x,axis=2) for x in
                                        np.split(diff,[2,18,20],axis=2)])
        return cache[key]
    rows=[]
    for label,sides,neighbors,fold in openings(pairs):
        assert not cal[fold][0].intersection([label,*neighbors])
        target=indices[label]
        valid=np.ones((n,4),dtype=bool)
        squared=np.zeros((4,n,4))
        for d,m in zip(sides,neighbors):
            ok,err=side_error(fold,d,m)
            valid &= ok
            squared += err
            valid[indices[m]]=False
        assert valid[target,0]
        for pool in ['full','loose']:
            mask=valid.copy()
            if pool=='loose':
                mask[blocked]=False
                mask[target]=valid[target]
            for i,mode in enumerate(['smooth','fine']):
                # RMS order per feature across sides. Rank each pose before
                # collapsing rotations so both measurements use the same pose.
                a,b=[rankdata(v[mask]) for v in squared[2*i:2*i+2]]
                # Lexicographic maximum rank then minimum rank, encoded exactly.
                joint=np.maximum(a,b)*(2*len(a)+2)+np.minimum(a,b)
                row=dict(pool=pool,mode=mode,fold=fold,label=label,
                         k=len(sides),sides=''.join(DIR[d] for d in sides),
                         neighbors=' '.join(neighbors),eligible=mask.any(axis=1).sum())
                for name,v in [('neck',a),('shoulder',b),('joint',joint)]:
                    scores=np.full((n,4),np.inf)
                    scores[mask]=v
                    result=credit(scores,target,0)
                    row.update({name+'_'+key:val for key,val in result.items()})
                rows.append(row)
    return rows


def summarize(rows):
    summary=[]
    for pool in ('full','loose'):
        for group in ('all','primary','reverse','seam','center','T03'):
            for k in (1,2,3):
                for mode in ('smooth','fine'):
                    rr=[r for r in rows if r['pool']==pool and r['mode']==mode and r['k']==k
                        and (group=='all' or r['fold']==group or
                             ('T03' if r['label'].startswith('T') else 'center')==group)]
                    if not rr:
                        continue
                    for name in ('neck','shoulder','joint'):
                        def col(key):
                            return np.array([r[name+'_'+key] for r in rr])
                        summary.append(dict(pool=pool,group=group,k=k,mode=mode,method=name,
                            openings=len(rr),targets=len(set(r['label'] for r in rr)),
                            median_eligible=np.median([r['eligible'] for r in rr]),
                            top1=col('top1').mean(),top5=col('top5').mean(),
                            median_rank=np.median(col('rank')),
                            top1_correct_rotation=np.mean(col('top1')*col('orientation')),
                            top5_correct_rotation=np.mean(col('top5')*col('orientation'))))
    return summary


def inference(rows):
    # Paired top-five changes, clustered by hidden piece in 3x3 spatial blocks.
    rng=np.random.default_rng(236)
    output=[]
    for group in ('primary','reverse'):
        for k in (1,2,3):
            blocks=defaultdict(list)
            rr=[r for r in rows if r['fold']==group and r['pool']=='full' and r['k']==k]
            for a,b in zip(rr[::2],rr[1::2]):
                assert a['mode']=='smooth' and b['mode']=='fine' and a['label']==b['label']
                x,y=position(a['label'])
                blocks[a['label'][0],x//3,y//3].append([
                    a['joint_top5']-a['neck_top5'],a['joint_top5']-a['shoulder_top5'],
                    b['joint_top5']-b['neck_top5'],b['joint_top5']-b['shoulder_top5'],
                    b['joint_top5']-a['joint_top5']])
            n=len(blocks)
            counts=np.array([len(v) for v in blocks.values()])
            sums=np.array([np.sum(v,axis=0) for v in blocks.values()])
            weights=rng.multinomial(n,np.full(n,1/n),20000)
            lo,hi=np.quantile((weights@sums)/(weights@counts)[:,None],[.025,.975],axis=0)
            assert n<=16
            signs=2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1
            p=(abs(signs@sums)>=abs(sums.sum(0))-1e-10).mean(0)
            for i,contrast in enumerate(['smooth_vs_neck','smooth_vs_shoulder','fine_vs_neck',
                                         'fine_vs_shoulder','fine_vs_smooth']):
                output.append(dict(group=group,k=k,blocks=n,contrast=contrast,
                    effect=sums[:,i].sum()/counts.sum(),low=lo[i],high=hi[i],p=p[i]))
        tests=output[-15:]
        ps=np.array([r['p'] for r in tests])
        order=ps.argsort()
        adjusted=np.minimum(1,np.maximum.accumulate(ps[order]*np.arange(15,0,-1)))[order.argsort()]
        for r,v in zip(tests,adjusted):
            r['holm']=v
    return output


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('geometry','cache','output'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    smooth,fine=load(args.geometry,args.cache)
    records=features(smooth,fine)
    _,pairs=reference()
    rows=evaluate(records,pairs)
    summary=summarize(rows)
    tests=inference(rows)
    args.output.mkdir(parents=True)
    write(args.output/'openings.csv',rows)
    write(args.output/'summary.csv',summary)
    write(args.output/'tests.csv',tests)
