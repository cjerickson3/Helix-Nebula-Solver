"""Rank candidates by fitting three sides to a 600 dpi assembled scan."""
import sys
import cv2
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import least_squares
from .holes import inventory, correction, describe, g, corners

# Crop origin, approximate NW NE SE SW corners in crop, required NESW.
SPOTS = {
    'A9': (0,4100, [(95,202),(560,202),(525,681),(65,690)], 'BTB?'),
    'D1': (1150,165, [(225,240),(672,240),(682,725),(232,720)], '?TBT'),
}
PLACED = {'P14-C3','P04-C5'}


def fit(data,scan,spot):
    x,y,box,pattern=SPOTS[spot]
    red=scan[y:y+900,x:x+900,2]
    mask=(cv2.GaussianBlur(red,(11,11),2)>120).astype('uint8')
    _,labels=cv2.connectedComponents(mask)
    assert mask[450,450]
    contour=max(cv2.findContours((labels==labels[450,450]).astype('uint8'),
                                cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0],key=cv2.contourArea)
    pts=contour[:,0]
    pts=pts[((pts>5)&(pts<894)).all(1)]
    tree=cKDTree(pts)
    box=np.array(box,float)
    results=[]
    for label,(p,col) in data.items():
        if label[:3] in ('P23','P24','P25','P26','T03') or label in PLACED:
            continue
        desc=describe(p)
        arcs=g.split_edges(p,corners(p))
        # DB contours run counterclockwise in image coordinates.
        assert g._signed_area(p)<0
        sides={describe_dir:arc for arc in arcs
               for describe_dir in [direction(arc,g.area_centroid(p))]}
        if len(sides)!=4:
            continue
        for r in range(4):
            order='NESW'[-r:]+'NESW'[:-r]
            if any(k!='?' and desc['NESW'.index(d)][0][0]!=k for k,d in zip(pattern,order)):
                continue
            corners_xy=np.array([sides[d][-1] for d in order])
            center=corners_xy.mean(0)
            source=np.array([g.resample_open(sides[d],60)[3:-3] for k,d in zip(pattern,order) if k!='?'])
            z=(corners_xy-center)@[1,1j]
            target=(box-box.mean(0))@[1,1j]
            theta=np.angle(np.vdot(z,target))
            samples=(source-center)@[1,1j]
            def residual(params):
                a,dx,dy=params
                v=samples*np.exp(1j*(theta+a/250))
                xy=np.stack([v.real,v.imag],-1)+box.mean(0)+[dx,dy]
                return (xy-tree.data[tree.query(xy)[1]]).ravel()
            opt=least_squares(residual,[0.,0.,0.],max_nfev=35)
            err=np.sqrt((opt.fun.reshape(3,-1,2)**2).sum(2).mean(1))
            results.append((np.linalg.norm(err)/np.sqrt(3),label,r*90,err,col))
    return sorted(results)


def direction(arc,center):
    d=(arc[0]+arc[-1])/2-center
    return 'ESWN'[round(np.arctan2(d[1],d[0])*2/np.pi)%4]


if __name__=='__main__':
    data=inventory(sys.argv[1])
    scan=cv2.imread(sys.argv[2])
    edges={l:describe(p) for l,(p,_) in data.items()}
    bias=correction(edges)
    for spot in SPOTS:
        hits=fit(data,scan,spot)
        print(spot,len(hits))
        # A10 is inconsistent with the archive. Use the scan for that edge only.
        refs = {'A9': ['P24-A3','P24-A4',None,None],
                'D1': [None,'P23-E1','P23-D2','P23-C1']}[spot]
        def neighbor_score(hit):
            _,label,angle,_,_=hit
            errors=[]
            for i,ref in enumerate(refs):
                if ref is None:
                    continue
                k,_,v=edges[label][(i-angle//90)%4]
                _,_,w=edges[ref][(i+2)%4]
                delta=v+w[::-1]-(bias if k=='TAB' else bias[::-1])
                errors.append(np.linalg.norm(delta)/8)
            return np.linalg.norm(errors)/np.sqrt(len(errors))
        print('Neighbor ranking, clockwise angle, neighbor RMS, scan RMS')
        for hit in sorted(hits,key=neighbor_score)[:10]:
            print(hit[1],hit[2],round(float(neighbor_score(hit)),2),round(float(hit[0]),2))
        print('Scan ranking')
        for score,label,angle,err,col in hits[:10]:
            print(label,angle,round(float(score),2),err.round(1),col.round())
