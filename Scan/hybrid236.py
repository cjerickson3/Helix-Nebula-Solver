"""Hybrid two-pass registration benchmark. Run from the experimental Solver."""
from pathlib import Path
import sys
import cv2
import numpy as np
from scipy.spatial import cKDTree
from Scan.two_pass44 import marks,local,project,root
from Scan.join_audit import extract,repair,average
from Scan.geometry_study import reference,g,scan,corners,descriptor
from Scan.width_offsets import read,write,position

from Scan.holes import correction

def rigid(x,y):
    a=x.mean(0)
    b=y.mean(0)
    u,_,v=np.linalg.svd((x-a).T@(y-b))
    R=u@v
    assert np.linalg.det(R)>0
    return R,b-a@R

def refine(A,B,x,y,H):
    # Use the local rotation of the sheet transform, preserving piece scale.
    c=g.area_centroid(x)
    q=project(y,H)
    R,v=rigid(y,q)
    init=y@R+v
    delta=c-g.area_centroid(init)
    # Keep sheet prediction for small residuals. Recenter the search window
    # for larger shifts, without using the contour to fit rotation.
    if np.linalg.norm(delta)>23:
        v+=delta
    o=c.astype(int)-440
    M=np.column_stack((R.T,(v-o)))
    view=cv2.warpAffine(B,M,(880,880))
    a=cv2.warpAffine(A,np.column_stack((np.eye(2),-o)),(880,880))
    def gray(im):
        return cv2.GaussianBlur(cv2.cvtColor(im,cv2.COLOR_RGB2GRAY),(7,7),1.4)
    a,b=gray(a),gray(view)
    m=cv2.fillPoly(np.zeros_like(a),[np.rint(x-o).astype('int32')],255)
    d=cv2.distanceTransform(m,2,5)
    p=[];s=[]
    for j,i in np.argwhere(d[::36,::36]>60)*36:
        w=a[j-26:j+27,i-26:i+27]
        if w.std()<.8 or min(i,j,879-i,879-j)<70:continue
        z=cv2.matchTemplate(b[j-66:j+67,i-66:i+67],w,cv2.TM_CCOEFF_NORMED)
        _,score,_,(u,k)=cv2.minMaxLoc(z)
        if score<.48 or min(u,k,80-u,80-k)<1:continue
        def sub(a,b,c):return .5*(a-c)/(a-2*b+c+1e-12)
        shift=np.array([u+sub(*z[k,u-1:u+2]),k+sub(*z[k-1:k+2,u])])-40
        p.append([i,j]+o)
        s.append(p[-1]+shift)
    p,s=np.array(p),np.array(s)
    stats=dict(mark_shift=float(np.linalg.norm(delta)),patches=len(p),inliers=0,
               residual='',adjustment='',method='sheet')
    if len(p)>=6:
        mat,sel=cv2.estimateAffinePartial2D(s,p,ransacReprojThreshold=3)
        if mat is not None:
            keep=sel.ravel()>0
            for _ in range(3):
                if keep.sum()<5:break
                U,w=rigid(s[keep],p[keep])
                err=np.linalg.norm(s@U+w-p,axis=1)
                keep=err<=3
            if keep.sum()>=6 and keep.mean()>=.45 and np.linalg.norm(p[keep].std(0))>65:
                result=(y@R+v)@U+w
                stats.update(method='artwork',inliers=int(keep.sum()),residual=np.median(err[keep]),
                             adjustment=np.median(np.linalg.norm(result-init,axis=1)))
                return result,init,stats
    return init,init,stats

def build(dest):
    labels=reference()[0]
    audit=[r for r in read(Path('../inventory-audit-862/geometry/audit.csv')) if r['label'] in labels]
    base=Path('../inventory-audit-862/geometry')
    old=dict(np.load(base/'smooth.npz'))
    data={k:{} for k in ('marks','hybrid')}
    log=[]
    for name in sorted({r['page'] for r in audit}):
        A,B=[scan.load_scan(root/(name[:3]+t+name[4:])) for t in 'ab']
        ch=int(name[:3] in ('P27','P28'))
        # P24 B may already have been digitally turned upright.
        if name.startswith('P24') and scan.detect_fiducials(B).asymmetry[1]<1000:
            B=cv2.rotate(B,cv2.ROTATE_180)
        a,b=marks(A,'a',ch),marks(B,'b',ch)
        H,_=cv2.findHomography(b,a,0)
        assert np.max(np.linalg.norm(project(b,H)-a,axis=1))<10
        aa,bb=extract(A,ch),extract(B,ch)
        print(name,len(a),flush=True)
        upright=cv2.rotate(B,cv2.ROTATE_180)
        for r in audit:
            if r['page']!=name:continue
            l=r['label']
            x,y=aa[int(r['i'])],bb[int(r['j'])]
            if int(r['accepted']):
                x,y=repair(A,x,ch),repair(B,y,ch)
            orig,_=average(x,y,512,6)
            if np.max(abs(orig-old[l]))>.01:
                orig=scan.correct_anisotropy(g.average_contours(x,y)[0])
                assert np.max(abs(orig-old[l]))<.01,l
            x,y=[local(g.smooth_closed(g.resample_closed(p,2048),2),im,ch)
                 for p,im in [(x,A),(y,B)]]
            fitted,initial,stats=refine(A,upright,x,[5099,6599]-y,H)
            stats.update(piece=l,page=name,marks=len(a))
            log.append(stats)
            for mode,z in [('hybrid',fitted),('marks',initial)]:
                # Average signed distance fields, preserving the A traversal.
                o=g.area_centroid(x).astype(int)-450
                def field(p):
                    m=cv2.fillPoly(np.zeros((900,900),np.uint8),[np.rint(p-o).astype('int32')],255)
                    return cv2.distanceTransform(m,2,5)-cv2.distanceTransform(255-m,2,5)
                mask=(field(x)+field(z)>0).astype('uint8')
                c=max(cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0],key=cv2.contourArea)[:,0].astype(float)
                assert c.min()>0 and c.max()<899
                for n,sigma in [(512,6),(2048,2)]:
                    p=g.smooth_closed(g.resample_closed(c,n),sigma)
                    data[mode][l,n]=scan.correct_anisotropy(p-g.area_centroid(p))
    assert len(log)==len(labels)==145
    write(dest/'registration.csv',log)
    for mode,items in data.items():
        (dest/mode).mkdir()
        for n,name in [(512,'smooth'),(2048,'fine')]:
            np.savez_compressed(dest/mode/(name+'.npz'),**{l:items[l,n] for l in labels})

from Scan.holes import describe
from Scan.opening_study import credit,openings,DIR,load,zone
from Scan import elimination as el

def geometry(s,f):
    maps={}
    for l,p in s.items():
        ids=sorted(corners(p))
        desc=describe(p)
        for i,e in enumerate(g.split_edges(p,ids)):
            kind,_,xy=descriptor(e,g.area_centroid(p))
            d=next(j for j,t in enumerate(desc) if np.array_equal(t[2],xy))
            a,b=4*ids[i],4*ids[(i+1)%4]
            line=f[l][np.arange(a,a+(b-a)%2048+1)%2048]
            u=e[-1]-e[0]
            length=np.linalg.norm(u)
            x,y=u/length
            fine=(g.resample_open(line,64)-(e[0]+e[-1])/2)@[[x,-y],[y,x]]
            maps[l,DIR[d]]=kind,xy,fine,length
    return maps

def rms(x):
    return np.sqrt(np.mean(np.sum(x*x,axis=-1),axis=-1))

def joins(s,f,pairs,method):
    es=geometry(s,f)
    rows=[]
    for fold in ('primary','reverse','seam'):
        # Identical to width_offsets.test. The opening study has a wider seam buffer.
        if fold=='seam':
            hold={l for l in s if l.startswith('P') and position(l)[0] in (5,6)}
        else:
            hold={l for l in s if zone(l)==fold}
        train=set(s)-hold
        cal=[];test=[]
        for a,b in pairs:
            if es[a][0]=='BLANK':a,b=b,a
            assert es[a][0]=='TAB' and es[b][0]=='BLANK'
            if {a[0],b[0]}<=train:cal.append((a,b))
            if {a[0],b[0]}<=hold and (fold!='seam' or zone(a[0])!=zone(b[0])):
                test.append((a,b))
        for z,mode in [(1,'smooth'),(2,'fine')]:
            bias=np.median([es[a][z]+es[b][z][::-1] for a,b in cal],0)
            for a,b in test:
                pool=[v[z] for (l,d),v in es.items() if l in hold and l not in (a[0],b[0])
                      and l[0]==a[0][0] and d==b[1] and v[0]=='BLANK']
                assert pool and not {a[0],b[0]}&train
                diff=es[a][z]+es[b][z][::-1]
                err=rms(diff-bias)
                wrong=rms(es[a][z]+np.array(pool)[:,::-1]-bias)
                rows.append(dict(method=method,mode=mode,fold=fold,cal=len(cal),tab=a[0],
                                 side=a[1],blank=b[0],alternatives=len(pool),raw=rms(diff),
                                 adjusted=err,win=np.mean((wrong>err)+.5*(wrong==err)),
                                 corner=abs(es[a][3]-es[b][3])/2))
    assert len(rows)==472 and len({(r['tab'],r['side']) for r in rows})==236
    return rows

def rank(s,pairs,method):
    labels=sorted(s)
    idx={l:i for i,l in enumerate(labels)}
    es={l:describe(s[l]) for l in labels}
    tab=np.array([[k=='TAB' for k,d,x in es[l]] for l in labels])
    xy=np.array([[x for k,d,x in es[l]] for l in labels])
    cache={};biases={};rows=[]
    for fold in ('primary','reverse','seam'):
        pool={l for edge in pairs for l,_ in edge if
              ((l.startswith('T') or position(l)[0] not in (4,5,6,7))
               if fold=='seam' else zone(l)!=fold)}
        cal=[edge for edge in pairs if all(l in pool for l,_ in edge)]
        train={l for edge in cal for l,_ in edge}
        assert len(cal)==dict(primary=103,reverse=122,seam=149)[fold]
        biases[fold]=train,correction({l:es[l] for l in sorted(train)})
    for label,sides,neighbors,fold in openings(pairs):
        train,bias=biases[fold]
        assert train.isdisjoint([label,*neighbors])
        errors=np.zeros((len(labels),4))
        for d,m in zip(sides,neighbors):
            key=fold,d,m
            if key not in cache:
                k,_,y=es[m][(d+2)%4]
                diff=xy+y[::-1]-(bias if k=='BLANK' else bias[::-1])
                cost=np.sum(diff**2,axis=(2,3))
                cost[tab==(k=='TAB')]=np.inf
                cache[key]=cost[:,(d-np.arange(4))%4]
            errors+=cache[key]
            errors[idx[m]]=np.inf
        rows.append(dict(method=method,label=label,sides=''.join(DIR[d] for d in sides),
                         fold=fold,k=len(sides),**credit(errors,idx[label],0)))
    assert len(rows)==1370
    return rows

def compare(dest):
    pairs=reference()[1]
    baseline=Path('../inventory-audit-862/geometry')
    known=set(reference()[0])
    smooth=dict(np.load(baseline/'smooth.npz'))
    prior=read(Path('../opening-862/results/outline.csv'))
    results=[];ranks=[]
    for method,src in [('original',Path('../geometry-236')),('reviewed',baseline),
                       ('marks',dest/'marks'),('hybrid',dest/'hybrid')]:
        s,f=[{l:p for l,p in dict(np.load(src/(m+'.npz'))).items() if l in known}
             for m in ('smooth','fine')]
        assert set(s)==set(f)==known
        r=joins(s,f,pairs,method)
        results.extend(r)
        full={**smooth,**s}
        if method=='original':
            full=load(src,Path('../opening-862/cache'))[0]
        trial=rank(full,pairs,method)
        for old,new in zip(prior,trial):
            assert all(old[k]==new[k] for k in ['label','sides','fold'])
            if method=='original':assert float(old['rank'])==new['rank']
        ranks.extend(trial)
        for mode in ('smooth','fine'):
            a=[t for t in r if t['mode']==mode]
            print(method,mode,*[np.mean([t[k] for t in a]) for k in ('raw','adjusted','win','corner')])
        print('top5',*[sum(t['top5'] for t in trial if t['k']==k) for k in (1,2,3)])
    write(dest/'joins.csv',results)
    write(dest/'ranks.csv',ranks)
def verify(dest):
    pairs=reference()[1]
    prior=[r for r in read(Path('../opening-862/results/openings.csv'))
           if r['pool']=='full' and r['mode']=='smooth']
    root=Path('../inventory-audit-862/geometry')
    old=[dict(np.load(root/(k+'.npz'))) for k in el.MODES]
    el.GROUPS['length_shoulders']=[0,6,12]
    subset=[];cutoffs=[]
    for method in ['reviewed','marks','hybrid']:
        s,f=[{**base,**dict(np.load(dest/method/(key+'.npz')))} if method!='reviewed' else base
             for base,key in zip(old,el.MODES)]
        subset.extend(rank({k:s[k] for k in reference()[0]},pairs,method))
        records=el.geometry(s,f)
        meta,counts,_=el.evaluate(records,pairs,prior)
        for group,level in [('all','max200'),('length_shoulders','max110')]:
            c=counts[:,list(el.GROUPS).index(group),list(el.LEVELS).index(level)]
            ids,rot,wrong,poses=c.sum(0)
            cutoffs.append(dict(method=method,group=group,level=level,lost_ids=ids,
                                lost_rotations=rot,removed_wrong=wrong,removed_poses=poses))
    write(dest/'known_only.csv',subset)
    write(dest/'elimination.csv',cutoffs)

if __name__=='__main__':
    dest=Path(sys.argv[1])
    if not dest.exists():
        dest.mkdir()
        build(dest)
    if not (dest/'joins.csv').exists():
        compare(dest)
    verify(dest)
