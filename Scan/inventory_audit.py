"""Reproduce with uv run --no-sync python -m Scan.inventory_audit from Solver.

Compare both passes with the backing-relative blue mask. The approved list
is a manual image review of local deviations >=24 px, independent of ranks.
Use an empty output folder. Geometry holds all 862 records, so load with
an empty fine cache. The original cache would override 717 fine outlines.
"""
from Scan.join_audit import Path,cv2,np,g,el,scan,average,read,write,REPAIR
from Scan.geometry_study import OFFSETS
from scipy.spatial import cKDTree
from concurrent.futures import ThreadPoolExecutor
import sqlite3,csv
from types import SimpleNamespace
cv2.setNumThreads(1)
root=Path.home()/'Documents/puzzles/Helix_Nebula/Nebula_Eye'
out=Path('../inventory-audit-862-reproduction')
out.mkdir()
s,f=el.load(Path('../geometry-236'),Path('../opening-862/cache'))
jobs=[]
with sqlite3.connect('file:resources/helix_pieces.db?mode=ro',uri=True) as db:
 for page,a,b in db.execute('select page_label,scan_a_path,scan_b_path from sheets'):
  if page not in OFFSETS:jobs.append((page,Path(a),Path(b)))
for page in [*OFFSETS,'P27','P28']:
 for a in root.glob(page+'a*.png'):
  if 'assembled' not in a.name.lower():jobs.append((page,a,a.with_name(page+'b'+a.name[4:])))
def repair(im,pts,ch,ratio=.85,level=None):
    # Add only bright blue/neutral artwork rejected by the backing channel.
    # Both backings have low blue relative to their dominant channel.
    x,y,w,h=cv2.boundingRect(pts.astype(np.int32))
    dx,dy=max(0,x-100),max(0,y-100)
    crop=im[dy:y+h+100,dx:x+w+100]
    signal=crop[:,:,ch].copy()
    signal[crop[:,:,2]>=ratio*signal]=0
    mask=scan.piece_mask(signal,level)
    cc=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    center=tuple(g.area_centroid(pts)-[dx,dy])
    chosen,=[c for c in cc if cv2.pointPolygonTest(c,center,False)>=0]
    x,y,w,h=cv2.boundingRect(chosen)
    assert x>0 and y>0 and x+w<mask.shape[1] and y+h<mask.shape[0]
    return chosen[:,0].astype(float)+[dx,dy]


def run(job):
 page,a,b=job
 target=out/(a.stem+'.csv')
 if target.exists():return
 ch=int(page in ('P27','P28'))
 def load(path):
  im=scan.load_scan(path)
  if page=='T02' and path==b:im=cv2.rotate(im,cv2.ROTATE_180)
  if page in OFFSETS or ch:pcs=scan.extract_pieces(im,channel=ch)[0]
  else:pcs=[SimpleNamespace(contour=x,centroid=g.area_centroid(x)) for x in extract(im,ch) if cv2.contourArea(x.astype('float32'))>=scan.config.PIECE_AREA_MIN]
  return im,pcs,scan.detect_fiducials(im,channel=ch),scan.threshold_level(im[:,:,ch])
 A,aa,fa,ta=load(a);B,bb,fb,tb=load(b)
 pairs={i:j for i,j,_ in scan.pair_passes(aa,bb,A.shape,scan.sheet_homography(fb,fa))}
 if page=='P25':
  for r in read(Path('../geometry-236/recovery.csv')):pairs[int(r['a_index'])]=int(r['new_b'])
 labels=[l for l in s if l.startswith(page) or ch and l[:3] in OFFSETS]
 stack=np.stack([s[l] for l in labels])
 rows=[]
 for i,j in pairs.items():
  x,y=aa[i].contour,bb[j].contour
  p,r=average(x,y,512,6)
  err=np.max(abs(stack-p),axis=(1,2))
  if err.min()>.01:
   p=scan.correct_anisotropy(g.average_contours(x,y)[0]);err=np.max(abs(stack-p),axis=(1,2))
  if err.min()>.01:continue
  l=labels[err.argmin()]
  def test(im,v,t):
   u=repair(im,v,ch,level=t)
   d=cKDTree(u).query(v)[0]
   z=v[d.argmax()]
   return u,round(d.max(),2),round(cv2.contourArea(u.astype('f'))-cv2.contourArea(v.astype('f'))),z
  X,da,ga,za=test(A,x,ta);Y,dbb,gb,zb=test(B,y,tb)
  row=dict(label=l,page=a.name,i=i,j=j,da=da,db=dbb,ga=ga,gb=gb,before=r,after='')
  if max(da,dbb)>=6 or max(ga,gb)>1000:
   P,R=average(X,Y,512,6);Q,T=average(X,Y,2048,2)
   row['after']=R
   np.savez(out/(l+'.npz'),p=P,q=Q)
   crops=[]
   for im,v,u,z in [(A,x,X,za),(B,y,Y,zb)]:
    o=z.astype(int)-150
    o=np.clip(o,0,np.array(im.shape[1::-1])-300)
    h,k=o
    c=im[k:k+300,h:h+300].copy()
    for w,color in [(v,(255,60,40)),(u,(0,255,180))]:cv2.polylines(c,[w.astype('int32')-o],True,color,2)
    crops.append(c)
   cv2.imwrite(str(out/(l+'.jpg')),np.hstack(crops)[:,:,::-1])
  rows.append(row)
 if rows:write(target,rows)
 print(page,len(rows),flush=True)
def study(out,approved):
 rows=[r for file in out.glob('*.csv') for r in csv.DictReader(open(file))]
 assert len(rows)==862 and {r['label'] for r in rows}==set(s)
 assert REPAIR<=approved<=set(s)
 dest=out/'geometry'
 dest.mkdir()
 for row in rows:
  l=row['label']
  row['accepted']=int(l in approved)
  if l in approved:
   with np.load(out/(l+'.npz')) as data:
    assert float(row['after'])<float(row['before'])
    s[l],f[l]=data['p'],data['q']
 write(dest/'audit.csv',sorted(rows,key=lambda r:r['label']))
 np.savez_compressed(dest/'smooth.npz',**s)
 np.savez_compressed(dest/'fine.npz',**f)
 records=el.geometry(s,f)
 prior=[r for r in read(Path('../opening-862/results/openings.csv'))
        if r['pool']=='full' and r['mode']=='smooth']
 for flag in (False,True):
  el.report(*el.evaluate(records,el.reference()[1],prior,flag),
            out/('consensus' if flag else 'elimination'),flag)

if __name__=='__main__':
 with ThreadPoolExecutor(2) as pool:list(pool.map(run,jobs))
 study(out,set('P24-D3 P25-F4 T02-B5 T02-D6 P02-C4 T02-B4 T02-A5 P04-B1 P14-C5 T02-B3 T02-D2 T02-D1 P26-B6 P26-B4 T03-E2 T03-D2 P25-B5 T03-C3 P24-E3 P25-F1 P24-B6 P25-B3 P25-A4 T01-A3 T01-A6 P25-C2 T03-C2 P24-F2 P26-B2 P24-F1 P25-C5 P23-E5 P26-A1 P23-F3 P26-B1'.split()))
