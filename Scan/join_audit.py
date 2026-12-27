"""Targeted re-extraction audit, read-only source scans and SQLite."""
from pathlib import Path
import argparse
import cv2
import numpy as np
from . import scan, geometry as g, elimination as el
from .opening_cache import average
from .rectangular import corners, descriptor
from .width_offsets import read, write
from .width_study import widths, profile

LABELS=['P24-C3','P24-D3','P25-F4','P25-F5']
SOURCES=['P24a-Nebula Lower Left corner.png','P28a-Nebula Rescan Center pieces.png',
         'P25a-Nebula Upper Right corner.png','P25a-Nebula Upper Right corner.png']
REPAIR={'P24-D3','P25-F4'}


def extract(im,ch):
    mask=scan.piece_mask(im[:,:,ch])
    cc=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    return [c[:,0].astype(float) for c in cc if cv2.contourArea(c)>=50000]


def repair(im,pts,ch,ratio=.85):
    # Add only bright blue/neutral artwork rejected by the backing channel.
    # Both backings have low blue relative to their dominant channel.
    x,y,w,h=cv2.boundingRect(pts.astype(np.int32))
    dx,dy=max(0,x-100),max(0,y-100)
    crop=im[dy:y+h+100,dx:x+w+100]
    signal=crop[:,:,ch].copy()
    signal[crop[:,:,2]>=ratio*signal]=0
    mask=scan.piece_mask(signal,scan.threshold_level(im[:,:,ch]))
    cc=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    center=tuple(g.area_centroid(pts)-[dx,dy])
    chosen,=[c for c in cc if cv2.pointPolygonTest(c,center,False)>=0]
    x,y,w,h=cv2.boundingRect(chosen)
    assert x>0 and y>0 and x+w<mask.shape[1] and y+h<mask.shape[0]
    return chosen[:,0].astype(float)+[dx,dy]


def recover(root,l,name,original):
    ch=int(name.startswith('P28'))
    im=scan.load_scan(root/name)
    second=scan.load_scan(root/(name[:3]+'b'+name[4:]))
    H=scan.sheet_homography(scan.detect_fiducials(second,channel=ch),
                            scan.detect_fiducials(im,channel=ch))
    def err(v):
        p=g.smooth_closed(g.resample_closed(v))
        return np.linalg.norm(scan.correct_anisotropy(p-g.area_centroid(p))-original,axis=1).mean()
    a=min(extract(im,ch),key=err)
    def dist(v):
        c=g.area_centroid(v)
        pos=cv2.perspectiveTransform(c[None,None],H)[0,0] if H is not None else im.shape[1::-1]-c
        return np.linalg.norm(pos-g.area_centroid(a))
    b=min(extract(second,ch),key=dist)
    p,r=average(a,b,512,6)
    delta=np.max(abs(p-original))
    print(l,'original',r,'archive delta',delta,'distance',dist(b),flush=True)
    assert delta<.01
    aa,bb=repair(im,a,ch),repair(second,b,ch)
    s,rs=average(aa,bb,512,6)
    f,rf=average(aa,bb,2048,2)
    print('repair',rs,rf,corners(s),s[corners(s)].round(),flush=True)
    origin=lambda v:g.area_centroid(g.smooth_closed(g.resample_closed(v)))
    x,y=np.rint(origin(a)).astype(int)-430
    return s,f,dict(image=im[y:y+860,x:x+860],old=origin(a)-[x,y],new=origin(aa)-[x,y],
                    before=r,after=rs,raw_a=aa-[x,y])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('scans','source','output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    out=args.output
    out.mkdir(parents=True)
    s,f=[dict(np.load(args.source/(key+'.npz'))) for key in ('smooth','fine')]
    for label,name in zip(LABELS,SOURCES):
        if label in REPAIR:
            s[label],f[label],meta=recover(args.scans,label,name,s[label])
            np.savez(out/(label+'.npz'),**meta)
    for key,data in [('smooth',s),('fine',f)]:
        np.savez_compressed(out/(key+'.npz'),**data)
        with np.load(args.source/(key+'.npz')) as original:
            assert {k for k in data if not np.array_equal(data[k],original[k])}==REPAIR
