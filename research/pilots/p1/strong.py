"""Spyrrow 0.10.0 (bundled Sparrow 0.3.0) fixed-target adapter + sample pilot.
Raw target attempts never treat failure as proof of infeasibility.
"""
import argparse, json, math, time, os, subprocess, sys
from collections import Counter,defaultdict
from pathlib import Path
from geometry import validate,area,bounds
import spyrrow

SEP=1.04
WALL=.02
SHIFT=WALL-SEP/2

def transform(instance, sol):
    types={p['id']:p for p in instance['pieces']}
    result=[]
    for p in sol.placed_items:
        t=types[p.id]
        if p.reflected:raise ValueError('reflection prohibited')
        a=math.radians(p.rotation);c,s=math.cos(a),math.sin(a)
        dx,dy=p.translation;dx+=SHIFT;dy+=SHIFT
        item={'piece_id':p.id}
        if 'radius' in t:item['center']=[dx,dy]
        else:item['vertices']=[[c*x-s*y+dx,s*x+c*y+dy] for x,y in t['vertices']]
        result.append(item)
    return result

def fixed(instance,k,seconds,seed=555):
    items=[]
    for t in instance['pieces']:
        if 'radius' in t:
            N=96;rr=(t['radius']+.01)/math.cos(math.pi/N)
            vs=[(rr*math.cos(2*math.pi*j/N),rr*math.sin(2*math.pi*j/N)) for j in range(N)]
        else:vs=[tuple(z) for z in t['vertices']]
        items.append(spyrrow.Item(t['id'],vs,k*t['quantity'],None))
    s=spyrrow.StripPackingInstance('fixed_target',instance['W']+SEP-2*WALL,items)
    cfg=spyrrow.StripPackingConfig(total_computation_time=seconds,num_workers=1,seed=seed,
        min_items_separation=SEP,early_termination=False)
    sol=s.solve(cfg)
    return {'width':sol.width,'density':sol.density,'placements':transform(instance,sol),'target':k}

def reassign(instance,parts):
    """Retain complete sets, independent of previous set IDs."""
    counts=Counter(p['piece_id'] for p in parts)
    n=min(counts[t['id']]//t['quantity'] for t in instance['pieces'])
    qty={t['id']:t['quantity'] for t in instance['pieces']};cnt=Counter();out=[]
    for p in parts:
        i=p['piece_id'];j=cnt[i];cnt[i]+=1
        if j<n*qty[i]:out.append({**p,'set_id':1+j//qty[i]})
    return {'placements':out}

def as_full(instance,raw):
    n=raw['target'];cnt=Counter(p['piece_id'] for p in raw['placements'])
    if any(cnt[t['id']]!=n*t['quantity'] for t in instance['pieces']):return None
    sol=reassign(instance,raw['placements']);v=validate(instance,sol)
    return (sol,v) if v['valid'] and v['sets']==n else None

def save_json(path,d):
    temp=Path(str(path)+'.tmp');temp.write_text(json.dumps(d,separators=(',',':'),allow_nan=False));temp.replace(path)

def pilot(inp,p0_path,out,seconds=18,attempt_seconds=3,seed=555):
    start=time.monotonic();out.mkdir(exist_ok=True,parents=True)
    d=json.loads(inp.read_text());best=json.loads(p0_path.read_text());bestv=validate(d,best)
    if not bestv['valid']:raise ValueError('P0 incumbent invalid')
    n0=bestv['sets'];ub=math.floor(d['L']*d['W']/sum(area(p)*p['quantity'] for p in d['pieces']))
    besttime=0.0;attempts=[];tried=Counter();k=min(ub,max(n0+1,int(.80*ub)))
    save_json(out/'incumbent.json',best)
    while bestv['sets']<ub and time.monotonic()-start+1.5<seconds:
        remaining=seconds-(time.monotonic()-start)-.7
        if remaining<2.5:break
        sl=min(attempt_seconds,max(1,int(remaining-1.2)))
        if k<=bestv['sets']:k=bestv['sets']+1
        j=len(attempts); fname=out/f'raw_{j:02d}.json'
        if k>ub:break
        t0=time.monotonic();tried[k]+=1
        a={'target':k,'seconds':sl,'seed':seed+j}
        try:
            completed=subprocess.run([sys.executable,__file__,'fixed',str(inp),str(k),str(sl),str(seed+j),str(fname)],timeout=max(.1,remaining),capture_output=True,text=True)
            if completed.returncode!=0:raise RuntimeError(completed.stderr[-1200:])
            raw=json.loads(fname.read_text());a.update(width=raw['width'],density=raw['density'])
            verdict=as_full(d,raw)
            a['full_valid']=verdict is not None
            if verdict and verdict[1]['sets']>bestv['sets']:
                best,bestv=verdict;besttime=time.monotonic()-start;save_json(out/'incumbent.json',best)
            # Target choice is a search policy, not infeasibility proof.
            if verdict:k=bestv['sets']+1
            elif k>bestv['sets']+1:k=max(bestv['sets']+1,(k+bestv['sets'])//2)
            else:k=bestv['sets']+1
        except (subprocess.TimeoutExpired,RuntimeError,ValueError) as e:
            a['error']=str(e)[:1200];k=bestv['sets']+1
        a['elapsed']=time.monotonic()-t0;attempts.append(a)
        save_json(out/'attempts.json',attempts)
        if len(attempts)>=5:break
    meta={'instance':inp.stem,'p0_sets':n0,'sets':bestv['sets'],'valid':bestv['valid'],'WA':bestv['WA'],'utilization':bestv['utilization'],'area_bound':ub,'elapsed_s':time.monotonic()-start,'time_to_best_s':besttime,'attempts':len(attempts),'solver':'spyrrow 0.10.0 / Sparrow 0.3.0','budget_s':seconds,'seed_base':seed}
    save_json(out/'meta.json',meta);return meta

if __name__=='__main__':
    if sys.argv[1]=='fixed':
        _,_,inp,k,sec,seed,out=sys.argv
        d=json.loads(Path(inp).read_text());save_json(out,fixed(d,int(k),int(sec),int(seed)))
    else:
        p=argparse.ArgumentParser();p.add_argument('--data',default='data');p.add_argument('--p0',default='../AdaGraph-Nest-P0/results');p.add_argument('--out',default='strong_results');p.add_argument('--seconds',type=float,default=15);p.add_argument('--attempt',type=int,default=3);p.add_argument('--ids',nargs='*');a=p.parse_args()
        out=Path(a.out);out.mkdir(exist_ok=True)
        for f in sorted(Path(a.data).glob('*.json')):
            if a.ids and f.stem not in a.ids:continue
            meta=pilot(f,Path(a.p0)/f'{f.stem}_portfolio.json',out/f.stem,a.seconds,a.attempt)
            print(json.dumps(meta),flush=True)
