import argparse,json,time,csv
from pathlib import Path
from solver import solve
from geometry import validate
p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=3);p.add_argument('--data',default='data');p.add_argument('--out',default='results');a=p.parse_args()
out=Path(a.out);out.mkdir(exist_ok=True)
rows=[]
for f in sorted(Path(a.data).glob('*.json')):
    d=json.loads(f.read_text())
    for mode in ('greedy','portfolio'):
        start=time.monotonic();s,meta=solve(d,a.seconds,mode);v=validate(d,s); elapsed=time.monotonic()-start
        row={'instance':f.stem,'mode':mode,'types':len(d['pieces']),'pieces_per_set':sum(t['quantity'] for t in d['pieces']),'area_bound':meta['area_bound'],'sets':v['sets'],'valid':v['valid'],'WA':v['WA'],'utilization':v['utilization'],'elapsed_s':elapsed,'search_s':meta['search_seconds'],'placed':len(s['placements']),'narrow_checks':v['narrow_checks'],'time_to_best_s':meta['history'][-1][0]}
        rows.append(row);print(json.dumps(row),flush=True)
        (out/f'{f.stem}_{mode}.json').write_text(json.dumps(s,separators=(',',':')))
        (out/f'{f.stem}_{mode}_diagnostics.json').write_text(json.dumps({'instance':f.name,'mode':mode,**meta,**v},indent=2))
        with (out/'metrics.csv').open('w',newline='') as g:
            w=csv.DictWriter(g,fieldnames=list(row));w.writeheader();w.writerows(rows)
