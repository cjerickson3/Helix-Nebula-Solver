"""Rebuild fine candidate contours in a separate cache. No SQLite writes."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
import argparse
import sqlite3

import cv2
import numpy as np
from scipy.spatial import cKDTree
from .geometry_study import scan, g, db


def read(path, rotate=False):
    im = scan.load_scan(path)
    if rotate:
        im=cv2.rotate(im,cv2.ROTATE_180)
    contours = cv2.findContours(scan.piece_mask(im[:,:,0]), cv2.RETR_EXTERNAL,
                                cv2.CHAIN_APPROX_NONE)[0]
    pcs = [SimpleNamespace(contour=q[:,0].astype(float),centroid=g.area_centroid(q[:,0]))
           for q in contours if cv2.contourArea(q)>=scan.config.PIECE_AREA_MIN]
    return pcs, scan.detect_fiducials(im), im.shape


def average(a,b,n,sigma):
    A,B = [g.smooth_closed(g.resample_closed(c,n),sigma) for c in (a,b)]
    Q,_,_=g.icp_register(A,B,initial_angles=(180.,))
    A-=g.area_centroid(A)
    dist,idx=cKDTree(Q).query(A)
    return scan.correct_anisotropy((A+Q[idx])/2),dist.mean()


def sheet(job):
    page,a,b,ref,folder=job
    target=folder/(page+'.npz')
    if target.exists():
        return page,'cached'
    cv2.setNumThreads(1)
    aa,fa,shape=read(a)
    bb,fb,_=read(b,rotate=page=="T02")
    pairs=scan.pair_passes(aa,bb,shape,scan.sheet_homography(fb,fa))
    labels=list(ref)
    stack=np.stack(list(ref.values()))
    fine={}
    for i,j,_ in pairs:
        x,y=aa[i].contour,bb[j].contour
        smooth,_=average(x,y,512,6)
        err=np.linalg.norm(stack-smooth,axis=2).max(1)
        if err.min()>.01:
            smooth,_=g.average_contours(x,y)
            err=np.linalg.norm(stack-scan.correct_anisotropy(smooth),axis=2).max(1)
        if err.min()>.01:
            continue
        label=labels[err.argmin()]
        assert label not in fine
        q,r=average(x,y,2048,2)
        if r<=12:
            fine[label]=q
    if set(fine)==set(ref):
        np.savez_compressed(target,**fine)
    return page,len(fine),sorted(set(ref)-set(fine))


def main(folder):
    folder.mkdir(exist_ok=True,parents=True)
    with sqlite3.connect('file:resources/helix_pieces.db?mode=ro',uri=True) as c:
        jobs=[]
        for sid,page,a,b in c.execute('select sheet_id,page_label,scan_a_path,scan_b_path from sheets'):
            if page in ('T03','P23','P24','P25','P26'):
                continue
            ref={l:db.unpack(q) for l,q in c.execute(
                'select piece_label,contour from pieces where sheet_id=?',(sid,))}
            jobs.append((page,a,b,ref,folder))
    with ProcessPoolExecutor(4) as pool:
        for result in pool.map(sheet,jobs):
            print(result,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    main(parser.parse_args().folder)
