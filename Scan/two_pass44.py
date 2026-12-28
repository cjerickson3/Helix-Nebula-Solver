"""P28/T03 diagnostic. Landmarks are interior-artwork rigid fits and guided seams.
Positive offsets mean short of the seam. Run from the experimental checkout.
"""
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial import cKDTree
from Scan.join_audit import scan, g, extract, write
cv2.setNumThreads(2)
root=Path.home()/'Documents/puzzles/Helix_Nebula/Nebula_Eye'
import sys
out=Path(sys.argv[1]) if __name__=='__main__' else None
if out is not None:
 out.mkdir(parents=True)
 marks44=dict(np.load(Path(__file__).with_name('landmarks44.npz')))

def marks(im,t,ch):
 if t=='b': im=im[::-1,::-1]
 result=[]
 for x,y in [(190,300),(4950,315),(4920,6270),(170,6280),(2110,220)]:
  x0=max(x-(320 if x==2110 else 165),0);y0=y-170
  z=im[y0:y+170,x0:x+(320 if x==2110 else 165),ch]
  m=cv2.GaussianBlur(z,(7,7),2)
  _,mask=cv2.threshold(m,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
  cs=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
  cs=[p for p in cs if 3500<cv2.contourArea(p)<24000]
  if not cs:result.append([0,0]);continue
  p=max(cs,key=cv2.contourArea)
  M=cv2.moments(p)
  assert cv2.contourArea(p)>3500
  result.append([x0+M['m10']/M['m00'],y0+M['m01']/M['m00']])
 return np.array(result)

def apply(p,W):
 return p@W[:2]+W[2]

def project(p,H):
 return cv2.perspectiveTransform(p[None].astype(float),H)[0]

def sd(m):
 return cv2.distanceTransform(255-m,2,5)-cv2.distanceTransform(m,2,5)

def field(p,o):
 return sd(cv2.fillPoly(np.zeros((890,890),np.uint8),[np.rint(p-o).astype('int32')],255))

def surface(d):
 cc=cv2.findContours((d<0).astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
 p=max(cc,key=cv2.contourArea)[:,0]
 assert p.min()>0 and p.max()<889
 return sd(cv2.fillPoly(np.zeros(d.shape,np.uint8),[p],255))

def local(p,im,ch):
 # Sample -42..42 pixels across each boundary in its native scan.
 q=cv2.GaussianBlur(np.tile(p,(3,1)),(1,43),0)[len(p):2*len(p)]
 t=np.gradient(q,axis=0)
 n=t[:,::-1]*[1,-1]*np.sign(cv2.contourArea(q.astype('float32'),oriented=True))
 n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6)
 offsets=np.arange(-42,43)
 xy=(p[:,None,:]+offsets[None,:,None]*n[:,None,:]).astype('float32')
 y=cv2.remap(im,xy,None,cv2.INTER_LINEAR)[:,:,ch].astype('float32')
 y=cv2.GaussianBlur(y,(7,5),1.4)
 lo=np.median(y[:,:14],1)
 hi=np.median(y[:,-14:],1)
 mid=(lo+hi)/2
 ok=(y[:,:-1]<=mid[:,None])&(y[:,1:]>mid[:,None])
 j=np.argmin(np.where(ok,abs(offsets[:-1]),999),axis=1)
 i=np.arange(len(j))
 shift=offsets[j]+(mid-y[i,j])/np.maximum(y[i,j+1]-y[i,j],1e-5)
 shift=np.where((hi-lo>25)&(abs(shift)<28),shift,0)
 shift=np.mean([np.roll(shift,k) for k in range(-3,4)],0)
 return p+shift[:,None]*n

def evaluate(pg):
 ch=int(pg=='P28')
 A,B=[scan.load_scan(root/(f'P28{t}-Nebula Rescan Center pieces.png' if ch else f'T03{t}-expanded.png')) for t in 'ab']
 a,b=marks(A,'a',ch),marks(B,'b',ch)
 assert a.min()>0 and b.min()>0
 H,_=cv2.findHomography(b,a,0)
 print(pg,'fit errors',np.linalg.norm(project(b,H)-a,axis=1).round(2))
 paths={k:v for k,v in marks44.items() if '_' in k and k.startswith('P' if ch else 'T')}
 pairs=[tuple(k.split('_')) for k in paths]
 labels=sorted(set(sum(pairs,())))
 pieces=[extract(x,ch) for x in (A,B)]
 fields={}
 for l in labels:
  X,Y=[marks44[l+t] for t in 'ab']
  raw=[]
  for t,pcs in zip('ab',pieces):
   u=marks44[l+t+'center']
   center=u if t=='a' else [5099,6599]-u
   p=min(pcs,key=lambda k:np.linalg.norm(g.area_centroid(k)-center))
   assert np.linalg.norm(g.area_centroid(p)-center)<60
   p=g.smooth_closed(g.resample_closed(p,2048),2)
   raw.append(p if t=='a' else [5099,6599]-p)
  x,y=raw
  xa=apply(x,X)
  yf=apply(project(y,H),X)
  ya=apply(y,Y)
  motion=np.linalg.norm(yf-ya,axis=1)
  o=xa.mean(0).astype(int)-445
  # Average using the solver's closest-point registration. Place its center
  # midway between the two artwork-registered area centroids.
  q,_,_=g.icp_register(x,y,initial_angles=(0.,))
  centered=x-g.area_centroid(x)
  mid=(centered+q[cKDTree(q).query(centered)[1]])*.5
  m={'icp':field(mid@X[:2]+(g.area_centroid(xa)+g.area_centroid(ya))/2,o)}
  da=field(xa,o)
  for mode,curve in [('marks',yf),('art',ya)]:
   db=field(curve,o)
   mean=(da+db)*.5
   dy,dx=np.gradient(cv2.GaussianBlur(mean,(0,0),5))
   # +Y points down the A scan. B is clear at the top, A at the bottom.
   ny=(dx*X[1,0]+dy*X[1,1])/np.maximum(np.hypot(dx,dy),1e-5)
   m[mode+'_mean']=surface(mean)
   m[mode+'_clear']=surface(mean+np.clip(ny*2,-1,1)*(da-db)*.5)
  xa2=apply(local(x,A,ch),X)
  y2=[5099,6599]-local([5099,6599]-y,B,ch)
  da=field(xa2,o)
  for mode,curve in [('marks_local',apply(project(y2,H),X)),('art_local',apply(y2,Y))]:
   db=field(curve,o)
   mean=(da+db)*.5
   dy,dx=np.gradient(cv2.GaussianBlur(mean,(0,0),5))
   ny=(dx*X[1,0]+dy*X[1,1])/np.maximum(np.hypot(dx,dy),1e-5)
   m[mode+'_mean']=surface(mean)
   m[mode+'_clear']=surface(mean+np.clip(ny*2,-1,1)*(da-db)*.5)
  fields[l]=(o,m)
  moves.append(dict(piece=l,median_px=np.median(motion),p95_px=np.percentile(motion,95)))
 for l,r in pairs:
  line=paths[l+'_'+r]
  arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
  x,y=[np.rint(np.interp(np.arange(20,arc[-1]-20),arc,z)).astype(int) for z in line.T]
  for method in m:
   d=[]
   for k in [l,r]:
    (u,v),maps=fields[k]
    assert min((x-u).min(),(y-v).min())>=0
    d.append(maps[method][y-v,x-u])
   z=np.stack(d)
   results.append(dict(page=pg,first=l,second=r,method=method,mae=np.abs(z).mean(),within10=100*np.mean(abs(z)<=10),gap=z.sum(0).mean(),p95=np.percentile(abs(z),95)))
 print('motion',np.percentile([r['median_px'] for r in moves if r['piece'] in labels],[0,50,100]))
moves=[];results=[]
if __name__=="__main__":
 for page in ['P28','T03']:evaluate(page)
 for pg in ['P28','T03','all','focus']:
  for method in dict.fromkeys(r['method'] for r in results):
   s=[r for r in results if (pg in [r['page'],'all'] or (pg=='focus' and r['first']=='P24-F1' and r['second']=='P24-F2')) and r['method']==method]
   print(pg,method,len(s),*[round(float(np.mean([r[k] for r in s])),2) for k in ('mae','within10','gap')])
 assert len(results)==396
 write(out/'methods44plus.csv',results)
 write(out/'motion31plus.csv',moves)
