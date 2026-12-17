"""Paired near-equal incremental compute controls, with fixed saved B1 proposals."""
import json,subprocess,sys,time
from pathlib import Path
from collections import Counter
from augment import window_candidates,PoseSearch
from strong import as_full,reassign,save_json
from geometry import area,validate
def run():
    for f in sorted(Path('data').glob('*.json')):
        root=Path('strong_results')/f.stem
        aug=Path('aug_results')/f.stem/'meta.json'
        if not aug.exists():continue
        d=json.loads(f.read_text());m=json.loads(aug.read_text());base=m['base_sets']
        out=Path('control_results')/f.stem;out.mkdir(exist_ok=True,parents=True)
        # Extra independent Sparrow attempt using comparable incremental time cap.
        start=time.monotonic();record={'instance':f.stem,'base':base,'graph':m['graph_sets'],'extra_sparrow':base,'extra_budget_s':4.0,'seed':559}
        try:
            proc=subprocess.run([sys.executable,'strong.py','fixed',str(f),str(base+1),'3','559',str(out/'extra_raw.json')],timeout=4,capture_output=True,text=True)
            if proc.returncode!=0:raise RuntimeError(proc.stderr[-300:])
            raw=json.loads((out/'extra_raw.json').read_text());record['extra_width']=raw['width'];v=as_full(d,raw)
            if v:record['extra_sparrow']=v[1]['sets'];save_json(out/'extra_solution.json',v[0])
        except (subprocess.TimeoutExpired,RuntimeError,ValueError) as e:record['extra_error']=str(e)
        record['extra_elapsed_s']=time.monotonic()-start
        # Diagnosis on a graph win only. Identical raw/window, same seed, 2s per mode.
        if m['graph_sets']>m['harvest_sets']:
            target=m['harvest_sets']+1
            a=next(x for x in m['attempts'] if x['valid_improvement'])
            raw=json.loads((root/a['raw']).read_text())
            w=min(window_candidates(d,raw,base),key=lambda w:abs(w['origin']-a['origin']))
            assert abs(w['origin']-a['origin'])<1e-8
            record['same_window_modes']={}
            for j,(mode,blocks,joint) in enumerate([('direct',0,False),('single',2,False),('joint',2,True)]):
                t=time.monotonic();ps=PoseSearch(d,t+2,555+m['attempts'].index(a))
                res=ps.fill(w['parts'],target,max_blockers=blocks,joint=joint)
                sol=reassign(d,res) if res is not None else None
                v=validate(d,sol) if sol else None
                record['same_window_modes'][mode]={'valid_target':bool(v and v['valid'] and v['sets']==target),'elapsed_s':time.monotonic()-t,**ps.stats}
                if v and v['valid']:save_json(out/(mode+'.json'),sol)
        save_json(out/'meta.json',record);print(json.dumps(record),flush=True)
if __name__=='__main__':run()
