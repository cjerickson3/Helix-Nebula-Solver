"""Physical shortlist regressions. Run from the experimental checkout."""
from pathlib import Path
from .physical import Inventory, DIR, parse_neighbor
from .check_fits import CONFIRMED
from .holes import HOLES
from .opening_supplement import PLANS
from .width_offsets import read


def main():
    book=Inventory(Path('../geometry-236'),Path('../opening-862/cache'))
    checks={'N8':(dict(map(parse_neighbor,['N=P20-C5@180','W=P13-E4@0','S=P20-D1@270'])),
                  ('T01-A5',180))}
    for slot,expected in CONFIRMED.items():
        cells,_=HOLES[slot]
        checks[slot]=({d:(slot[:4]+label,0) for d,label in zip(DIR,cells.split())},expected)
    for slot,(neighbors,expected) in checks.items():
        rows=book.search(slot,neighbors)
        print(slot,rows[0]['piece'],rows[0]['clockwise'],flush=True)
        assert (rows[0]['piece'],rows[0]['clockwise'])==expected
        assert len(rows)==10 and len({r['piece'] for r in rows})==10
        removed=book.search(slot,neighbors,exclude=[expected[0]],extra=0)
        assert [r['piece'] for r in removed]==[r['piece'] for r in rows[1:6]]
        for turn in (1,2,3):
            rotated={DIR[(DIR.index(d)+turn)%4]:(l,(a+turn*90)%360)
                     for d,(l,a) in neighbors.items()}
            trial=book.search(slot,rotated)
            assert [(r['piece'],r['clockwise']) for r in trial]==[
                (r['piece'],(r['clockwise']+turn*90)%360) for r in rows]
    ref=read(Path('../supplement-1370/source_lists.csv'))
    assert len(ref)==1370
    for r in ref:
        neighbors={d:(l,0) for d,l in zip(r['sides'],r['neighbors'].split())}
        got=book.search(r['label'],neighbors,fold=r['fold'])
        want=r['outline'].split()[:5]
        for i in range(5):
            method=PLANS['alternate_product'][i%3]
            want.append(next(l for l in r[method].split() if l not in want))
        assert [v['piece'] for v in got]==want,(r['label'],r['sides'])
        for v in got:
            for d,(l,_) in neighbors.items():
                facing=(DIR.index(d)+2)%4
                candidate=(DIR.index(d)-v['clockwise']//90)%4
                assert book.edges[l][facing][0]!=book.edges[v['piece']][candidate][0]
    print('All 1370 lists and 13700 proposed poses checked.')


if __name__=='__main__':
    main()
