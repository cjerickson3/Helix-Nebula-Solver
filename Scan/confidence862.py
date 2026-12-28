"""Experimental corner stability and shoulder support. Run from Solver:
uv run --no-sync python -m Scan.confidence862 ../resolution-1370 ../confidence-862
"""
from Scan import virtual1370 as v
from Scan import resolution1370 as res
from Scan.virtual1370 import g,smooth,fine,labels,tab,DIR,corners,write,read,dest
from Scan.hybrid236 import scan
import numpy as np
from collections import Counter

def cyclic(a):
    return (a+256)%512-256

def audit_piece(l):
    p=smooth[l]
    ids=np.sort(corners(p))
    vertices=p[ids]
    L=np.median(np.linalg.norm(np.roll(vertices,-1,0)-vertices,axis=1))
    c=g.resample_closed(res.native[l],2048)
    votes=[]
    for sigma in (4,5,6,7,8):
        for phase in range(4):
            trial=g.smooth_closed(c[phase::4],sigma)
            trial=scan.correct_anisotropy(trial-g.area_centroid(trial))
            if sigma==6 and phase==0:np.testing.assert_allclose(trial,p,atol=1e-7)
            picks=np.sort(corners(trial))+phase/4
            aligned=min((np.roll(picks,j) for j in range(4)),key=lambda t:np.sum(cyclic(t-ids)**2))
            votes.append(cyclic(aligned-ids))
    votes=np.array(votes)
    proposals={a[0]:a for a in v.propose(p,fine[l],ids)}
    _,big,_=v.make_edges(p,fine[l],'displaced')
    big={a[0]:a[2] for a in big}
    answer=[]
    for i,k in enumerate(ids):
        d=next(d for d in range(4) if res.fixed[l,d][0]==k)
        other=next(j for j in range(4) if res.fixed[l,j][1]==k)
        name=''.join(sorted([DIR[d],DIR[other]],key=lambda s:s in 'EW'))
        diff=votes[:,i]
        votes_xy=np.column_stack([np.interp(k+diff,np.arange(512),xy,period=512) for xy in p.T])
        distances=np.linalg.norm(votes_xy-p[k],axis=1)
        agree=int(np.sum(distances<=.035*L))
        alt=(k+int(np.rint(np.median(diff))))%512
        alt_hits=int(np.sum(np.linalg.norm(votes_xy-p[alt],axis=1)<=.035*L))
        # Evaluate local approach to each chord independently of the votes.
        step=round(.17*L*512/g.perimeter(p))
        arms=p[(k+np.array([-step,step]))%512]-p[k]
        chords=vertices[[(i-1)%4,(i+1)%4]]-p[k]
        unit=lambda x:x/np.linalg.norm(x,axis=1)[:,None]
        supports=np.sum(unit(arms)*unit(chords),axis=1)
        arm_error=np.degrees(np.arccos(np.clip(supports.min(),-1,1)))
        turn=180-np.degrees(np.arccos(np.clip(np.prod(unit(arms),axis=0).sum(),-1,1)))
        gap=proposals[i][4]/L if i in proposals else None
        reasons=[]
        if agree<16:reasons.append('unstable')
        if arm_error>35:reasons.append('shoulder')
        if turn<50:reasons.append('gradual')
        if gap is not None and gap>.07:reasons.append('rounded')
        if i in big:reasons.append('displaced')
        tier='low' if i in big or agree<12 or len(reasons)>=2 else ('review' if reasons else 'stable')
        answer.append(dict(piece=l,corner=name,tier=tier,reasons=' '.join(reasons),
             votes=agree,trials=20,stability_pct=5*agree,radius_px=.035*L,
             p90_shift_px=np.percentile(distances,90),max_shift_px=max(distances),
             shoulder_error_deg=arm_error,turn_deg=turn,virtual_gap_fraction=gap,
             idx=i,start=k,median_cut=alt,median_votes=alt_hits,displaced_cut=big.get(i,'')))
    return answer

def audit():
    dest.mkdir(parents=True,exist_ok=True)
    rows=[r for l in labels for r in audit_piece(l)]
    assert len(rows)==3448 and len(set((r['piece'],r['corner']) for r in rows))==3448
    write(dest/'corners.csv',rows)
    flagged=[r for r in rows if r['tier']!='stable']
    write(dest/'ambiguous.csv',sorted(flagged,key=lambda r:(r['tier'],r['votes'],-r['max_shift_px'])))
    print(Counter(r['tier'] for r in rows),len(set(r['piece'] for r in flagged)),flush=True)

def gallery(read_rows):
    import json
    data=[]
    for l in labels:
        rows=[r for r in read_rows if r['piece']==l and r['tier']!='stable']
        if not rows:continue
        path=' '.join('%d,%d'%tuple(np.rint(x)) for x in fine[l][::4])
        data.append(dict(label=l,path=path,flags=[dict(name=r['corner'],tier=r['tier'],
             why=r['reasons'],votes=int(r['votes']),angle=round(float(r['turn_deg'])),
             pos=fine[l][int(r['start'])*4].round().astype(int).tolist()) for r in rows]))
    data.sort(key=lambda x:(not any(r['tier']=='low' for r in x['flags']),min(r['votes'] for r in x['flags']),x['label']))
    (dest/'review.html').write_text("""<!doctype html><html lang="en"><meta charset="utf-8">
<title>Helix Nebula | Corner review</title><meta name="viewport" content="width=device-width">
<style>
body{background:#0d1a27;color:#edf7ff;font:16px system-ui;margin:3vw}h1{font-weight:500}
p{max-width:75ch;line-height:1.5;color:#c1d3e0}section{display:grid;grid-template-columns:repeat(auto-fill,minmax(238px,1fr));gap:14px}
article{background:#172b3d;padding:17px;border-radius:12px}svg{max-width:100%}b{font-size:18px}
.low{color:#ff9878}.review{color:#ffe08d}input,select{background:#f0f7ff;color:#123;padding:9px;border-radius:6px;border:0;margin:4px;font-size:16px}
nav{position:sticky;top:0;padding:12px 0;background:#0d1a27}small{display:block;margin-top:5px}
</style><h1>Helix Nebula &nbsp; / &nbsp; Corner review</h1>
<p>Each outline shows the original fine boundary in scan orientation. Dots mark flagged splits before any correction.
<span class="low">Coral indicates low confidence</span> and <span class="review">gold indicates review</span>.
The count shows how often the detected corner stayed within 3.5% of a typical side length in 20 trials. Consistency does not guarantee a sharp physical corner.</p>
<nav><input id="search" placeholder="Find a piece or reason" aria-label="Filter">
<select id="level" aria-label="Confidence"><option value="low">Low confidence</option><option value="review">Review</option><option value="">All flagged</option></select>
<span id="total"></span></nav><section id="cards"></section>
<script>
const data=DATASET;
const find=document.getElementById('search'), level=document.getElementById('level');
function render(){
 let n=0;
 document.getElementById('cards').innerHTML=data.map(p=>{
 let match=p.flags.filter(r=>(!level.value||r.tier===level.value)&&[p.label,r.why,r.name].join(' ').toLowerCase().includes(find.value.trim().toLowerCase()));
 if(!match.length)return '';
 n++;
 return '<article><b>'+p.label+'</b><svg viewBox="-440 -440 880 880"><polygon fill="#133c4e" stroke="#70dbe7" stroke-width="6" points="'+p.path+'"/>'+
 match.map(r=>'<circle class="'+r.tier+'" cx="'+r.pos[0]+'" cy="'+r.pos[1]+'" r="24" fill="currentColor" stroke="#102639" stroke-width="5"/>').join('')+
 '</svg>'+match.map(r=>'<div class="'+r.tier+'">'+r.name+' · '+r.votes+'/20 · '+r.angle+'° turn<small>'+r.why+'</small></div>').join('')+'</article>'}).join('');
 document.getElementById('total').textContent=n+' pieces';
}
find.oninput=level.onchange=render;render()</script></html>""".replace('DATASET',json.dumps(data)),encoding='utf-8')

def summarize():
    rows=[]
    for mode in ('baseline','displaced','low','review'):
        directory=dest/mode
        pcs=read(directory/'pieces.csv')
        gates=read(directory/'gates.csv')
        for row in read(directory/'summary.csv'):
            if row['group']!='all':continue
            item=dict(**row,changed_corners=sum(int(r['count']) for r in pcs),
                      changed_pieces=sum(int(r['count'])>0 for r in pcs),
                      fallback=sum(bool(r['fallback']) for r in pcs))
            for test in ['length','widths','combined','protected']:
                a=[r for r in gates if r['test']==test]
                assert len(a)==1370
                for k in ['wrong_removed','poses_removed','lost_id','lost_pose','top1','top5']:
                    item[test+'_'+k]=sum(int(r[k]) for r in a) if row['samples']=='64' else ''
            rows.append(item)
    write(dest/'comparison.csv',rows)

if __name__=='__main__':
    if not (dest/'corners.csv').exists():audit()

    reports=read(dest/'corners.csv')
    ambiguous={l:set() for l in labels}
    uncertain={l:set() for l in labels}
    for r in reports:
        if r['tier']=='stable':continue
        l=r['piece']
        ambiguous[l].add(int(r['idx']))
        if r['tier']=='low':uncertain[l].add(int(r['idx']))
    for name,selection in [('baseline',None),('displaced',None),('low',uncertain),('review',ambiguous)]:
        if not (dest/name/'gates.csv').exists():
            v.study(name,selection,uncertain)

    gallery(reports)
    if not (dest/'comparison.csv').exists():summarize()
