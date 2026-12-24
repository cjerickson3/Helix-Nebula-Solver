"""Rank unplaced pieces for two photographed holes. Angles clockwise from A scans."""
from pathlib import Path
import sqlite3
import sys
import numpy as np
from .rectangular import corners, descriptor, db, g

DIR = 'NESW'
# Neighbors in NESW order. P24 row 4 starts one cell to the right.
HOLES = {'P24-D5': ('C4 E5 D6 C5', 'BTTT'), 'P25-E3': ('E2 F3 E4 D3', 'TBTB')}


def inventory(path):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True) as c:
        return {l: (db.unpack(b), np.array([L,a,h])) for l,b,L,a,h in c.execute(
            'select piece_label,contour,mean_l,mean_a,mean_b from pieces')}


def describe(p):
    edges = g.split_edges(p,corners(p))
    center = g.area_centroid(p)
    desc = [descriptor(e, center) for e in edges]
    # Assign by cyclic order even if a tilted edge crosses a 45 degree boundary.
    step = 1 if g._signed_area(p)>0 else -1
    angles = [np.arctan2(*((e[0]+e[-1])/2-center)[::-1]) for e in edges]
    first = np.argmax([sum(np.cos(a-(j+i*step-1)*np.pi/2)
                           for i,a in enumerate(angles)) for j in range(4)])
    return [desc[(i-first)*step%4] for i in range(4)]


def correction(edges):
    return sum(np.median([xy for es in edges.values() for k,_,xy in es if k==kind],
                         axis=0)[::step] for kind,step in [('TAB',1),('BLANK',-1)])


def rank(edges,bias,neighbors,pattern):
    facing = [edges[l][(i+2)%4] for i,l in enumerate(neighbors)]
    for i,(k,_,_) in enumerate(facing):
        if k[0]==pattern[i]:
            raise ValueError(f'Check {neighbors[i]} against photo')
    results = []
    for l,es in edges.items():
        if l[:3] in ('P23','P24','P25','P26','T03'):
            continue
        for r in range(4):
            rotated = es[-r:]+es[:-r]
            if ''.join(k[0] for k,_,_ in rotated)!=pattern:
                continue
            errors = []
            for (k,_,x),(_,_,y) in zip(rotated,facing):
                delta = x+y[::-1]-(bias if k=='TAB' else bias[::-1])
                errors.append(np.linalg.norm(delta)/8)
            results.append((np.linalg.norm(errors)/2,l,r*90,errors))
    return sorted(results)


if __name__=='__main__':
    data=inventory(sys.argv[1])
    edges={l:describe(p) for l,(p,_) in data.items()}
    bias=correction(edges)
    for hole,(cells,pattern) in HOLES.items():
        neighbors=[hole[:4]+cell for cell in cells.split()]
        print(hole,neighbors)
        results=rank(edges,bias,neighbors,pattern)
        print(len(set(t[1] for t in results)), 'pieces')
        for score,l,r,errors in results[:15]:
            print(l,r,round(float(score),1),np.round(errors,1),data[l][1].round())

