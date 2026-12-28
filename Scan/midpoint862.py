"""Run from experimental checkout with uv run --no-sync python -m Scan.midpoint862 OUTPUT."""
from Scan.hybrid236 import (Path, sys, cv2, np, read, write, root, g, scan, marks,
    project, rigid, local, repair, extract, average, reference, describe, el, rank, joins)
import sqlite3
from concurrent.futures import ThreadPoolExecutor
base=Path('../inventory-audit-862/geometry')
audit=read(base/'audit.csv')
with sqlite3.connect('file:resources/helix_pieces.db?mode=ro',uri=True) as c:
    files={Path(a).name:(Path(a),Path(b)) for a,b in c.execute('select scan_a_path,scan_b_path from sheets') if Path(a).exists()}
names=sorted({r['page'] for r in audit})
for name in names:
    files.setdefault(name,tuple(root/(name[:3]+t+name[4:]) for t in 'ab'))

def build(dest, save_native=False):
    cache=dest/'parts'
    cache.mkdir(exist_ok=True,parents=True)
    old=dict(np.load(base/'smooth.npz'))
    assert len(audit)==len(old)==862
    def sheet(name):
        key=cache/name
        if key.with_suffix('.csv').exists():return
        A,B=map(scan.load_scan,files[name])
        assert A.shape==B.shape==(6600,5100,3)
        ch=int(name[:3] in ('P27','P28'))
        a=marks(A,'a',ch)
        fits=[]
        for t in 'ab':
            b=marks(B,t,ch)
            if min(a.min(),b.min())<=0:continue
            H,_=cv2.findHomography(b,a,0)
            if H is None:continue
            err=np.linalg.norm(project(b,H)-a,axis=1)
            if max(err)<10:fits.append((t,H,err))
        assert len(fits)==1,name
        t,H,err=fits[0]
        if t=='a':B=cv2.rotate(B,cv2.ROTATE_180)
        aa,bb=extract(A,ch),extract(B,ch)
        log=[];data={}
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
            y=[5099,6599]-y
            R,v=rigid(y,project(y,H))
            z=y@R+v
            o=g.area_centroid(x).astype(int)-450
            def field(p):
                m=cv2.fillPoly(np.zeros((900,900),np.uint8),[np.rint(p-o).astype('int32')],255)
                return cv2.distanceTransform(m,2,5)-cv2.distanceTransform(255-m,2,5)
            mask=(field(x)+field(z)>0).astype('uint8')
            c=max(cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0],key=cv2.contourArea)[:,0].astype(float)
            assert c.min()>0 and c.max()<899,l
            if save_native:
                np.save(dest/(l+'.npy'),c.astype(np.int16))
            for n,sigma in [(512,6),(2048,2)]:
                p=g.smooth_closed(g.resample_closed(c,n),sigma)
                data[l+str(n)]=scan.correct_anisotropy(p-g.area_centroid(p))
            log.append(dict(label=l,page=name,b_upright=int(t=='a'),marks=5,max_error=max(err),
                            centroid_delta=np.linalg.norm(g.area_centroid(x)-g.area_centroid(z))))
        np.savez_compressed(key.with_suffix('.npz'),**data)
        write(key.with_suffix('.csv'),log)
        print(name,len(log),flush=True)
    with ThreadPoolExecutor(2) as pool:list(pool.map(sheet,names))
    log=[];data={}
    for name in names:
        key=cache/name
        log.extend(read(key.with_suffix('.csv')))
        data.update(dict(np.load(key.with_suffix('.npz'))))
    assert len(log)==862 and len(data)==1724
    for m,n in [('smooth',512),('fine',2048)]:
        bundle={l:data[l+str(n)] for l in old}
        control=np.load(Path('../hybrid-236/marks')/(m+'.npz'))
        assert len(control.files)==145
        for l in control.files:np.testing.assert_allclose(bundle[l],control[l],atol=1e-7)
        np.savez_compressed(dest/(m+'.npz'),**bundle)
    write(dest/'registration.csv',log)

def validate(dest):
    from Scan import opening_study as study, opening_control as control
    from Scan import opening_fusion as fusion, opening_supplement as supplement
    assert not any((dest/'cache').glob('*.npz'))
    s,f=[dict(np.load(dest/(mode+'.npz'))) for mode in el.MODES]
    assert len(s)==862 and set(s)==set(f)
    pairs=reference()[1]
    assert len(pairs)==236
    before=dict(np.load(base/'smooth.npz'))
    types=lambda p:tuple(k for k,d,x in describe(p))
    changes=[l for l in s if types(s[l])!=types(before[l])]
    print('changed topology',changes,flush=True)
    path=dest/'results'
    path.mkdir(exist_ok=True)
    if not (path/'openings.csv').exists():
        rows=study.evaluate(study.features(s,f),pairs)
        write(path/'summary.csv',study.summarize(rows))
        write(path/'tests.csv',study.inference(rows))
        write(path/'openings.csv',rows)
    if not (path/'outline.csv').exists():
        control.evaluate(dest,dest)
    old=read(Path('../opening-862/results/outline.csv'))
    ranks=read(path/'outline.csv')
    prior=[r for r in read(path/'openings.csv') if r['pool']=='full' and r['mode']=='smooth']
    assert len(ranks)==len(old)==len(prior)==1370
    for a,b in zip(old,ranks):
        assert all(a[k]==b[k] for k in ['label','sides','k','fold'])
    print('ranked',sum(float(r['top5']) for r in ranks),flush=True)
    records=el.geometry(s,f)
    el.GROUPS['length_shoulders']=[0,6,12]
    for consensus in [False,True]:
        target=dest/('consensus' if consensus else 'combined')
        if not (target/'summary.csv').exists():
            el.report(*el.evaluate(records,pairs,prior,consensus),target,consensus)
        if not consensus:
            # Thresholds must match the prior marks-only experiment, since
            # all calibration joins use the same 145 reprocessed pieces.
            control=el.geometry(*[{**dict(np.load(base/(m+'.npz'))),**dict(np.load(Path('../hybrid-236/marks')/(m+'.npz')))} for m in el.MODES])
            log=[]
            for fold in ('primary','reverse','seam'):
                el.calibrate(control,pairs,fold,log)
            prior_limits=read(target/'thresholds.csv')
            assert len(log)==len(prior_limits)
            for a,b in zip(log,prior_limits):
                assert all(str(a[k])==b[k] for k in a)
    if not (dest/'supplement/summary.csv').exists():
        rows,lists=[],[]
        res=fusion.run(dest,dest,observer=lambda *v:supplement.collect(rows,lists,*v))
        assert len(rows)==1370
        supplement.report(rows,lists,dest/'supplement')
        fusion.report(res,dest/'fusion')

if __name__=='__main__':
    dest=Path(sys.argv[1])
    if not (dest/'registration.csv').exists():build(dest)
    validate(dest)
