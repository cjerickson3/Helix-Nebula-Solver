"""Run with uv run --no-sync python -m Scan.combined ../inventory-audit-862"""
import sys
from pathlib import Path
import numpy as np
from . import elimination as el


def investigate(records, pairs):
    for fold in ('primary','reverse','seam'):
        train,bias,limits=el.calibrate(records,pairs,fold,[])
        for (l,d),(m,e) in pairs:
            if not {'P24-F1','P24-F2'}.intersection((l,m)) or {l,m}&train:
                continue
            k,a=records[l,el.DIR.index(d)]
            _,b=records[m,el.DIR.index(e)]
            delta=(a-b)*(1 if k=='TAB' else -1)
            err=el.residual(delta-bias)
            i=np.argmax(err/limits[-1])
            print(fold,l,d,m,el.NAMES[i],round(err[i],2),round(limits[-1,i],2),
                  'length, shoulders', (err[[0,6,12]]/limits[5,[0,6,12]]).round(2))
            if err[i]>limits[-1,i]:
                print('raw smooth/fine',a[:7],b[:7],a[23:29],b[23:29],flush=True)


if __name__=='__main__':
    root=Path(sys.argv[1])
    pairs=el.reference()[1]
    records=el.geometry(*(dict(np.load(root/'geometry'/(k+'.npz'))) for k in el.MODES))
    investigate(records,pairs)
    el.GROUPS['length_shoulders']=[0,6,12]
    prior=el.read(root/'elimination/openings.csv')
    assert len(prior)==1370
    el.report(*el.evaluate(records,pairs,prior),root/'combined',False)
